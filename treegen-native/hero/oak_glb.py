"""Write one portable, self-contained English Oak. Run with a GLB path to check the result."""
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np


def _read(path):
    import OpenImageIO as oiio  # Included with Blender.

    config = oiio.ImageSpec()
    config.attribute("oiio:UnassociatedAlpha", 1)  # Keep the bleed under transparent foliage.
    src = oiio.ImageInput.open(str(path), config)
    if not src:
        raise OSError(f"{path}: {oiio.geterror()}")
    try:
        pixels = src.read_image(format=oiio.UINT8)
        if pixels is None:
            raise OSError(f"{path}: {src.geterror()}")
        return pixels
    finally:
        src.close()


def _png(pixels):
    """Lossless RGB(A) PNG. Filter along each scanline before compressing."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(tag)))

    h, w, channels = pixels.shape
    header = struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[channels], 0, 0, 0)
    rows = np.empty((h, w * channels + 1), np.uint8)
    rows[:, 0] = 1  # PNG Sub
    rows[:, 1:1 + channels] = pixels[:, 0]
    np.subtract(pixels[:, 1:], pixels[:, :-1], out=rows[:, 1 + channels:].reshape(h, w - 1, channels))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 3)) + chunk(b"IEND", b"")


def _texture(folder, kind, role, gain):
    path = folder / f"oak_{kind}_{role}.png"
    if role == "roughness":
        roughness = _read(path)[:, :, 0]
        # glTF reads roughness from green and metallic from blue.
        return _png(np.stack((np.full_like(roughness, 255), roughness, np.zeros_like(roughness)), axis=-1))
    if role == "basecolor" and gain > 1:
        pixels = _read(path)
        srgb = np.arange(256) / 255
        linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4) * gain
        encoded = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)
        pixels[..., :3] = np.rint(255 * encoded.clip(0, 1)).astype(np.uint8)[pixels[..., :3]]
        return _png(pixels)
    return path.read_bytes()


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-15)


def _tangents(p, n, uv, triangles):
    # Derive the OpenGL frame in the original, bottom-left UV convention.
    # Splits at atlas borders and the trunk seam are already in the input mesh.
    u = np.zeros_like(p)
    v = np.zeros_like(p)
    for start in range(0, len(triangles), 150_000):
        a, b, c = triangles[start:start + 150_000].T
        e, f = p[b] - p[a], p[c] - p[a]
        s, t = uv[b] - uv[a], uv[c] - uv[a]
        orient = np.sign(s[:, 0] * t[:, 1] - t[:, 0] * s[:, 1])[:, None]
        du = _unit(e * t[:, 1:] - f * s[:, 1:]) * orient
        dv = _unit(f * s[:, :1] - e * t[:, :1]) * orient
        for idx in (a, b, c):
            np.add.at(u, idx, du)
            np.add.at(v, idx, dv)
    # The double cross also handles a nearly parallel tangent without
    # cancellation in the projection along the surface normal.
    u = np.cross(np.cross(n, u), n)
    # Degenerate UVs at a tip have no preferred direction.
    bad = np.linalg.norm(u, axis=1) < 1e-5
    axis = np.eye(3, dtype=np.float32)[np.abs(n[bad]).argmin(axis=1)]
    u[bad] = np.cross(n[bad], axis)
    u = _unit(u)
    sign = (np.cross(n, u) * v).sum(axis=1)
    return np.column_stack((u, np.where(sign < 0, -1, 1).astype(np.float32)))


def write_glb(path, texture_dir, parts):
    """Each part is (name, material, Y-up positions, normals, UVs, linear RGB, triangles)."""
    parts = list(parts)
    binary = bytearray()
    materials, textures, images, views, accessors, meshes, nodes = [], [], [], [], [], [], []

    def view(data, target=None):
        data = memoryview(data).cast("B")
        description = dict(buffer=0, byteOffset=len(binary), byteLength=len(data))
        if target:
            description["target"] = target
        views.append(description)
        binary.extend(data)
        binary.extend(bytes(-len(binary) % 4))
        return len(views) - 1

    def accessor(array, kind, **extras):
        arr = np.ascontiguousarray(array)
        component = {"uint8": 5121, "uint16": 5123, "uint32": 5125, "float32": 5126}[arr.dtype.name]
        data = view(arr, 34963 if kind == "SCALAR" else 34962)
        accessors.append(dict(bufferView=data, type=kind, componentType=component, count=len(arr), **extras))
        return len(accessors) - 1

    # glTF confines COLOR_0 to [0,1]. Move some headroom into the embedded
    # base colour so the brighter growth retains its variation.
    kinds = {"bark": "bark", "twig": "bark", "leaf": "leaf"}
    solid = {"moss": .83, "acorn": .44}
    gain = {}
    for _, material, _, _, _, color, _ in parts:
        if material in solid:
            continue
        kind = kinds[material]
        gain[kind] = max(gain.get(kind, 1), min(1.6, float(np.max(color))))
    slots = {}
    for kind, multiplier in gain.items():
        for role in ("basecolor", "normal", "roughness"):
            data = _texture(Path(texture_dir), kind, role, multiplier)
            slots[kind, role] = len(textures)
            textures.append(dict(source=len(images), sampler=0))
            images.append(dict(name=f"oak_{kind}_{role}", mimeType="image/png", bufferView=view(data)))

    ids = {}
    for name, material, p, n, uv, color, triangles in parts:
        kind = kinds.get(material)
        if material in solid and material not in ids:
            ids[material] = len(materials)
            materials.append(dict(name=f"English Oak {material}", doubleSided=material=="moss",
                                  pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=solid[material])))
        if material not in ids:
            ids[material] = len(materials)
            pbr = dict(baseColorTexture=dict(index=slots[kind, "basecolor"]), metallicFactor=0.0,
                       metallicRoughnessTexture=dict(index=slots[kind, "roughness"]))
            normal = dict(index=slots[kind, "normal"], scale={"leaf": 0.85, "twig": 0.38, "bark": 0.72}[material])
            mat = dict(name=f"English Oak {material}", pbrMetallicRoughness=pbr, normalTexture=normal)
            if material == "leaf":
                mat.update(doubleSided=True, alphaMode="MASK", alphaCutoff=0.5)
            materials.append(mat)

        p, n, uv, color = (np.asarray(a, np.float32) for a in (p, n, uv, color))
        tri = np.asarray(triangles)
        if not len(p) or p.shape != (len(p), 3) or p.shape != n.shape or p.shape != color.shape or uv.shape != (len(p), 2):
            raise ValueError(f"{name}: mismatched vertex arrays")
        if (not len(tri) or tri.shape[1:] != (3,) or tri.dtype.kind not in "iu" or tri.min() < 0 or tri.max() >= len(p)):
            raise ValueError(f"{name}: invalid triangles")
        if any(not np.isfinite(a).all() for a in (p, n, uv, color)) or np.linalg.norm(n, axis=1).min() < 1e-8:
            raise ValueError(f"{name}: invalid vertex data")
        n = _unit(n)
        tangent = _tangents(p, n, uv, tri)
        uv = uv.copy()
        uv[:, 1] = 1 - uv[:, 1]
        rgba = np.full((len(p), 4), 255, np.uint8)
        rgba[:, :3] = np.rint(255 * np.clip(color / gain.get(kind,1), 0, 1))
        attributes = dict(
            POSITION=accessor(p, "VEC3", min=p.min(axis=0).tolist(), max=p.max(axis=0).tolist()),
            NORMAL=accessor(n, "VEC3"), TANGENT=accessor(tangent, "VEC4"),
            TEXCOORD_0=accessor(uv, "VEC2"), COLOR_0=accessor(rgba, "VEC4", normalized=True))
        index = accessor(tri.ravel().astype(np.uint16 if len(p) <= 65535 else np.uint32), "SCALAR")
        nodes.append(dict(name=name, mesh=len(meshes)))
        meshes.append(dict(name=name, primitives=[dict(attributes=attributes, indices=index, material=ids[material])]))

    doc = dict(asset=dict(version="2.0", generator="TreeGen Native"), scene=0,
               scenes=[dict(name="English Oak", nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
               materials=materials, textures=textures, images=images, samplers=[dict(magFilter=9729, minFilter=9987)],
               buffers=[dict(byteLength=len(binary))], bufferViews=views, accessors=accessors)
    header = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    header += b" " * (-len(header) % 4)
    with Path(path).open("wb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON"))
        f.write(header)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        f.write(binary)


def validate_glb(path):
    """Check the structure, attribute data and embedded maps of this writer's output."""
    def check(ok, message):
        if not ok:
            raise ValueError(message)

    data = Path(path).read_bytes()
    magic, version, size, length, tag = struct.unpack_from("<4sIII4s", data)
    check((magic, version, size, tag) == (b"glTF", 2, len(data), b"JSON"), "Invalid GLB header")
    doc = json.loads(data[20:20 + length])
    binary = memoryview(data)[28 + length:]
    check(struct.unpack_from("<I4s", data, 20 + length) == (len(binary), b"BIN\0")
          and len(binary) == doc["buffers"][0]["byteLength"], "Invalid binary chunk")
    views = []
    for view in doc["bufferViews"]:
        start, size = view["byteOffset"], view["byteLength"]
        check(start % 4 == 0 and 0 <= start < start + size <= len(binary), "Bad buffer bounds")
        views.append(binary[start:start + size])
    for image in doc["images"]:
        png = views[image["bufferView"]]
        check(png[:8] == b"\x89PNG\r\n\x1a\n" and png[-8:-4] == b"IEND", "Invalid embedded PNG")
    arrays = []
    for acc in doc["accessors"]:
        dtype = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[acc["componentType"]]
        channels = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
        arr = np.frombuffer(views[acc["bufferView"]], dtype).reshape(acc["count"], channels)
        check(np.isfinite(arr).all(), "Nonfinite attributes")
        if "min" in acc:
            check(np.array_equal(arr.min(axis=0), acc["min"]) and np.array_equal(arr.max(axis=0), acc["max"]),
                  "Incorrect position bounds")
        arrays.append(arr)
    vertices, triangles = 0, 0
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attr = {key: arrays[index] for key, index in primitive["attributes"].items()}
            count = len(attr["POSITION"])
            check(all(len(a) == count for a in attr.values()), "Mismatched attribute counts")
            indices = arrays[primitive["indices"]]
            check(len(indices) % 3 == 0 and indices.max() < count, "Invalid triangle indices")
            n, t = attr["NORMAL"], attr["TANGENT"]
            check(np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-4)
                  and np.allclose(np.linalg.norm(t[:, :3], axis=1), 1, atol=1e-4)
                  and np.all(np.abs(t[:, 3]) == 1)
                  and np.max(np.abs((n * t[:, :3]).sum(axis=1))) < 1e-3, "Invalid tangent frame")
            vertices += count
            triangles += len(indices) // 3
    check(vertices and triangles, "Empty asset")
    return dict(vertices=vertices, triangles=triangles, meshes=len(doc["meshes"]),
                images=len(doc["images"]), materials=len(doc["materials"]))


if __name__ == "__main__":
    print(json.dumps(validate_glb(sys.argv[1]), indent=2))
