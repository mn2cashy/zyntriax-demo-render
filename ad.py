# zyntriax 20s ad: procedural blender scene, cycles cpu
# blender -b --factory-startup -P ad.py -- --chunk 0 --chunks 40 --res 67 --samples 24
import bpy, bmesh, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default):
    if '--' + name in argv:
        return type(default)(argv[argv.index('--' + name) + 1])
    return default

CHUNK = arg('chunk', 0); CHUNKS = arg('chunks', 1)
RES = arg('res', 67); SAMPLES = arg('samples', 24)
STEP = arg('step', 1); START = arg('start', 1); END = arg('end', 600)
OUT = os.path.abspath(arg('out', 'frames'))
SAVE = arg('save', ''); NORENDER = '--norender' in argv

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection

def load_font(path):
    p = os.path.abspath(path)
    return bpy.data.fonts.load(p) if os.path.exists(p) else None

F_HEAD = load_font('font.ttf')        # archivo black
F_WORD = load_font('wordmark.ttf')    # michroma

# ---------- brand ----------
BLUE = (0.002, 0.052, 0.386)          # sampled from logo.png, linear
BLUE_GLOW = (0.03, 0.16, 1.0)
SILVER = (0.45, 0.48, 0.56)
GREEN = (0.05, 1.0, 0.25)

# ---------- helpers ----------
def mat_principled(name, base, metal=0.0, rough=0.3, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    return m

def mat_emit(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs[0])
    return m

def key_emit(m, keys):
    s = m.node_tree.nodes['Emission'].inputs[1]
    for f, v in keys:
        s.default_value = v; s.keyframe_insert('default_value', frame=f)

def obj_from_bm(name, bm, mat=None, parent=None, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    if mat: o.data.materials.append(mat)
    if parent: o.parent = parent
    o.location = loc
    return o

def box(name, size, mat=None, parent=None, loc=(0, 0, 0), bevel=0.0, segs=3):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=segs, affect='EDGES', profile=0.5, clamp_overlap=True)
    return obj_from_bm(name, bm, mat, parent, loc)

def sphere(name, r, mat, parent=None, loc=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=r)
    for f in bm.faces: f.smooth = True
    return obj_from_bm(name, bm, mat, parent, loc)

def cyl(name, r, depth, mat, parent=None, loc=(0, 0, 0), segs=24):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=depth)
    return obj_from_bm(name, bm, mat, parent, loc)

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); col.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o

def text(name, body, size, mat, font=None, parent=None, loc=(0, 0, 0), align='CENTER', valign='BOTTOM',
         extrude=0.06, bevel=0.012, maxw=None, spacing=1.0):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body
    if font: cu.font = font
    cu.size = size; cu.extrude = extrude; cu.bevel_depth = bevel; cu.bevel_resolution = 2
    cu.align_x = align; cu.align_y = valign; cu.space_character = spacing; cu.space_line = 0.9
    o = bpy.data.objects.new(name, cu); col.objects.link(o)
    o.rotation_euler = (math.radians(90), 0, 0)
    if parent: o.parent = parent
    o.location = loc
    o.data.materials.append(mat)
    if maxw:
        bpy.context.view_layer.update()
        w = o.dimensions.x
        if w > maxw:
            s = maxw / w; o.scale = (s, s, s)
    return o

def keys(obj, path, ks, index=None):
    for f, v in ks:
        if index is None:
            setattr(obj, path, v); obj.keyframe_insert(path, frame=f)
        else:
            getattr(obj, path)[index] = v; obj.keyframe_insert(path, index=index, frame=f)

def rise(obj, f0, depth=-4.0, dur=14, rest=0.0):
    """pop up through the floor with a small overshoot"""
    keys(obj, 'location', [(1, depth), (f0, depth), (f0 + dur, rest + 0.12), (f0 + dur + 6, rest)], index=2)

def sink(obj, f0, depth=-4.0, rest=0.0):
    keys(obj, 'location', [(f0, rest), (f0 + 10, depth)], index=2)

