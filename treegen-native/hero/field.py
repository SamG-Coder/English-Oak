"""Outdoor evaluation scene. All distances in metres. No imported environment maps."""
import math
import bpy
import numpy as np


def ramp(a,b,t):
    x = np.clip((t-a)/(b-a),0,1)
    return x*x*(3-2*x)


def terrain_z(x,y):
    r = np.sqrt(x*x+y*y)
    low = .22*np.sin(.15*x+.34)*np.sin(.21*y-.58)+.12*np.cos(x*.42-y*.15)
    ridges = (1.75+1.52*np.sin(x*.053+1.23+y*.044)+.98*np.sin(x*.077-y*.018))
    hills = (2.3+1.7*np.cos(.028*y+.016*x)+2.02*np.sin(.018*x+1.5))*np.sin(.044*y)
    distant = 7+2.8*np.cos(.016*x+.005*y)+2*np.cos(.032*x+.012*y-.9)+.94*np.sin(.081*x)
    distant += .28*np.sin(.31*x+.22*y) + .11*np.cos(.64*x-.36*y)
    ripple = .012*np.sin(5*x+y*2.7)*np.cos(3.16*y-x)+.004*np.cos(14.8*x+12.1*y)
    near = (ramp(.5,6,r)*low+ripple*(.5+.5*ramp(0,3,r)) +
            ramp(8,39,r)*ridges*ramp(-14,14,y)+ramp(34,100,r)*hills+ramp(85,215,r)*distant)
    # Open a valley behind the meadow, then lift three successive ridgelines.
    rear = ramp(19,34,y)
    far = (.049*(y-33)+.53*np.sin(.081*x+.11*y)+.25*np.sin(.21*x-.05*y)
           +ramp(45,180,y)*(1.13*np.sin(.045*x-.07*y)+.67*np.cos(.11*x+.048*y))
           +.085*np.sin(.34*x+.26*y)+.05*np.cos(.64*x-.36*y))
    return near*(1-rear)+far*rear


def sky(scene, elevation, rotation):
    world = scene.world = bpy.data.worlds.new('Summer sky')
    world.use_nodes = True
    tree = world.node_tree
    bg = tree.nodes.get('Background')
    bg.inputs['Strength'].default_value = .132
    atmosphere = tree.nodes.new('ShaderNodeTexSky')
    atmosphere.sky_type = 'MULTIPLE_SCATTERING'
    atmosphere.sun_disc = True
    atmosphere.sun_elevation = math.radians(elevation)
    atmosphere.sun_rotation = math.radians(rotation)
    atmosphere.sun_size = math.radians(.98)
    atmosphere.sun_intensity = .78
    atmosphere.altitude = 270
    atmosphere.air_density = 1.
    atmosphere.aerosol_density = .48
    atmosphere.ozone_density = 1.18
    atmosphere.location = (-600,310)
    # A thin, broken layer of high cloud. The bright sun disc remains in the
    # physical sky texture, so a change in azimuth moves the real shadows.
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    link = tree.links.new
    coords = node('TexCoord',-1420,-210)
    stretch = node('VectorMath',-1190,-205)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value = (1,1,2.3)
    link(coords.outputs['Normal'],stretch.inputs[0])
    clouds = node('TexNoise',-984,-185)
    clouds.inputs['Scale'].default_value = 6.0
    clouds.inputs['Detail'].default_value = 8.3
    clouds.inputs['Roughness'].default_value = .64
    clouds.inputs['Distortion'].default_value = .31
    link(stretch.outputs[0],clouds.inputs[0])
    map_cloud = node('MapRange',-738,-174)
    map_cloud.interpolation_type='SMOOTHSTEP'
    map_cloud.inputs['From Min'].default_value=.541
    map_cloud.inputs['From Max'].default_value=.654
    map_cloud.inputs['To Max'].default_value=.72
    link(clouds.outputs[0],map_cloud.inputs[0])
    mix=node('MixRGB',-272,305)
    mix.blend_type='ADD'
    mix.inputs[2].default_value=(9.8,9.1,7.6,1)
    link(map_cloud.outputs[0],mix.inputs[0])
    blue = node('MixRGB',-515,575)
    blue.blend_type = 'MULTIPLY'
    # Only tint the camera-facing sky. Direct sunlight and diffuse bounce
    # retain the wavelength balance from the physical sky model.
    path = node('LightPath',-829,661)
    link(path.outputs['Is Camera Ray'], blue.inputs[0])
    blue.inputs[2].default_value = (.55,.72,1,1)
    link(atmosphere.outputs[0],blue.inputs[1])
    link(blue.outputs[0],mix.inputs[1])
    link(mix.outputs[0],bg.inputs[0])
    return atmosphere


