"""A summer meadow for the oak, modelled at blade scale.

The scatter is a small set of point clouds. Geometry Nodes keeps every tuft
instanced, including in Cycles, so the blades need no alpha texture.
"""
import bpy
import numpy as np


def _smooth(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3-2*t)


def _foliage_material():
    mat = bpy.data.materials.new("Meadow • Sunlit vegetation")
    mat.use_nodes = True
    mat.diffuse_color = (.115, .162, .036, 1)
    tree = mat.node_tree
    tree.nodes.clear()
    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = x, y
        return n
    color = node('VertexColor', -480, 190)
    color.layer_name = 'Pigment'
    surface = node('BsdfPrincipled', -220, 300)
    surface.inputs['Roughness'].default_value = .65
    surface.inputs['IOR'].default_value = 1.39
    thin = node('BsdfTranslucent', -160, -390)
    mixer = node('MixShader', 180, 200)
    mixer.inputs[0].default_value = .32
    output = node('OutputMaterial', 420, 200)
    link = tree.links.new
    link(color.outputs[0], surface.inputs[0])
    link(color.outputs[0], thin.inputs[0])
    link(surface.outputs[0], mixer.inputs[1])
    link(thin.outputs[0], mixer.inputs[2])
    link(mixer.outputs[0], output.inputs[0])
    return mat