# ---------- materials ----------
M_WHITE = mat_principled('white', (0.9, 0.9, 0.92), 0.0, 0.35, (1, 1, 1), 0.35)
M_BLUE_TXT = mat_principled('bluetxt', (0.03, 0.2, 1.0), 0.1, 0.35, BLUE_GLOW, 0.7)
M_URL = mat_principled('url', (0.85, 0.9, 1.0), 0.0, 0.3, (0.6, 0.75, 1.0), 1.2)
M_Z = mat_principled('zmark', (0.02, 0.12, 0.85), 0.75, 0.16, coat=1.0)
M_SILVER = mat_principled('silver', SILVER, 1.0, 0.12)
M_CARD = mat_principled('card', (0.02, 0.025, 0.045), 0.6, 0.22)
M_DARK = mat_principled('dark', (0.01, 0.012, 0.02), 0.3, 0.35)
M_GLOW = mat_emit('glow', BLUE_GLOW, 6.0)
M_SCREEN = mat_emit('screen', (0.08, 0.3, 1.0), 2.5)
M_DOTW = mat_emit('dotw', (1, 1, 1), 3.0)
M_LINEW = mat_emit('linew', (0.8, 0.85, 1.0), 0.8)

# ---------- world + floor ----------
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.0015, 0.002, 0.005, 1)

floor_m = bpy.data.materials.new('floor'); floor_m.use_nodes = True
nt = floor_m.node_tree; N = nt.nodes; L = nt.links
b = N['Principled BSDF']
b.inputs['Base Color'].default_value = (0.004, 0.006, 0.014, 1)
b.inputs['Metallic'].default_value = 0.4; b.inputs['Roughness'].default_value = 0.22
geo = N.new('ShaderNodeNewGeometry'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], sep.inputs[0])
def grid_line(socket):
    m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; m1.inputs[1].default_value = 0.5; L.new(socket, m1.inputs[0])
    fr = N.new('ShaderNodeMath'); fr.operation = 'FRACT'; L.new(m1.outputs[0], fr.inputs[0])
    lt = N.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.018; L.new(fr.outputs[0], lt.inputs[0])
    return lt.outputs[0]
mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'
L.new(grid_line(sep.outputs['X']), mx.inputs[0]); L.new(grid_line(sep.outputs['Y']), mx.inputs[1])
ay = N.new('ShaderNodeMath'); ay.operation = 'ABSOLUTE'; L.new(sep.outputs['Y'], ay.inputs[0])
fade = N.new('ShaderNodeMapRange'); fade.inputs['From Min'].default_value = 4; fade.inputs['From Max'].default_value = 26
fade.inputs['To Min'].default_value = 1; fade.inputs['To Max'].default_value = 0; L.new(ay.outputs[0], fade.inputs['Value'])
mf = N.new('ShaderNodeMath'); mf.operation = 'MULTIPLY'; L.new(mx.outputs[0], mf.inputs[0]); L.new(fade.outputs['Result'], mf.inputs[1])
ms = N.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 1.6; L.new(mf.outputs[0], ms.inputs[0])
b.inputs['Emission Color'].default_value = (*BLUE_GLOW, 1); L.new(ms.outputs[0], b.inputs['Emission Strength'])

bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1)
bmesh.ops.scale(bm, vec=(260, 80, 1), verts=bm.verts)
fl = obj_from_bm('floor', bm, floor_m, loc=(80, 10, 0))

# ---------- logo ----------
# Z outline traced from zyntriax.com/assets/img/logo.png (pixels, y down)
ZPTS = [(155, 92), (139, 115), (221, 115), (223, 117), (201, 142), (185, 144), (138, 198), (138, 215), (145, 217),
        (251, 215), (267, 193), (184, 193), (182, 190), (204, 166), (217, 165), (267, 108), (266, 92)]
def z_mark(name, height):
    xs = [p[0] for p in ZPTS]; ys = [p[1] for p in ZPTS]
    cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2; s = height / (max(ys) - min(ys))
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    sp = cu.splines.new('POLY'); sp.points.add(len(ZPTS) - 1)
    for i, (x, y) in enumerate(ZPTS):
        sp.points[i].co = ((x - cx) * s, -(y - cy) * s, 0, 1)
    sp.use_cyclic_u = True
    cu.extrude = 0.22; cu.bevel_depth = 0.035; cu.bevel_resolution = 3
    o = bpy.data.objects.new(name, cu); col.objects.link(o)
    o.data.materials.append(M_Z)
    return o

