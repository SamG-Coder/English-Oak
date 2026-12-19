"""Check the complete 4K Cycles delivery, including all PNG chunk CRCs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from struct import unpack_from
import zlib

from check_framing import read_rings


def check_png(path):
    data = path.read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n' or unpack_from('>II',data,16) != (3840,2160):
        raise ValueError(f'Expected a 3840 by 2160 PNG at {path}')
    pos, encoded = 8, 0
    while pos < len(data):
        n, kind = unpack_from('>I4s',data,pos)
        area = memoryview(data)[pos+4:pos+8+n]
        if zlib.crc32(area) != unpack_from('>I',data,pos+8+n)[0]:
            raise ValueError(f'{path} failed its {kind} checksum')
        if kind==b'IDAT':
            encoded+=n
        pos+=n+12
        if kind==b'IEND':
            break
    if pos != len(data) or kind != b'IEND' or encoded < 20000:
        raise ValueError(f'Truncated or blank frame at {path}')
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    opts=ap.parse_args()
    directory=opts.directory
    with (directory/'frames.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    frames = {r['view']:r for r in rows}
    if sorted(int(r['frame']) for r in rows) != list(range(1,82)) or len(frames)!=81:
        raise ValueError('Camera frame table is inconsistent')
    manifest={'field.png':check_png(directory/'field.png')}
    for name,spec in read_rings().items():
        count,offset=spec[:2]
        data=json.loads((directory/(name+'.json')).read_text())
        if len(data['views'])!=count or data['frame']!=[3840,2160]:
            raise ValueError('Camera metadata mismatch '+name)
        if not (directory/'preview'/(name+'.jpg')).is_file():
            raise ValueError('Missing contact sheet '+name)
        for i, view in enumerate(data['views']):
            tag=f'{name}_{i:02}'
            frame=frames[tag]
            if (view['name']!=tag or view['azimuth_deg']!=offset+360*i/count
                    or abs(view['lens_mm']-float(frame['lens_mm']))>1e-5
                    or any(abs(c-float(frame[key]))>1e-6
                           for c,key in zip(view['position'],['x_m','y_m','z_m']))):
                raise ValueError('Pose mismatch '+tag)
            path=directory/(tag+'.png')
            manifest[path.name]=check_png(path)
            proxy=(directory/'preview'/(tag+'.jpg')).read_bytes()
            if proxy[:2]!=b'\xff\xd8' or proxy[-2:]!=b'\xff\xd9':
                raise ValueError('Preview missing or incomplete '+tag)
        print(f'{name}  {count} verified',flush=True)
    if len(set(manifest.values()))!=82:
        raise ValueError('Duplicate or missing frames')
    for filename in ('English Oak.blend','English Oak.glb'):
        h=hashlib.sha256()
        with (directory/filename).open('rb') as f:
            for chunk in iter(lambda: f.read(1<<20),b''):
                h.update(chunk)
        manifest[filename]=h.hexdigest()
    (directory/'SHA256SUMS.txt').write_text(''.join(
        f'{value}  {filename}\n' for filename,value in sorted(manifest.items())),encoding='utf8')
    print('Verified 81 unique stations and the separate 4K meadow render.')


if __name__=='__main__':
    main()