def _template(collection, mat, data):
    pos, tri, rgb = data
    name = f"{collection.name} {len(collection.objects):02d}"
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(pos))
    mesh.vertices.foreach_set('co',np.asarray(pos, 'f').ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set('vertex_index',np.asarray(tri, np.int32).ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start',np.arange(0, tri.size, 3, 'i'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(tri), bool))
    mesh.update(calc_edges=True)
    col = mesh.color_attributes.new(name='Pigment', type='FLOAT_COLOR', domain='POINT')
    col.data.foreach_set('color',np.column_stack((rgb, np.ones(len(pos)))).astype('f').ravel())
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    collection.objects.link(ob)


def _patch(collection, mat, name, ground, templates, xy, scale, heading, choice):
    """Place linked tufts on the local tangent plane at each root."""
    x,y = xy.T
    z = ground(x, y)
    dzdx = (ground(x+.055,y)-ground(x-.055,y))/.11
    dzdy = (ground(x,y+.055)-ground(x,y-.055))/.11
    # Project slopes onto each patch's axes before rolling and pitching it.
    u,v = np.cos(heading), np.sin(heading)
    rotation = np.column_stack((np.arctan(dzdy*u-dzdx*v), -np.arctan(dzdx*u+dzdy*v), heading))
    roots = np.column_stack((xy,z-.009))
    source = bpy.data.collections.new(name+' plants')
    for template in templates:
        _template(source,mat,template)
    mesh = bpy.data.meshes.new(name+' roots')
    mesh.vertices.add(len(roots))
    mesh.vertices.foreach_set('co',roots.astype('f').ravel())
    mesh.update()
    for key, values in [('Size',scale),('Tilt',rotation)]:
        field = mesh.attributes.new(name=key,type='FLOAT_VECTOR',domain='POINT')
        field.data.foreach_set('vector',values.astype('f').ravel())
    field = mesh.attributes.new(name='Plant', type='INT',domain='POINT')
    field.data.foreach_set('value',choice.astype('i').ravel())
    obj = bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    mod = obj.modifiers.new('Grow meadow','NODES')
    graph = bpy.data.node_groups.new(name,'GeometryNodeTree')
    mod.node_group = graph
    for side in ('INPUT','OUTPUT'):
        graph.interface.new_socket(name='Geometry',in_out=side,socket_type='NodeSocketGeometry')
    def node(kind, x, y):
        n = graph.nodes.new(kind)
        n.location = x, y
        return n
    link = graph.links.new
    inst = node('GeometryNodeInstanceOnPoints', 0, 280)
    link(node('NodeGroupInput',-500,300).outputs['Geometry'],inst.inputs['Points'])
    info = node('GeometryNodeCollectionInfo',-490,150)
    info.inputs['Collection'].default_value = source
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True
    link(info.outputs['Instances'], inst.inputs['Instance'])
    for i,(key,target) in enumerate([('Plant','Instance Index'),('Tilt','Rotation'),('Size','Scale')]):
        attr = node('GeometryNodeInputNamedAttribute',-245,110-170*i)
        attr.data_type = 'INT' if i == 0 else 'FLOAT_VECTOR'
        attr.inputs[0].default_value = key
        link(attr.outputs['Attribute'],inst.inputs[target])
    link(inst.outputs[0],node('NodeGroupOutput',260,280).inputs['Geometry'])
    count = np.array([len(t[1]) for t in templates])
    print(name, len(xy),'tufts,',count[choice].sum(),'instanced triangles',flush=True)


def _blade_patch(rng, dryness, fine, curved=False):
    """Ribbons with a darker sheath, a turning tip, and their own bend."""
    tufts, blades = (8,9) if fine else (37,7)
    n = blades*tufts
    radius = .129 if fine else .485
    phase = rng.uniform(0,2*np.pi,(tufts,1))
    roots = np.sqrt(rng.random((tufts,1)))*radius*np.hstack((np.cos(phase),np.sin(phase)))
    roots = np.repeat(roots,blades,axis=0)+rng.normal(0,.014 if fine else .028,(n,2))
    lean = np.repeat(rng.uniform(-.39,.39,(tufts,2)),blades,axis=0)
    a = rng.uniform(-np.pi,np.pi,(n,1))
    heading = np.hstack((np.cos(a),np.sin(a)))
    rise = np.repeat(rng.uniform(.65,1.17,(tufts,1)),blades,axis=0)*rng.uniform(.6,1.29,(n,1))
    height = (.177 if fine else .245)*rise
    bend = rng.uniform(.12,1.28,(n,1))
    tumble = rng.uniform(0,.61,(n,1))*bend**1.2
    turn = a + rng.uniform(-1.2,1.2,(n,1))
    twist = rng.uniform(-1.,1.,(n,1))
    half_width = (.0032 if fine else .0051)*rng.uniform(.57,1.46,(n,1))
    # Adjacent blades mature at slightly different times, with a few dry culms.
    age = dryness+rng.normal(0,.175,(n,1))
    dry = _smooth((age-.24)*1.33)
    dry[rng.random(n)<.065] = .99
    green = np.array([.055,.124,.017]) if fine else np.array([.072,.145,.021])
    pigment = (green*(1-dry)+np.array([.318,.206,.066])*dry)*rng.uniform(.62,1.25,(n,1))
    pigment[:,0] *= rng.uniform(.86,1.1,n)
    pts, colors, faces = [], [], []
    rows = [0,.25,.52,.775] if fine or curved else [0,.54]
    for i,t in enumerate(rows+[1]):
        base = roots+height*(lean*t + heading*bend*(.22*t+.59*t*t))
        z = height*(t-tumble*t**3)-(.017 if fine else .04)*(1-t)
        rgb = pigment*(.235+1.03*t**.68)
        if i == len(rows):
            pts.append(np.hstack((base,z)))
            colors.append(rgb + .055*dry)
            faces.append((2*i-2,2*i-1,2*i))
            break
        angle = turn+twist*t
        half = np.hstack((-np.sin(angle),np.cos(angle)))*(1-.55*t*t)*half_width
        for sign in (-1,1):
            pts.append(np.hstack((base+half*sign,z)))
            colors.append(rgb*(1+.075*sign))
        if i:
            a = 2*i
            faces.extend([(a-2,a-1,a+1),(a-2,a+1,a)])
    tri = np.arange(n)[:,None,None]*len(pts) + np.array(faces)
    return np.stack(pts,axis=1).reshape(-1,3),tri.reshape(-1,3),np.stack(colors,axis=1).reshape(-1,3)


def _seed_heads(rng, green):
    """Several arched stems, each with an open panicle of paired spikelets."""
    p, f, c = [],[],[]
    def ribbon(u,v,half,base,tip):
        i = len(p)
        p.extend([u-half,u+half,v])
        c.extend([base,base,tip])
        f.append((i,i+1,i+2))
    for _ in range(rng.integers(4,8)):
        angle = rng.uniform(-np.pi,np.pi)
        side = np.array([np.cos(angle),np.sin(angle),0.])
        base = rng.uniform(-.145,.145,3)
        base[2] = -.035
        up = np.array([0.,0.,rng.uniform(.29,.59)])
        bow = side*rng.uniform(.05,.224)
        tint = np.array([.22,.235,.046] if green else [.445,.301,.093])*rng.uniform(.8,1.14)
        def point(t):
            return base+up*t+bow*t**2.44
        width = np.cross(side,[0,0,1])*.0016
        for t in (0,.3,.57,.8,1):
            i = len(p)
            p.extend((point(t)-width,point(t)+width))
            c.extend([tint*(.22+.9*t)]*2)
            if t:
                f.extend(((i-2,i-1,i+1),(i-2,i+1,i)))
        for t,s in [(.33,1),(.56,-1)]:
            ribbon(point(t),point(t+.12)+side*s*.082,width*1.9,tint*.45,tint)
        for k,t in enumerate(np.linspace(.79,.996,9)):
            vec = side*np.cos(k*2.4)+width/np.linalg.norm(width)*np.sin(k*2.4)
            axis = point(t+.02)-point(t)+vec*rng.uniform(.006,.016)*(1-t)*5
            s = point(t)
            m = s+axis*.77
            tip = s+axis*1.55
            half = .0028*np.cross(vec,[0,0,1])
            ribbon(m,s,half,tint*1.26,tint)
            ribbon(m,tip,half,tint*1.26,tint*1.5)
    return np.asarray(p), np.asarray(f), np.asarray(c)


def _patchiness(x,y):
    return np.clip(.48+.20*np.cos(.68*x-.41*y+np.sin(.94*y))+
                   .16*np.sin(1.7*x+1.31*y+np.sin(y*1.7))+
                   .11*np.cos(4.43*x-3.8*y)+.08*np.sin(7.2*x+4.4*y),0,1)


def meadow(collection, ground_height):
    rng = np.random.default_rng(39152)
    mat = _foliage_material()
    def sites(step,bounds):
        w,y0,y1 = bounds
        grid = np.mgrid[-w:w:step,y0:y1:step].reshape(2,-1).T
        return grid+rng.uniform(-.45,.45,grid.shape)*step

    def field(xy):
        x,y = xy.T
        r = np.hypot(x,y)
        patch = _patchiness(x,y)
        light = _smooth((r+.45*np.sin(x*2.21)-.86)/4.46)
        extent = _smooth((21.-abs(x))/6)*_smooth((30.-y)/10)*_smooth((y+34)/7)
        return r,patch,light,extent

    def scatter(name, templates, xy, width, height, index):
        heading = rng.uniform(-np.pi,np.pi,len(xy))
        scale = np.column_stack((width,width,height))
        _patch(collection, mat, name, ground_height, templates, xy, scale, heading, index)

    # Fine blades around the exposed roots fade into larger clumps farther away.
    for fine in (False, True):
        tiles = [_blade_patch(rng, dryness, fine) for dryness in np.linspace(.05,.9,18)]
        xy = sites(.177, (5,-5,5)) if fine else sites(.426,(21,-34,30))
        r,wet,light,extent = field(xy)
        if fine:
            density = _smooth((5-r)/1.58)*_smooth((r-.72)/.45)*(.35+.59*wet)
        else:
            density = extent*_smooth((r-1.29)/1.82)*(.86-.597*_smooth((r-7)/11))*(.66+.49*wet)
        xy = xy[rng.random(len(xy))<density]
        r, wet, light, extent = field(xy)
        n = len(xy)
        dry = .72-.71*wet+.087*(1-light)+rng.normal(0,.123,n)
        sizes = rng.uniform(.8,1.22,n)
        width = sizes if fine else sizes*(1+.54*_smooth((r-7)/11))
        high = sizes*(.57+.46*light)*(.62+.72*wet)
        index = np.rint(dry*(len(tiles)-1)).clip(0,len(tiles)-1).astype(int)
        if not fine:
            index[r<5.8] += len(tiles)
            tiles.extend(_blade_patch(rng,d,False,True) for d in np.linspace(.05,.9,18))
        scatter('Fine fescue' if fine else 'Summer grass',tiles,xy,width,high,index)
    tiles = [_seed_heads(rng,k>=6) for k in range(12)]
    xy = sites(.55,(19,-27,24))
    r,wet,light,extent = field(xy)
    xy = xy[rng.random(len(xy)) < extent*light*(.32+.41*wet)*(.93-.55*_smooth((r-7)/10))]
    r,wet,light,extent = field(xy)
    size = rng.uniform(.68,1.19,len(xy))
    index = rng.integers(0,6,len(xy))+(rng.random(len(xy))<wet*.67)*6
    scatter('Seed heads',tiles,xy,size,size*(.62+.73*wet),index)
    # Group nearby flowers in small, irregular drifts.
    flowers = forb_templates(rng)
    spots = sites(.81,(15,-19,18))
    r,wet,light,extent = field(spots)
    keep = rng.random(len(spots))<(.085+wet*.32)*(.38+.62*light)
    patches = spots[keep]
    groups = np.repeat(np.arange(len(patches)),rng.integers(2,6,len(patches)))
    xy = patches[groups]+rng.normal(0,.23,(len(groups),2))
    r,wet,light,extent = field(xy)
    zone = rng.random(len(patches))[groups]
    index = rng.integers(0,3,len(xy))+(zone<.52)*3
    herbs = (zone>.82)|(r<2.72)
    index[herbs] = rng.integers(6,10,herbs.sum())
    nearby = sites(.374,(4,-4,4))
    radius = np.linalg.norm(nearby,axis=1)
    near = nearby[(radius>1)&(radius<3.87)&(rng.random(len(radius))<.54)]
    xy = np.concatenate([xy,near])
    index = np.concatenate([index,rng.integers(6,10,len(near))])
    size = rng.uniform(.72,1.26,len(xy))
    # Keep the wide, low plantain blades clear of the root shoulders.
    keep = np.linalg.norm(xy,axis=1)>2.0
    height = np.where(index<6,size*1.13,size)
    scatter('Meadow flowers and herbs',[f[:3] for f in flowers],xy[keep],size[keep],height[keep],index[keep])



def forb_templates(rng):
    """Oxeye daisies, meadow buttercups, plantains and clover, in metres."""
    def unit(v):
        return v/np.linalg.norm(v)

    def horizontal(angle):
        return np.array([np.cos(angle), np.sin(angle), 0.])

    def grid(points, colours, wrap=False):
        rows, cols, _ = points.shape
        ids = np.arange(points.size//3).reshape(rows, cols) + len(vertices)
        vertices.extend(points.reshape(-1, 3))
        pigment.extend(np.broadcast_to(colours, points.shape).reshape(-1, 3))
        for a, b in zip(ids, ids[1:]):
            for i in range(cols if wrap else cols-1):
                j = (i+1) % cols
                faces.extend([(a[i], a[j], b[j]), (a[i], b[j], b[i])])

    def rings(base, axis, radii, heights, colours, sides):
        axis = unit(axis)
        side = unit(np.cross(axis, [1, 0, 0]))
        angle = np.arange(sides)[:, None]*(2*np.pi/sides)
        spokes = np.cos(angle)*side + np.sin(angle)*np.cross(axis, side)
        p = base + np.asarray(heights)[:, None, None]*axis
        grid(p+spokes*np.asarray(radii)[:, None, None], np.array(colours)[:, None], True)

    def stem(a, b, r, shade=1.):
        rings(a, b-a, [r, r*.76], [0, np.linalg.norm(b-a)],
              [[.045*shade, .064*shade, .011], [.118*shade, .159*shade, .024]], 4)

    def blade(base, ray, normal, span, widths, rise, tint, fold=0.):
        # Across each leaf, turn the margins up around the midrib.
        side = unit(np.cross(ray, normal))
        across = np.array([-1., 0., 1.] if fold else [-1., 1.])[:, None]
        t = np.linspace(0, 1, len(widths))[:, None, None]
        w = np.array(widths)[:, None, None]
        line = base + ray*span*t + normal*np.asarray(rise)[:, None, None]
        points = line + w*(across*side + np.abs(across)*normal*fold)
        grid(points, np.array(tint)[:, None, :]*(1.08-.10*np.abs(across)))

    up = np.array([0., 0., 1.])
    out = []
    rand = rng.uniform
    for i, category in enumerate(['white']*3+['gold']*3+['herb']*4):
        vertices, faces, pigment = [], [], []
        foot = np.array([0., 0., -.009])
        phase = rand(0, 2*np.pi)
        if category != 'herb':
            daisy = category == 'white'
            height = [.31, .385, .435, .263, .323, .36][i]
            crook = horizontal(phase)*rand(.035, .094)
            nodes = [foot + height*t*up + crook*t + horizontal(phase+1.5)*np.sin(np.pi*t)*.018
                     for t in [0., .25, .48, .73, 1.]]
            for j, (a, b) in enumerate(zip(nodes, nodes[1:])):
                stem(a, b, .00165-j*.00023)
                if j == 3:
                    continue
                for k in range(3-j):
                    ray = horizontal(phase+2.4*(j+k))
                    size = (.092-.021*j)*rand(.8, 1.2)
                    base = a + (b-a)*(.205+.1*k)
                    blade(base, ray, up, size, np.array([.008, .092, .047, .11, .005])*size,
                          np.array([0, .23, .41, .5, .48])*size,
                          [[.034,.059,.01],[.054,.103,.013],[.061,.115,.016],
                           [.081,.139,.023],[.105,.159,.032]], .33)
            for j in range(1 if daisy else 3):
                az = 2.4*j + phase
                centre = nodes[-1]
                if j:
                    centre = (nodes[3]+horizontal(az)*rand(.04, .09)+up*rand(.028,.073))
                    stem(nodes[3], centre, .00079)
                normal = unit(up + horizontal(az)*rand(.23, 1.18))
                u = unit(np.cross(normal, [1,0,0]))
                v = np.cross(normal, u)
                w = .006 if daisy else .003
                rings(centre, normal, [w*.49, w, w*.78, w*.014], [-w*.8,0,w*.44,w*.63],
                      [[.06,.082,.012],[.52,.21,.006],[.89,.46,.025],[.63,.245,.01]], 11 if daisy else 7)
                petals = 15+i if daisy else 5
                for k in range(petals):
                    theta = (k+rand(-.09,.09))*2*np.pi/petals
                    ray = u*np.cos(theta)+v*np.sin(theta)
                    size = rand(.012,.018) if daisy else rand(.007,.01)
                    spread = (.00214 if daisy else .00396)*rand(.84,1.22)
                    lift = rand(-.59,.08) if daisy else rand(.27,.74)
                    colours = ([[.53,.434,.181],[.77,.747,.664],[.85,.825,.765],[.79,.78,.724]]
                               if daisy else [[.52,.19,.004],[.89,.46,.003],[.91,.612,.008],[.79,.46,.013]])
                    blade(centre+ray*w*.78, ray, normal, size, spread*np.array([.23,.77,1.,.41]),
                          np.array([0,.075,.09+.55*lift,lift])*size, np.array(colours)*rand(.87,1.), 0 if daisy else .28)
        elif i < 8:
            # Broad plantain. Outer leaves lie low, inner ones catch more light.
            for k in range(12):
                angle = phase+k*2.4
                size = rand(.112,.225)*(1-.039*k)
                t = np.linspace(0,1,7)
                rise = (.36+.082*k)*t + .27*np.sin(t*np.pi)
                colour = np.array([.052,.103,.011])*rand(.62,1.18)
                blade(foot, horizontal(angle), up, size*(1-.045*k),
                      np.array([.014,.034,.126,.189,.171,.098,.004])*size, size*rise,
                      colour*np.array([.34,.67,.95,1.05,1.,1.22,1.4])[:,None], rand(.16,.64))
            for k in range(i-5):
                top = foot+horizontal(k*3.4+phase)*.082+up*rand(.155,.209)
                stem(foot, top, .0014)
                rings(top, top-foot, [.002,.003,.002,.0002], [0,.018,.05,.055],
                      [[.073,.094,.013],[.121,.137,.034],[.185,.143,.044],[.28,.237,.118]], 5)
        else:
            for k in range(7):
                az = phase+k*2.4
                node = foot+horizontal(az)*rand(.016,.087)+up*rand(.073,.17)
                stem(foot, node, .00093)
                for j in range(3):
                    size = rand(.021,.032)
                    blade(node, horizontal(az+j*2*np.pi/3), up, size,
                          size*np.array([.038,.25,.365,.33,.131]),
                          size*np.array([0,.22,.35,.4,.365])*rand(.58,1.7),
                          np.array([[.031,.068,.01],[.042,.089,.017],[.104,.166,.048],
                                    [.056,.118,.021],[.065,.129,.023]])*rand(.79,1.26), .32)
        out.append((np.array(vertices,'f'), np.array(faces,'i'), np.array(pigment,'f'), category))
    return out