LOGO_X = 0.0
logo = empty('logo', (LOGO_X, 0, 0))
zm = z_mark('z', 3.0); zm.parent = logo
zm.rotation_euler = (math.radians(90), 0, 0); zm.location = (0, 0, 3.75)
# intro: spins in from far behind, lands frame 72. outro: quick spin again, lands frame 528
keys(zm, 'location', [(1, (0, 30, 3.75)), (72, (0, 0, 3.75)), (520, (0, 0, 3.75)), (528, (0, -0.4, 3.75)), (536, (0, 0, 3.75))])
keys(zm, 'rotation_euler', [(1, (math.radians(90), 0, math.radians(-540))), (72, (math.radians(90), 0, 0)),
                            (512, (math.radians(90), 0, 0)), (530, (math.radians(90), 0, math.radians(360)))])

# wordmark letters pop up one by one under the Z
letters = []
lx0 = -3.45
for i, ch in enumerate('ZYNTRIAX'):
    e = empty(f'wm{i}', (lx0 + i * 0.985, 0, 0), logo)
    t = text(f'wmt{i}', ch, 0.82, M_SILVER, F_WORD, e, (0, 0, 1.15), extrude=0.05, bevel=0.01)
    rise(e, 82 + i * 3, depth=-2.5, dur=10)
    letters.append(e)

url = empty('url', (0, 0, 0), logo)
text('urlt', 'zyntriax.com', 0.5, M_URL, F_WORD, url, (0, -0.3, 0.25), extrude=0.03, bevel=0.006)
rise(url, 540, depth=-1.5, dur=10)

ring_m = mat_emit('ring', BLUE_GLOW, 0.0)
rc = bpy.data.curves.new('ring', 'CURVE'); rc.dimensions = '3D'; rc.bevel_depth = 0.02; rc.bevel_resolution = 2
sp = rc.splines.new('POLY'); sp.points.add(63)
for k in range(64):
    a = k / 64 * math.tau; sp.points[k].co = (math.cos(a), math.sin(a), 0, 1)
sp.use_cyclic_u = True
ring = bpy.data.objects.new('ring', rc); col.objects.link(ring); ring.location = (LOGO_X, 0, 0.03)
ring.data.materials.append(ring_m)
keys(ring, 'scale', [(1, (0.1, 0.1, 1)), (72, (0.1, 0.1, 1)), (100, (14, 14, 1)), (528, (0.1, 0.1, 1)), (556, (14, 14, 1))])
key_emit(ring_m, [(71, 0), (72, 25), (100, 0), (527, 0), (528, 25), (556, 0)])

# ---------- station B: hook ----------
BX = 40.0
for i, (line, mat) in enumerate((('Find you.', M_WHITE), ('Book you.', M_WHITE), ('Pay you.', M_BLUE_TXT))):
    e = empty(f'hook{i}', (BX - 4.0, 0, 0))
    text(f'hookt{i}', line, 1.25, mat, F_HEAD, e, (0, 0, 3.55 - i * 1.45), align='LEFT', extrude=0.12, bevel=0.015)
    rise(e, 124 + i * 15, depth=-6, dur=10)
sub = empty('hooksub', (BX - 4.0, 0, 0))
text('hooksubt', 'Websites, apps and booking systems for small businesses.', 0.4, M_WHITE, F_HEAD, sub,
     (0, 0, 0.35), align='LEFT', extrude=0.02, bevel=0.004, maxw=9.4)
rise(sub, 178, depth=-1.5, dur=10)

# ---------- station C: four things we build ----------
CX = 80.0
hdr = empty('whdr', (CX, 0, 0))
text('whdrt', 'What we build', 0.62, M_WHITE, F_HEAD, hdr, (0, 0, 4.55), extrude=0.05)
rise(hdr, 214, depth=-6, dur=10)

