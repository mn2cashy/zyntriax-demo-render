# zyntriax 4k demo: procedural blender scene, cycles cpu
# usage: blender -b --factory-startup -P scene.py -- --chunk 0 --chunks 20 --res 100 --samples 64
import bpy, bmesh, math, sys, os, random
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default):
    if '--' + name in argv:
        return type(default)(argv[argv.index('--' + name) + 1])
    return default

CHUNK = arg('chunk', 0); CHUNKS = arg('chunks', 1)
RES = arg('res', 100); SAMPLES = arg('samples', 64)
STEP = arg('step', 1); START = arg('start', 1); END = arg('end', 300)
OUT = os.path.abspath(arg('out', 'frames')); FONT = os.path.abspath(arg('font', 'font.ttf'))
SAVE = arg('save', ''); NORENDER = '--norender' in argv

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection
random.seed(7)

def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)

def lerp(a, b, t):
    return a + (b - a) * t

IMPACT = 180  # frame the title lands

# ---------- materials ----------
def principled(name, base, metal, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    return m

def emission(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(e.outputs[0], o.inputs[0])
    return m

ORANGE = (1.0, 0.32, 0.06)

# pillars: dark polished metal, rough variation, ~4% get glowing orange tops
pm = bpy.data.materials.new('pillar'); pm.use_nodes = True
nt = pm.node_tree; N = nt.nodes; L = nt.links
b = N['Principled BSDF']
b.inputs['Base Color'].default_value = (0.012, 0.013, 0.016, 1)
b.inputs['Metallic'].default_value = 0.9
oi = N.new('ShaderNodeObjectInfo')
mr = N.new('ShaderNodeMapRange')
mr.inputs['To Min'].default_value = 0.12; mr.inputs['To Max'].default_value = 0.34
L.new(oi.outputs['Random'], mr.inputs['Value']); L.new(mr.outputs['Result'], b.inputs['Roughness'])
gt = N.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.975
L.new(oi.outputs['Random'], gt.inputs[0])
geo = N.new('ShaderNodeNewGeometry'); sep = N.new('ShaderNodeSeparateXYZ')
L.new(geo.outputs['Normal'], sep.inputs[0])
up = N.new('ShaderNodeMath'); up.operation = 'GREATER_THAN'; up.inputs[1].default_value = 0.9
L.new(sep.outputs['Z'], up.inputs[0])
m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'
L.new(gt.outputs[0], m1.inputs[0]); L.new(up.outputs[0], m1.inputs[1])
m2 = N.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 5.0
L.new(m1.outputs[0], m2.inputs[0])
b.inputs['Emission Color'].default_value = (*ORANGE, 1)
L.new(m2.outputs[0], b.inputs['Emission Strength'])

chrome = principled('chrome', (0.96, 0.94, 0.91), 1.0, 0.05)
floor_m = principled('floor', (0.0005, 0.0005, 0.0006), 0.0, 0.9)

# ---------- world ----------
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.003, 0.004, 0.006, 1)

# ---------- title ----------
cu = bpy.data.curves.new('title', 'FONT'); cu.body = 'ZYNTRIAX'
if os.path.exists(FONT):
    cu.font = bpy.data.fonts.load(FONT)
cu.size = 1.7; cu.extrude = 0.16; cu.bevel_depth = 0.03; cu.bevel_resolution = 4
cu.align_x = 'CENTER'; cu.align_y = 'BOTTOM'; cu.space_character = 1.06
title = bpy.data.objects.new('title', cu); col.objects.link(title)
title.rotation_euler = (math.radians(90), 0, 0)
title.data.materials.append(chrome)
bpy.context.view_layer.update()
s = 11.0 / max(title.dimensions.x, 0.01)
title.scale = (s, s, s)
TW = 5.5 + 0.6  # half width of slot carved for the title

def key_path(obj, path, keys, index=None):
    for f, v in keys:
        if index is None:
            setattr(obj, path, v); obj.keyframe_insert(path, frame=f)
        else:
            getattr(obj, path)[index] = v; obj.keyframe_insert(path, index=index, frame=f)

key_path(title, 'location', [(1, -2.6), (150, -2.6), (178, 0.42), (186, 0.28), (300, 0.30)], index=2)

# underline: thin glowing bar that draws itself under the title
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
lm = bpy.data.meshes.new('line'); bm.to_mesh(lm); bm.free()
line = bpy.data.objects.new('line', lm); col.objects.link(line)
line.location = (0, -0.45, 0.08); line.dimensions = (11.0, 0.035, 0.035)
line.data.materials.append(emission('line', ORANGE, 30))
sx = line.scale.x
key_path(line, 'scale', [(1, 0.0001), (196, 0.0001), (228, sx), (300, sx)], index=0)

# ---------- floor + pillars ----------
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=100)
fm = bpy.data.meshes.new('floor'); bm.to_mesh(fm); bm.free()
floor = bpy.data.objects.new('floor', fm); col.objects.link(floor); floor.data.materials.append(floor_m)

bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
bmesh.ops.scale(bm, vec=(0.9, 0.9, 1.0), verts=bm.verts)
bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.035, segments=3, affect='EDGES', profile=0.5, clamp_overlap=True)
pmesh = bpy.data.meshes.new('pillar'); bm.to_mesh(pmesh); bm.free()
pmesh.materials.append(pm)

def bar_x(f):
    return lerp(-32, 32, smooth(1, 125, f))