def aerial_perspective(tree):
    """Share the same haze across fields and distant vegetation."""
    link = tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    output = next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    surface = output.inputs['Surface'].links[0].from_socket
    output.location = (1170,165)
    pos = node('NewGeometry',135,-475)
    distance = node('VectorMath',340,-480)
    distance.operation = 'LENGTH'
    link(pos.outputs[0],distance.inputs[0])
    fog = node('MapRange',555,-435)
    fog.inputs['From Min'].default_value=17
    fog.inputs['From Max'].default_value=291
    fog.inputs['To Max'].default_value=.78
    link(distance.outputs['Value'],fog.inputs[0])
    sky = node('Emission',578,-172)
    sky.inputs[0].default_value=(.347,.487,.709,1)
    sky.inputs[1].default_value=.92
    blend = node('MixShader',909,180)
    link(fog.outputs[0],blend.inputs[0])
    link(surface,blend.inputs[1])
    link(sky.outputs[0],blend.inputs[2])
    link(blend.outputs[0],output.inputs['Surface'])
    return distance.outputs['Value']


def earth_material():
    mat = bpy.data.materials.new('Sward and leaf litter')
    mat.use_nodes = True
    mat.diffuse_color = (.11,.14,.033,1)
    tree = mat.node_tree
    link = tree.links.new
    def node(kind,x,y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = x,y
        return n
    surface = tree.nodes.get('Principled BSDF')
    surface.inputs['Roughness'].default_value=.92
    pigment = node('VertexColor',-570,135)
    pigment.layer_name='Cover'
    pos = node('NewGeometry',-1260,225)
    noise = node('TexNoise',-1010,270)
    noise.inputs['Scale'].default_value = 6.8
    noise.inputs['Detail'].default_value = 7
    noise.inputs['Roughness'].default_value = .72
    link(pos.outputs[0],noise.inputs[0])
    ramp = node('ValToRGB',-798,405)
    ramp.color_ramp.elements[0].position = .28
    ramp.color_ramp.elements[0].color = (.27,.23,.17,1)
    ramp.color_ramp.elements[1].position = .7
    ramp.color_ramp.elements[1].color = (1.64,1.41,1.21,1)
    link(noise.outputs[0],ramp.inputs[0])
    mix = node('MixRGB',-292,301)
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1
    link(pigment.outputs['Color'],mix.inputs[1])
    link(ramp.outputs[0],mix.inputs[2])
    link(mix.outputs[0],surface.inputs['Base Color'])
    fine = node('TexNoise',-850,-105)
    fine.inputs['Scale'].default_value=122
    fine.inputs['Detail'].default_value=3
    link(pos.outputs[0],fine.inputs[0])
    bump = node('Bump',-420,-136)
    distance = aerial_perspective(tree)
    fade = node('MapRange',-640,-468)
    fade.inputs['From Min'].default_value=15
    fade.inputs['From Max'].default_value=30
    fade.inputs['To Min'].default_value=.66
    fade.inputs['To Max'].default_value=0
    link(distance,fade.inputs[0])
    link(fade.outputs[0],bump.inputs['Strength'])
    bump.inputs['Distance'].default_value=.028
    link(fine.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],surface.inputs['Normal'])
    return mat