def icon_browser(p):
    box('br', (1.5, 0.06, 1.05), M_DARK, p, (0, -0.12, 0), bevel=0.03)
    box('brbar', (1.5, 0.07, 0.2), M_GLOW, p, (0, -0.15, 0.43))
    for k in range(3): sphere(f'brd{k}', 0.04, M_DOTW, p, (-0.6 + k * 0.13, -0.2, 0.43))
    for k, w in enumerate((1.1, 0.8, 0.95)): box(f'brl{k}', (w, 0.07, 0.07), M_LINEW, p, (-0.6 + w / 2, -0.17, 0.12 - k * 0.22))

def icon_calendar(p):
    box('cal', (1.25, 0.07, 1.1), M_DARK, p, (0, -0.12, 0), bevel=0.03)
    box('calbar', (1.25, 0.08, 0.24), M_GLOW, p, (0, -0.16, 0.43))
    for k in (-1, 1):
        c = cyl(f'calr{k}', 0.05, 0.3, M_SILVER, p, (k * 0.3, -0.2, 0.6))
    for r in range(3):
        for c in range(4):
            m = M_GLOW if (r, c) == (1, 2) else M_LINEW
            box(f'cs{r}{c}', (0.17, 0.07, 0.13), m, p, (-0.39 + c * 0.26, -0.17, 0.12 - r * 0.22))

def icon_phone(p):
    box('ph', (0.72, 0.1, 1.35), M_DARK, p, (0, -0.12, 0), bevel=0.09)
    box('phs', (0.6, 0.06, 1.16), M_SCREEN, p, (0, -0.18, 0))
    for k in range(3): box(f'phl{k}', (0.4, 0.07, 0.08), M_DOTW, p, (0, -0.22, 0.3 - k * 0.2))

def icon_gear(p, f0):
    g = empty('gear', (0, -0.15, 0), p)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.42, radius2=0.42, depth=0.14)
    for k in range(10):
        a = k / 10 * math.tau
        t = bmesh.ops.create_cube(bm, size=1.0)
        vs = t['verts']
        bmesh.ops.scale(bm, vec=(0.16, 0.16, 0.14), verts=vs)
        bmesh.ops.translate(bm, vec=(0.5, 0, 0), verts=vs)
        bmesh.ops.rotate(bm, verts=vs, cent=(0, 0, 0), matrix=__import__('mathutils').Matrix.Rotation(a, 3, 'Z'))
    go = obj_from_bm('gearm', bm, mat_principled('gearm', (0.05, 0.25, 1.0), 0.9, 0.2), g)
    go.rotation_euler = (math.radians(90), 0, 0)
    sphere('gearhub', 0.13, M_GLOW, g, (0, -0.08, 0))
    keys(g, 'rotation_euler', [(f0, 0), (f0 + 200, math.radians(-360))], index=1)
    for fc in g.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

CARDS = [('01', 'Websites', icon_browser), ('02', 'Booking &\nordering', icon_calendar),
         ('03', 'Phone apps', icon_phone), ('04', 'Automations', icon_gear)]
for i, (num, title, icon) in enumerate(CARDS):
    x = CX - 4.95 + i * 3.3
    e = empty(f'card{i}', (x, 0, 0))
    box(f'cardb{i}', (2.95, 0.16, 3.6), M_CARD, e, (0, 0, 2.1), bevel=0.08)
    box(f'cardg{i}', (3.05, 0.04, 3.7), M_GLOW, e, (0, 0.14, 2.1), bevel=0.06)
    ip = empty(f'icon{i}', (0, -0.08, 3.0), e)
    if icon is icon_gear: icon(ip, 230)
    else: icon(ip)
    text(f'cardn{i}', num, 0.34, M_BLUE_TXT, F_HEAD, e, (-1.2, -0.1, 1.72), align='LEFT', extrude=0.02, bevel=0.004)
    text(f'cardt{i}', title, 0.4, M_WHITE, F_HEAD, e, (-1.2, -0.1, 1.42), align='LEFT', valign='TOP',
         extrude=0.03, bevel=0.005, maxw=2.45)
    rise(e, 226 + i * 15, depth=-4.6, dur=12)