def height(x, y, n, f):
    h = 0.14 + 0.10 * n
    h += 0.05 * math.sin(f * 0.08 + x * 0.35 + y * 0.5 + n * 3)
    h += 2.4 * math.exp(-((x - bar_x(f)) ** 2) / 5.0) * (0.6 + 0.4 * math.sin(y * 0.7 + n * 6)) * (1 - smooth(110, 135, f))
    if f >= 176:
        r = math.hypot(x, y * 1.4); rf = (f - IMPACT) * 0.55
        h += 1.3 * math.exp(-((r - rf) ** 2) / 2.5) * (1 - smooth(IMPACT, 260, f))
    if abs(x) < TW and abs(y) < 1.2:
        h = lerp(h, 0.02, smooth(140, 170, f))
    return max(h, 0.02)

NX, NY = 48, 28
KF = list(range(0, 303, 2))
for i in range(NX):
    for j in range(NY):
        x = (i - (NX - 1) / 2); y = (j - (NY - 1) / 2); n = random.random()
        o = bpy.data.objects.new(f'p{i}_{j}', pmesh); o.location = (x, y, 0); col.objects.link(o)
        act = bpy.data.actions.new('a'); o.animation_data_create().action = act
        fc = act.fcurves.new('scale', index=2)
        fc.keyframe_points.add(len(KF))
        co = []
        for f in KF:
            co += [f, height(x, y, n, f)]
        fc.keyframe_points.foreach_set('co', co)
        fc.update()

# ---------- light bar sweeping across ----------
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.05, radius2=0.05, depth=60)
cm = bpy.data.meshes.new('bar'); bm.to_mesh(cm); bm.free()
bar = bpy.data.objects.new('bar', cm); col.objects.link(bar)
bar.rotation_euler = (math.radians(90), 0, 0); bar.location = (-32, 0, 3.0)
bar.data.materials.append(emission('bar', (1.0, 0.45, 0.12), 60))
key_path(bar, 'location', [(f, bar_x(f)) for f in range(0, 141, 4)], index=0)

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

area('key', (0, -2, 14), (0, 0, 0), 18, 2500, (0.75, 0.85, 1.0))
area('rim', (0, 9, 4.5), (0, 0, 1.2), 7, 1500, (1.0, 0.55, 0.25))

def softbox(name, loc, target, sx_, sy_, strength, color=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    o.location = loc; o.scale = (sx_, sy_, 1)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    o.data.materials.append(emission(name, color, strength))
    o.visible_camera = False
    return o

# reflections for the chrome: dim wall behind camera, strips overhead, moving sheen strip
softbox('wall', (0, -30, 4), (0, 0, 1), 46, 9, 4.0, (0.85, 0.9, 1.0))
for x in (-7, 0, 7):
    softbox(f'strip{x}', (x, -8, 7), (0, 0, 1), 6, 1.0, 8)
sheen = softbox('sheen', (-26, -26, 3), (0, 0, 1), 0.9, 9, 45)
key_path(sheen, 'location', [(1, -26), (196, -26), (256, 26), (300, 26)], index=0)

# ---------- camera ----------
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); col.objects.link(cam)
scene.camera = cam
tgt = bpy.data.objects.new('tgt', None); col.objects.link(tgt)
c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cd.sensor_width = 36; cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 2.0
key_path(cam, 'location', [(1, (-27, -17, 1.8)), (150, (-10, -19, 3.4)), (300, (0, -12.8, 2.2))])
key_path(tgt, 'location', [(1, (-4, 3, 0.6)), (150, (-1, 1, 0.9)), (300, (0, 0, 1.1))])
key_path(cd, 'lens', [(1, 24), (150, 30), (300, 32)])

# ---------- render settings ----------
r = scene.render; cy = scene.cycles
r.engine = 'CYCLES'; cy.device = 'CPU'
cy.samples = SAMPLES; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.use_denoising = True
try:
    cy.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 4
cy.transmission_bounces = 2; cy.volume_bounces = 0; cy.transparent_max_bounces = 4
cy.caustics_reflective = False; cy.caustics_refractive = False; cy.blur_glossy = 1.0
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
r.resolution_x = 3840; r.resolution_y = 2160; r.resolution_percentage = RES
r.fps = 30; scene.frame_start = START; scene.frame_end = END
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'; r.image_settings.compression = 15
r.use_persistent_data = True
scene.view_settings.view_transform = 'AgX'
for look in ('AgX - Punchy', 'AgX - Medium High Contrast', 'Punchy'):
    try:
        scene.view_settings.look = look; break
    except Exception:
        pass

# compositor: bloom + slight lens dispersion
try:
    scene.use_nodes = True; tree = scene.node_tree; tree.nodes.clear()
    rl = tree.nodes.new('CompositorNodeRLayers')
    gl = tree.nodes.new('CompositorNodeGlare')
    gl.glare_type = 'FOG_GLOW'; gl.quality = 'HIGH'; gl.threshold = 0.9; gl.size = 9; gl.mix = 0.0
    ld = tree.nodes.new('CompositorNodeLensdist'); ld.inputs['Dispersion'].default_value = 0.01
    comp = tree.nodes.new('CompositorNodeComposite')
    tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
    tree.links.new(gl.outputs['Image'], ld.inputs['Image'])
    tree.links.new(ld.outputs['Image'], comp.inputs['Image'])
except Exception as e:
    print('compositor skipped:', e)

if SAVE:
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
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