def terrain(collection):
    # Spend most of the samples near the tree, and carry the surface to the skyline.
    half = np.concatenate([np.linspace(0,6,153), np.linspace(6.15,25,107),
                           np.linspace(26,300,224)])
    a = np.r_[-half[:0:-1],half].astype('f')
    x,y = np.meshgrid(a,a)
    x,y = x.ravel(),y.ravel()
    z = terrain_z(x,y)
    mesh = bpy.data.meshes.new('Pasture')
    mesh.vertices.add(len(x))
    mesh.vertices.foreach_set('co',np.column_stack([x,y,z]).astype('f').ravel())
    i = np.arange(len(x),dtype=np.int32).reshape(len(a),-1)[:-1,:-1].reshape(-1,1)
    f = i + np.array([0,1,1+len(a),len(a)],dtype=np.int32)
    mesh.loops.add(f.size)
    mesh.loops.foreach_set('vertex_index',f.ravel())
    mesh.polygons.add(len(f))
    mesh.polygons.foreach_set('loop_start',np.arange(len(f),dtype=np.int32)*4)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    mesh.update(calc_edges=True)
    r = np.sqrt(x*x+y*y)
    patches = .38*np.sin(1.8*x+y)+.26*np.sin(4*y-x)+.17*np.cos(x*5.3+y*6.7)
    sun = ramp(1.1,3.7,r+patches)[:,None]
    base = (1-sun)*[.069,.044,.021]+sun*[.095,.124,.036]
    shade = .8+.12*np.cos(x*.85+2*np.sin(y*.7))+.14*patches+.09*np.sin(x*.25+y*.18)
    base *= shade[:,None]
    # Curved parcel boundaries follow the slope, alternating hay and pasture.
    u = x+.21*y+3.2*np.sin(y*.048)+1.3*np.cos(x*.094)
    v = y-.16*x+4.4*np.cos(x*.076)+1.3*np.sin(y*.16)
    parcel = np.sin(.106*u+1.5*np.sin(.074*v))+.53*np.cos(.184*v+.035*x)
    hay = ramp(.03,.21,parcel)[:,None]
    shade = (.78+.22*np.sin(u*.094+v*.19)+.094*patches)[:,None]
    upland = ((1-hay)*[.056,.091,.025]+hay*[.166,.141,.053])*shade
    grass = ramp(17,33,r)[:,None]
    rgb = base*(1-grass)+upland*grass
    rgba = np.column_stack((rgb,np.ones(len(x)))).astype('f')
    mesh.color_attributes.new(name='Cover',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',rgba.ravel())
    mesh.materials.append(earth_material())
    obj = bpy.data.objects.new('Rolling pasture',mesh)
    collection.objects.link(obj)
    hedges(collection)


def hedges(collection):
    """Distant hedge lines. Each cluster is a set of small, irregular leaf sprays."""
    from meadow import _patch, _foliage_material
    rng = np.random.default_rng(8314)
    templates = []
    for v in range(16):
        # Scatter around multiple overlapping centres so the outline stays broken.
        axis = rng.normal(size=(40,3))
        axis /= np.linalg.norm(axis,axis=1,keepdims=True)
        axis *= rng.uniform(.13,.46,(40,1))
        centres = np.repeat(axis,42 if v<4 else 29,axis=0)
        spread = np.clip(rng.normal(size=centres.shape),-1.89,1.89)
        p = centres + spread*.078 + [0,0,.39]
        p[:,2] *= 1.08
        side = rng.normal(size=p.shape)
        side /= np.linalg.norm(side,axis=1,keepdims=True)
        cross = np.cross(side,spread)
        cross /= np.linalg.norm(cross,axis=1,keepdims=True)
        wide = rng.uniform(.009,.033,(len(p),1))
        side *= wide
        cross *= wide*1.35
        points = np.stack([p-side,p-cross,p+side,p+cross*.46+side*.32],axis=1)
        tris = np.arange(len(p))[:,None,None]*4+np.array([[0,1,2],[0,2,3]])
        tint = rng.uniform(.6,1.46,(len(p),1)) * rng.uniform(.86,1.2)
        hue = np.array([.062,.081,.015])+np.array([-.008,-.009,.002])*(v//4)
        if v == 1:
            # A few clusters of cream flowers breaking up the upper outline.
            tint[(centres[:,2]>.11) & (centres[:,1]<.02)] *= 3.9
        rgb = np.repeat(tint*hue*(.65+p[:,2:]*.47),4,axis=0)
        templates.append((points.reshape(-1,3),tris.reshape(-1,3),rgb))
    sites, sizes, ids = [],[],[]
    for row,(dist,span,skew,scale) in enumerate([(25,36,.006,.94),(62,59,-.11,1.25),
                                                 (102,79,.18,1.63),(164,117,-.18,1.87),
                                                 (245,150,.17,1.97),(282,155,-.075,2.26)]):
        x = np.arange(-span,span,scale*.408)
        if row in (1,2,3):
            x = x[np.sin(x*.15+row*1.5)+np.cos(x*.22-.5*row)>-.71]
        y = dist+x*skew+np.sin(x*.11)*2.25+rng.normal(0,.26,len(x))
        height = scale*(1.12+.14*np.cos(x*.59)+.15*np.sin(y+.14*x)+
                        .68*np.maximum(0,np.sin(.28*x-1.8*row))**8)*rng.uniform(.85,1.16,len(x))
        if row == 0:
            height += .99*np.exp(-((x-15)/1.29)**2)+.33*np.exp(-((x+14)/2.15)**2)
        sites.append(np.column_stack([x,y]))
        sizes.append(np.column_stack([height*1.26,height*1.2,height]))
        start = min(row,3)*4
        ids.append(rng.integers(start,start+4,len(x)))
    xy = np.concatenate(sites)
    material = _foliage_material()
    material.name = 'Hedgerows in haze'
    aerial_perspective(material.node_tree)
    _patch(collection,material,'Distant hedges',terrain_z,templates,xy,
           np.concatenate(sizes),rng.uniform(0,2*np.pi,len(xy)),np.concatenate(ids))


def fallen_leaves(collection, cache, mat):
    rng = np.random.default_rng(5221)
    with np.load(cache/'5.npz') as data:
        count = 2450
        nvert = 9 if cache.name=='draft' else 15
        uv = data['uv'][:nvert*count]
        tri = data['f'][:count*(nvert//3-1)*4]
    phase = rng.uniform(0,2*np.pi,(count,1))
    radius = rng.uniform(.65,7.5,(count,1))
    radius = np.where(rng.random((count,1))<.64, radius*.44+.47,radius)
    cx,cy = np.cos(phase)*radius,np.sin(phase)*radius
    turn = rng.uniform(0,2*np.pi,(count,1))
    dx = np.tile([-1,0,1],nvert//3)[None,:]
    dy = np.repeat(np.linspace(-1,1,nvert//3),3)[None,:]
    scale = rng.uniform(.076,.15,(count,1))
    x = cx+scale*(.36*dx*np.cos(turn)-.5*dy*np.sin(turn))
    y = cy+scale*(.36*dx*np.sin(turn)+.5*dy*np.cos(turn))
    z = terrain_z(x,y)+.002+scale*(dx*dx*rng.uniform(.0,.22,(count,1))+dy*dy*rng.uniform(-.04,.17,(count,1)))
    mesh = bpy.data.meshes.new('Leaf fall')
    mesh.vertices.add(x.size)
    mesh.vertices.foreach_set('co',np.stack([x,y,z],axis=2).astype('f').ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set('vertex_index',tri.ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start',np.arange(len(tri),dtype=np.int32)*3)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(tri),dtype=bool))
    mesh.update(calc_edges=True)
    mesh.uv_layers.new(name='Leaf').uv.foreach_set('vector',uv[tri.ravel()].ravel())
    tint = rng.uniform(.32,1.26,(count,1))*[1.94,.52,.94]
    tint[rng.random(count)<.14] *= [.68,1.84,.76]
    rgba = np.column_stack([tint,np.ones(count)]).astype('f')
    mesh.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',np.repeat(rgba,nvert,axis=0).ravel())
    mesh.materials.append(mat)
    collection.objects.link(bpy.data.objects.new('Scattered oak leaves',mesh))