# ---------- station D: proof ----------
DX = 120.0
ph = empty('phdr', (DX, 0, 0))
text('phdrt', 'Real work, live now.', 0.78, M_WHITE, F_HEAD, ph, (0, 0, 4.2), extrude=0.06, maxw=10.5)
rise(ph, 364, depth=-6, dur=10)
SITES = ['brightonandhovetaxi.co.uk', 'syrbuilding.co.uk', 'udtouch.co.uk']
TAGS = ['taxi booking platform', 'builder: viewings + tile shop', 'cleaning: instant prices']
for i, (site, tag) in enumerate(zip(SITES, TAGS)):
    z = 2.95 - i * 1.15
    e = empty(f'pill{i}', (DX, 0, 0))
    box(f'pillb{i}', (10.0, 0.25, 0.92), M_CARD, e, (0, 0, z), bevel=0.2, segs=4)
    box(f'pillg{i}', (10.1, 0.04, 1.0), M_GLOW, e, (0, 0.15, z), bevel=0.2, segs=4)
    dm = mat_emit(f'live{i}', GREEN, 4.0)
    key_emit(dm, [(f, 4.0 + 3.0 * math.sin(f * 0.35 + i)) for f in range(370, 452, 4)])
    sphere(f'pilld{i}', 0.11, dm, e, (-4.5, -0.15, z))
    text(f'pillt{i}', site, 0.42, M_WHITE, F_HEAD, e, (-4.2, -0.15, z - 0.15), align='LEFT', extrude=0.02, bevel=0.004, maxw=5.2)
    text(f'pilltag{i}', tag, 0.24, M_BLUE_TXT, F_HEAD, e, (4.6, -0.15, z - 0.09), align='RIGHT', extrude=0.015, bevel=0.003, maxw=3.4)
    keys(e, 'location', [(1, DX - 22), (372 + i * 12, DX - 22), (386 + i * 12, DX + 0.25), (392 + i * 12, DX)], index=0)

# ---------- station E: offer ----------
EX = 160.0
for i, (line, mat, sz) in enumerate((('Free quote in 24 hours.', M_WHITE, 0.95), ('Fixed price before we start.', M_BLUE_TXT, 0.95))):
    e = empty(f'offer{i}', (EX, 0, 0))
    text(f'offert{i}', line, sz, mat, F_HEAD, e, (0, 0, 2.75 - i * 1.4), extrude=0.09, maxw=11.0)
    rise(e, 458 + i * 15, depth=-6, dur=10)
os_ = empty('offersub', (EX, 0, 0))
text('offersubt', 'One person from start to launch.', 0.36, M_WHITE, F_HEAD, os_, (0, 0, 0.45), extrude=0.02, maxw=8)
rise(os_, 486, depth=-1.5, dur=10)

# ---------- lights ----------
def area(name, loc, target, size, energy, color, size_y=None):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.color = color
    if size_y:
        d.shape = 'RECTANGLE'; d.size = size; d.size_y = size_y
    else:
        d.size = size
    o = bpy.data.objects.new(name, d); col.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o

def softbox(name, loc, target, sx, sy, strength, color=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    o = obj_from_bm(name, bm, mat_emit(name, color, strength), loc=loc)
    o.scale = (sx, sy, 1)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    o.visible_camera = False
    return o

for sx in (0.0, 40.0, 80.0, 120.0, 160.0):
    area(f'key{sx}', (sx - 3, -9, 11), (sx, 0, 1.5), 12, 1800, (0.85, 0.9, 1.0))
    area(f'rim{sx}', (sx, 12, 11), (sx, 0, 2), 6, 2600, (0.25, 0.45, 1.0))
    softbox(f'wall{sx}', (sx, -30, 4), (sx, 0, 2), 34, 9, 3.0, (0.85, 0.9, 1.0))
    for k in (-6, 0, 6):
        softbox(f'strip{sx}{k}', (sx + k, -7, 8), (sx, 0, 2), 5, 0.8, 6)
sheen = softbox('sheen', (-24, -24, 4), (0, 0, 3), 0.9, 10, 40)
keys(sheen, 'location', [(1, -24), (74, -24), (110, 24), (111, -24), (530, -24), (566, 24)], index=0)
for fc in sheen.animation_data.action.fcurves:
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

# ---------- camera ----------
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); col.objects.link(cam); scene.camera = cam
tgt = empty('tgt')
c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cd.sensor_width = 36; cd.lens = 35; cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 4.0
HOLDS = [  # (f0, f1, cam0, cam1, tgt0, tgt1)
    (1, 110, (0, -24, 3.6), (0, -13.2, 2.9), (0, 0, 2.9), (0, 0, 2.7)),
    (122, 206, (40, -13.0, 2.4), (40, -12.0, 2.4), (40, 0, 2.3), (40, 0, 2.3)),
    (218, 352, (80, -15.2, 2.5), (80, -14.0, 2.5), (80, 0, 2.5), (80, 0, 2.5)),
    (364, 444, (120, -13.8, 2.5), (120, -12.8, 2.5), (120, 0, 2.6), (120, 0, 2.6)),
    (456, 502, (160, -13.2, 2.2), (160, -12.4, 2.2), (160, 0, 2.0), (160, 0, 2.0)),
    (516, 600, (0, -14.6, 2.9), (0, -12.6, 2.8), (0, 0, 2.6), (0, 0, 2.6)),
]
def vlerp(a, b, t): return tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
def ease(t): return t * t * (3 - 2 * t)
def cam_at(f):
    for i, (f0, f1, c0, c1, t0, t1) in enumerate(HOLDS):
        if f0 <= f <= f1:
            u = (f - f0) / (f1 - f0)
            if i == 0: u = 1 - (1 - u) ** 2
            return vlerp(c0, c1, u), vlerp(t0, t1, u)
        if i + 1 < len(HOLDS) and f1 < f < HOLDS[i + 1][0]:
            n = HOLDS[i + 1]; u = ease((f - f1) / (n[0] - f1))
            return vlerp(c1, n[2], u), vlerp(t1, n[4], u)
    return HOLDS[-1][3], HOLDS[-1][5]
for f in range(0, 602):
    cl, tl = cam_at(max(f, 1))
    cam.location = cl; cam.keyframe_insert('location', frame=f)
    tgt.location = tl; tgt.keyframe_insert('location', frame=f)
for o in (cam, tgt):
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

# ---------- render ----------
r = scene.render; cy = scene.cycles
r.engine = 'CYCLES'; cy.device = 'CPU'
cy.samples = SAMPLES; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3
cy.transmission_bounces = 1; cy.volume_bounces = 0; cy.transparent_max_bounces = 4
cy.caustics_reflective = False; cy.caustics_refractive = False; cy.blur_glossy = 1.0
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
r.resolution_x = 3840; r.resolution_y = 2160; r.resolution_percentage = RES
r.fps = 30; scene.frame_start = START; scene.frame_end = END
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'; r.image_settings.compression = 15
r.use_persistent_data = True
scene.view_settings.view_transform = 'AgX'
for look in ('AgX - Punchy', 'AgX - Medium High Contrast', 'Punchy'):
    try: scene.view_settings.look = look; break
    except Exception: pass

try:
    scene.use_nodes = True; tree = scene.node_tree; tree.nodes.clear()
    rl = tree.nodes.new('CompositorNodeRLayers')
    gl = tree.nodes.new('CompositorNodeGlare')
    gl.glare_type = 'FOG_GLOW'; gl.quality = 'HIGH'; gl.threshold = 0.9; gl.size = 8; gl.mix = 0.0
    ld = tree.nodes.new('CompositorNodeLensdist'); ld.inputs['Dispersion'].default_value = 0.008
    comp = tree.nodes.new('CompositorNodeComposite')
    tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
    tree.links.new(gl.outputs['Image'], ld.inputs['Image'])
    tree.links.new(ld.outputs['Image'], comp.inputs['Image'])
except Exception as e:
    print('compositor skipped:', e)

if SAVE:
    try: bpy.ops.file.pack_all()
    except Exception: pass
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(SAVE))

if not NORENDER:
    frames = list(range(START, END + 1, STEP))[CHUNK::CHUNKS]
    os.makedirs(OUT, exist_ok=True)
    print('rendering frames', frames, flush=True)
    for f in frames:
        scene.frame_set(f)
        r.filepath = os.path.join(OUT, f'frame_{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print('done frame', f, flush=True)
