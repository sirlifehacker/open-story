"""Open Story theatre set: builds a small repertory cinema in Blender, bakes path-traced light into the vertices, and writes one binary file for the page.

  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_hall.py -- <out dir> preview [samples] [exposure]
  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_hall.py -- <out dir> bake [samples]

--factory-startup keeps Blender's installed add-ons from loading (one of them calls its own service on startup).

preview: two quick Cycles renders (preview-a.png, preview-b.png) to judge the model and the light.
bake:    two light layers per vertex (A = house lights and practicals, B = light from the screen alone), a grid of light probes for
         people and props, and theatre.bin (+ theatre.json for reading).

Blender axes: X across the room, +Y toward the screen, Z up. The page uses x = X, y = Z, z = -Y.
"""
import bpy, bmesh, math, sys, json, os, time
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else '.'
MODE = argv[1] if len(argv) > 1 else 'preview'
SAMPLES = int(argv[2]) if len(argv) > 2 else (96 if MODE == 'preview' else 256)
EXPOSURE = float(argv[3]) if len(argv) > 3 else 0.0
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
def log(*a): print('[theatre %6.1fs]' % (time.time() - T0), *a, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection

# ---------------------------------------------------------------- room numbers
# A modern hall after the reference recording: dark walls with vertical light strips, a black ceiling of small spots, plush recliners, a low stage.
HW, YB, YF, H = 5.8, -7.6, 7.6, 5.4           # half width, back wall, front wall, ceiling
STAGE_Y, STAGE_H = 6.1, 0.42
SCR = dict(x0=-4.6, x1=4.6, z0=1.0, z1=4.85, y=7.52)
ROWS = [3.3 - 1.2 * k for k in range(8)]      # row centre lines, row A (front) first
PITCH = 0.62
AISLE = 0.7                                   # half width of the centre aisle
SEAT_X = [AISLE + PITCH / 2 + PITCH * i for i in range(6)]
BLOCK_X1 = AISLE + PITCH * 6
STRIP_Y = [round(-7.1 + .5 * i, 3) for i in range(27)]
DOWN_X, DOWN_Y = [-4.0, -1.35, 1.35, 4.0], [-6.6, -4.8, -3.0, -1.2, 0.6, 2.4, 4.2]
BOOTH = (0.0, -7.56, 4.3)

# ---------------------------------------------------------------- materials
MATS = {}
def mat(name, color, rough=0.85):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(b.outputs['BSDF'], o.inputs['Surface'])
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    m['bsdf'] = b.name
    MATS[name] = m
    return m
def emit(name, color, strength):
    b = MATS[name].node_tree.nodes[MATS[name]['bsdf']]
    b.inputs['Emission Color'].default_value = (*color, 1)
    b.inputs['Emission Strength'].default_value = strength

mat('fabric', (.115, .105, .095)); mat('frame', (.02, .02, .02), .5)
mat('wood', (.06, .05, .042), .5); mat('carpet', (.05, .046, .043)); mat('wallfab', (.05, .044, .04))
mat('ceiling', (.014, .014, .015)); mat('black', (.01, .01, .01)); mat('metal', (.2, .19, .18), .4)
mat('door', (.04, .035, .03), .5); mat('screen', (.8, .8, .8), .9)
for n in ('em_strip', 'em_led', 'em_down', 'em_exit', 'em_booth', 'em_port'): mat(n, (.02, .02, .02))
mat('probe', (.5, .5, .5))
STRIP = ((1, .76, .5), 22.0)                  # the wall strips light the room as real glowing geometry
EM_LOOK = {'em_strip': STRIP, 'em_led': ((1, .8, .55), 30), 'em_down': ((1, .78, .55), 40), 'em_exit': ((.1, 1, .35), 4),
           'em_booth': ((.9, .95, 1), 20), 'em_port': ((1, .7, .4), 1.5)}

# ---------------------------------------------------------------- mesh helpers
def slice_bm(bm, step):
    """Cut the mesh on a regular lattice so no edge is longer than the step: baked light needs vertices to live on."""
    for ax in range(3):
        s = step[ax]
        if not s: continue
        lo = min(v.co[ax] for v in bm.verts); hi = max(v.co[ax] for v in bm.verts)
        n = Vector((0, 0, 0)); n[ax] = 1
        k = math.floor(lo / s + 1e-6) + 1
        while k * s < hi - 1e-4:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=n * (k * s), plane_no=n, clear_inner=False, clear_outer=False)
            k += 1

def box(bm, a, b, mi):
    S = Matrix.Diagonal((b[0] - a[0], b[1] - a[1], b[2] - a[2], 1))
    M = Matrix.Translation(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)) @ S
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    faces = set()
    for v in r['verts']:
        for f in v.link_faces: faces.add(f)
    for f in faces: f.material_index = mi

def quad(bm, pts, mi):
    f = bm.faces.new([bm.verts.new(p) for p in pts]); f.material_index = mi; return f

def disc(bm, c, r, normal, mi, seg=10):
    n = Vector(normal).normalized(); u = n.orthogonal().normalized(); w = n.cross(u)
    vs = [bm.verts.new(Vector(c) + (u * math.cos(2 * math.pi * i / seg) + w * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)]
    f = bm.faces.new(vs); f.material_index = mi
    if f.normal.dot(n) < 0: f.normal_flip()

def grid(bm, fn, nu, nv, mi, flip=False):
    """fn(u, v) -> point, u and v in 0..1."""
    vs = [[bm.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            q = [vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]]
            f = bm.faces.new(q[::-1] if flip else q); f.material_index = mi

def slab(w, h, t, r, lat, open_back=False, bulge=None, soft=0.03, both=False):
    """A rounded cushion: x across (centred), z up from 0 to h, y from 0 (back) to t (front)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * w, v.co.y * t + t / 2, v.co.z * h + h / 2))
    ce = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co).normalized().y) > .99]
    if r > 0: bmesh.ops.bevel(bm, geom=ce, offset=r, segments=4, profile=.5, affect='EDGES')
    if soft > 0:
        fe = [e for e in bm.edges if (e.verts[0].co.y > t - 1e-5 and e.verts[1].co.y > t - 1e-5) or (both and e.verts[0].co.y < 1e-5 and e.verts[1].co.y < 1e-5)]
        bmesh.ops.bevel(bm, geom=fe, offset=min(soft, t * .45), segments=3, profile=.5, affect='EDGES')
    slice_bm(bm, (lat, 0, lat))
    if open_back:
        bm.normal_update()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y < -.9], context='FACES')
    if bulge:
        for v in bm.verts:
            if v.co.y > t - 1e-5: v.co.y += bulge(v.co.x, v.co.z)
            elif both and v.co.y < 1e-5: v.co.y -= bulge(v.co.x, v.co.z)
    return bm

def append(dst, src, M, mi=None):
    me = bpy.data.meshes.new('tmp'); src.to_mesh(me)
    n0, f0 = len(dst.verts), len(dst.faces)
    dst.from_mesh(me)
    dst.verts.ensure_lookup_table(); dst.faces.ensure_lookup_table()
    for i in range(n0, len(dst.verts)): dst.verts[i].co = M @ dst.verts[i].co
    if mi is not None:
        for i in range(f0, len(dst.faces)): dst.faces[i].material_index = mi
    bpy.data.meshes.remove(me)

def append_mesh(dst, me, M):
    n0 = len(dst.verts)
    dst.from_mesh(me); dst.verts.ensure_lookup_table()
    for i in range(n0, len(dst.verts)): dst.verts[i].co = M @ dst.verts[i].co

def to_object(name, bm, mats, sharp=40):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and (e.calc_face_angle(0) > math.radians(sharp) or e.link_faces[0].material_index != e.link_faces[1].material_index)]
    bmesh.ops.split_edges(bm, edges=edges)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    return ob

LIGHTS = []        # blender light objects, layer A
BULBS = []         # for the page: where each lamp is, so the lens can draw it as a disc
def three(p): return [round(p[0], 4), round(p[2], 4), round(-p[1], 4)]
def light(kind, loc, color, power, radius=.03, spot=None, aim=None, blend=.4):
    d = bpy.data.lights.new(kind, 'SPOT' if spot else 'POINT')
    d.color = color; d.energy = power; d.shadow_soft_size = radius
    if spot: d.spot_size = math.radians(spot); d.spot_blend = blend
    o = bpy.data.objects.new(kind, d); o.location = loc; COL.objects.link(o)
    if aim: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    LIGHTS.append(o); return o

# ---------------------------------------------------------------- seats: plush recliners
SEATM = ['fabric', 'frame', 'em_led']
UP = Matrix.Rotation(math.radians(90), 4, 'X')        # lays a slab down: its bulged face looks up
def back_bulge(x, z):
    u, v = x / .27, z / .74 * 2 - 1
    return .05 * (1 - abs(u) ** 3) * (1 - abs(v) ** 3.5)
def cush_bulge(x, z):
    return .03 * (1 - abs(x / .25) ** 3) * (1 - abs(z / .56 * 2 - 1) ** 3)
seat = bmesh.new()
RECL = Matrix.Translation((0, -.44, .40)) @ Matrix.Rotation(math.radians(12), 4, 'X')
b = slab(.54, .74, .18, .17, .09, bulge=back_bulge, soft=.05, both=True); append(seat, b, RECL, 0); b.free()
b = slab(.50, .56, .34, .05, .12, bulge=cush_bulge, soft=.05); append(seat, b, Matrix.Translation((0, .34, .12)) @ UP, 0); b.free()
box(seat, (-.24, -.2, 0), (.24, .28, .125), 1)
seat_me = bpy.data.meshes.new('seat'); seat.to_mesh(seat_me); seat.free()

arm = bmesh.new()
b = slab(.12, .60, .54, .045, .15, soft=.045); append(arm, b, Matrix.Translation((0, .36, .12)) @ UP, 0); b.free()
box(arm, (-.05, -.2, 0), (.05, .3, .125), 1)
arm_me = bpy.data.meshes.new('arm'); arm.to_mesh(arm_me); arm.free()

seats = bmesh.new()
SEAT_POS = []
for ri, ry in enumerate(ROWS):
    for side in (-1, 1):
        for si, sx in enumerate(SEAT_X):
            append_mesh(seats, seat_me, Matrix.Translation((side * sx, ry, 0)))
            n = (6 - si) if side < 0 else (7 + si)
            SEAT_POS.append(dict(p=three((side * sx, ry, 0)), row='ABCDEFGH'[ri], n=n))
        for i in range(7):
            x = side * (AISLE + PITCH * i)
            append_mesh(seats, arm_me, Matrix.Translation((x, ry, 0)))
            if i in (0, 6):                                   # aisle ends carry a small floor light
                face = (-1 if i == 0 else 1) * side
                xs = x + face * .0605
                q = [(xs, .02, .16), (xs, .07, .16), (xs, .07, .185), (xs, .02, .185)]
                f = seats.faces.new([seats.verts.new((a_, ry + b_, c_)) for a_, b_, c_ in q]); f.material_index = 2
                if f.normal.x * face < 0: f.normal_flip()
                light('led', (x + face * .09, ry + .045, .175), (1, .8, .55), .9, .008, spot=150, aim=(x + face * .6, ry + .045, -.3), blend=.6)
                BULBS.append(dict(p=three((xs + face * .004, ry + .045, .172)), c=[2.6, 2.0, 1.3], r=.014, k='led'))
seats_ob = to_object('seats', seats, SEATM)
log('seats', len(seats_ob.data.vertices), 'verts')

# ---------------------------------------------------------------- room
ROOMM = ['carpet', 'wallfab', 'wood', 'ceiling', 'black', 'metal', 'door', 'screen', 'em_strip', 'em_down', 'em_exit', 'em_booth', 'em_port']
R = {m: i for i, m in enumerate(ROOMM)}
room = bmesh.new()
quad(room, [(-HW, YB, 0), (HW, YB, 0), (HW, STAGE_Y, 0), (-HW, STAGE_Y, 0)], R['carpet'])
quad(room, [(-HW, YB, H), (-HW, YF, H), (HW, YF, H), (HW, YB, H)], R['ceiling'])
quad(room, [(-HW, YB, 0), (-HW, YF, 0), (-HW, YF, H), (-HW, YB, H)], R['wallfab'])
quad(room, [(HW, YB, 0), (HW, YB, H), (HW, YF, H), (HW, YF, 0)], R['wallfab'])
quad(room, [(-HW, YB, 0), (-HW, YB, H), (HW, YB, H), (HW, YB, 0)], R['wallfab'])
quad(room, [(-HW, YF, 0), (HW, YF, 0), (HW, YF, H), (-HW, YF, H)], R['black'])
slice_bm(room, (.15, .1, .2))
part = bmesh.new()
STRIPS = []
for s in (-1, 1):
    for sy in STRIP_Y:
        if s < 0 and 4.3 < sy < 5.5: continue                    # the side exit sits here
        x0, x1 = (HW - .032, HW) if s > 0 else (-HW, -HW + .032)
        box(part, (x0, sy - .011, .22), (x1, sy + .011, H - .5), R['em_strip'])
        STRIPS.append(dict(a=three((s * (HW - .034), sy, .22)), b=three((s * (HW - .034), sy, H - .5))))
    box(part, (min(s * HW, s * (HW - .02)), YB, 0), (max(s * HW, s * (HW - .02)), STAGE_Y, .12), R['black'])      # skirting
box(part, (-HW, YB, 0), (HW, YB + .02, .12), R['black'])
# doors, exit sign, booth window, lobby portholes
box(part, (-.98, YB, 0), (.98, YB + .05, 2.28), R['wood'])
box(part, (-.9, YB, 0), (-.01, YB + .065, 2.2), R['door']); box(part, (.01, YB, 0), (.9, YB + .065, 2.2), R['door'])
for sx in (-.45, .45):
    disc(part, (sx, YB + .068, 1.62), .13, (0, 1, 0), R['em_port'], 16)
    light('port', (sx, YB + .2, 1.62), (1, .7, .4), 1.6, .1)
    BULBS.append(dict(p=three((sx, YB + .07, 1.62)), c=[1.2, .8, .42], r=.12, k='port'))
box(part, (-.21, YB, 2.40), (.21, YB + .05, 2.58), R['em_exit'])
light('exit', (0, YB + .2, 2.49), (.12, 1, .36), 2.0, .08)
BULBS.append(dict(p=three((0, YB + .06, 2.49)), c=[.35, 3.0, 1.05], r=.09, k='exit'))
quad(part, [(-.3, YB + .012, 4.15), (-.3, YB + .012, 4.45), (.3, YB + .012, 4.45), (.3, YB + .012, 4.15)], R['em_booth'])
box(part, (-.36, YB, 4.09), (.36, YB + .01, 4.51), R['black'])
BULBS.append(dict(p=three((0, YB + .05, 4.3)), c=[9, 9.5, 10], r=.035, k='booth'))
# side exit near the screen, left wall
box(part, (-HW, 4.4, 0), (-HW + .05, 5.4, 2.15), R['door'])
box(part, (-HW, 4.69, 2.3), (-HW + .05, 5.11, 2.48), R['em_exit'])
light('exit', (-HW + .2, 4.9, 2.39), (.12, 1, .36), 2.0, .08)
BULBS.append(dict(p=three((-HW + .06, 4.9, 2.39)), c=[.35, 3.0, 1.05], r=.09, k='exit'))
# stage and screen surround
box(part, (-HW, STAGE_Y, 0), (HW, YF, STAGE_H), R['wood'])
box(part, (-HW, STAGE_Y - .015, STAGE_H - .03), (HW, STAGE_Y, STAGE_H + .008), R['metal'])
for bz0, bz1, bx0, bx1 in ((SCR['z0'] - .14, SCR['z0'], SCR['x0'] - .14, SCR['x1'] + .14), (SCR['z1'], SCR['z1'] + .14, SCR['x0'] - .14, SCR['x1'] + .14),
                           (SCR['z0'], SCR['z1'], SCR['x0'] - .14, SCR['x0']), (SCR['z0'], SCR['z1'], SCR['x1'], SCR['x1'] + .14)):
    box(part, (bx0, SCR['y'] - .03, bz0), (bx1, YF, bz1), R['black'])
# ceiling spots, a little uneven like the reference, and three wider ones washing the floor in front of the stage
import random
random.seed(4)
for dx in DOWN_X:
    for dy in DOWN_Y:
        x, y = dx + random.uniform(-.22, .22), dy + random.uniform(-.3, .3)
        disc(part, (x, y, H - .004), .04, (0, 0, -1), R['em_down'], 10)
        light('down', (x, y, H - .06), (1, .76, .52), 7, .03, spot=64, aim=(x, y, 0), blend=.6)
        BULBS.append(dict(p=three((x, y, H - .01)), c=[4.2, 3.1, 2.0], r=.036, k='down'))
for x in (-3.3, 0, 3.3):
    disc(part, (x, 5.0, H - .004), .05, (0, 0, -1), R['em_down'], 10)
    light('down', (x, 5.0, H - .06), (1, .78, .55), 26, .04, spot=58, aim=(x, 5.5, 0), blend=.7)
    BULBS.append(dict(p=three((x, 5.0, H - .01)), c=[5.0, 3.8, 2.5], r=.045, k='down'))
slice_bm(part, (.2, .2, .2))
pm = bpy.data.meshes.new('part'); part.to_mesh(pm); part.free(); room.from_mesh(pm); bpy.data.meshes.remove(pm)
quad(room, [(SCR['x0'], SCR['y'], SCR['z0']), (SCR['x1'], SCR['y'], SCR['z0']), (SCR['x1'], SCR['y'], SCR['z1']), (SCR['x0'], SCR['y'], SCR['z1'])], R['screen'])
room_ob = to_object('room', room, ROOMM)
log('room', len(room_ob.data.vertices), 'verts')
STATIC = [seats_ob, room_ob]

# ---------------------------------------------------------------- probes for people and props
PX = [-5.15, -3.9, -2.6, -1.3, 0, 1.3, 2.6, 3.9, 5.15]
PY = [-7.2, -6.4] + [round(r + .5, 3) for r in ROWS[::-1]] + [4.7, 5.6]
PZ = [.25, 1.1, 1.9]
DIRS = [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (0, 1, 0)]   # page order: +x -x +y -y +z -z
pb = bmesh.new()
for z in PZ:
    for y in PY:
        for x in PX:
            for d in DIRS:
                n = Vector(d); u = n.orthogonal().normalized(); w = n.cross(u); c = Vector((x, y, z)) + n * .03
                f = pb.faces.new([pb.verts.new(c + (u * a + w * b_) * .02) for a, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
                if f.normal.dot(n) < 0: f.normal_flip()
pme = bpy.data.meshes.new('probes'); pb.to_mesh(pme); pb.free(); pme.materials.append(MATS['probe'])
probes_ob = bpy.data.objects.new('probes', pme); COL.objects.link(probes_ob)

# ---------------------------------------------------------------- render settings
scene.render.engine = 'CYCLES'
cy = scene.cycles
cy.samples = SAMPLES; cy.max_bounces = 6; cy.diffuse_bounces = 4; cy.glossy_bounces = 2
cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 4.0
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'; prefs.get_devices()
    for d in prefs.devices: d.use = True
    cy.device = 'GPU'
    log('devices', [(d.name, d.type) for d in prefs.devices])
except Exception as e:
    log('GPU setup failed, using CPU', e)
world = bpy.data.worlds.new('w'); world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1); scene.world = world

def set_layer(which):
    for o in LIGHTS: o.hide_render = which != 'A'
    for n in EM_LOOK: emit(n, (0, 0, 0), 0)
    if which == 'A': emit('em_strip', *STRIP)
    emit('screen', (1, 1, 1), 1.0 if which == 'B' else 0)

if MODE == 'preview':
    probes_ob.hide_render = True
    for o in LIGHTS: o.hide_render = False
    for n, (c, s) in EM_LOOK.items(): emit(n, c, s)
    emit('screen', (.5, .85, .55), 1.3)
    scene.render.resolution_x, scene.render.resolution_y = 1100, 520
    cy.use_denoising = True
    scene.view_settings.exposure = EXPOSURE
    cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); COL.objects.link(cam); scene.camera = cam
    shots = {'a': ((-1.0, -2.0, 1.25), (0.3, 7.5, 2.6), 22), 'b': ((.2, 4.9, 1.45), (4.6, -4.5, 1.2), 24), 'c': ((0, .2, 17.5), (0, .21, 0), 30)}
    for k, (loc, tgt, lens) in shots.items():
        cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cd.lens = lens; cd.sensor_width = 36
        scene.render.filepath = os.path.join(OUT, 'preview-%s.png' % k)
        bpy.ops.render.render(write_still=True)
        log('rendered', k)
    sys.exit(0)

# ---------------------------------------------------------------- bake
scene.render.bake.target = 'VERTEX_COLORS'
def bake(objs, name):
    for o in objs:
        me = o.data
        a = me.color_attributes.get(name) or me.color_attributes.new(name=name, type='FLOAT_COLOR', domain='POINT')
        me.color_attributes.active_color = a
        try: me.color_attributes.render_color_index = list(me.color_attributes).index(a)
        except Exception: pass
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='VERTEX_COLORS', use_clear=True)

def read(o, name):
    a = o.data.color_attributes[name]; arr = np.zeros(len(o.data.vertices) * 4, np.float32); a.data.foreach_get('color', arr)
    return arr.reshape(-1, 4)[:, :3].copy()

cols = {}
for layer in ('A', 'B'):
    set_layer(layer)
    probes_ob.hide_render = True
    bake(STATIC, layer); log('baked set', layer)
    probes_ob.hide_render = False
    bake([probes_ob], layer); log('baked probes', layer)
    for o in STATIC + [probes_ob]: cols[(o.name, layer)] = read(o, layer)

def smooth(o, c, it=1, w=.5):
    n = len(o.data.vertices); e = np.zeros(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    for _ in range(it):
        acc = np.zeros_like(c); cnt = np.zeros(n, np.float32)
        np.add.at(acc, e[:, 0], c[e[:, 1]]); np.add.at(acc, e[:, 1], c[e[:, 0]]); np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
        c = np.where(cnt[:, None] > 0, c * (1 - w) + acc / np.maximum(cnt, 1)[:, None] * w, c)
    return c

# ---------------------------------------------------------------- export
chunks = {}
for o in STATIC:
    me = o.data; me.calc_loop_triangles()
    nv = len(me.vertices)
    co = np.zeros(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    no = np.zeros(nv * 3, np.float32); me.vertices.foreach_get('normal', no); no = no.reshape(-1, 3)
    tri = np.zeros(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', tri); tri = tri.reshape(-1, 3)
    tm = np.zeros(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('material_index', tm)
    ca = smooth(o, cols[(o.name, 'A')]); cb = smooth(o, cols[(o.name, 'B')])
    for mi, m in enumerate(me.materials):
        t = tri[tm == mi]
        if not len(t): continue
        used, inv = np.unique(t.ravel(), return_inverse=True)
        ch = chunks.setdefault(m.name, dict(p=[], n=[], a=[], b=[], i=[], nv=0))
        ch['p'].append(co[used]); ch['n'].append(no[used]); ch['a'].append(ca[used]); ch['b'].append(cb[used]); ch['i'].append(inv.reshape(-1, 3) + ch['nv']); ch['nv'] += len(used)

allp = np.concatenate([np.concatenate(c['p']) for c in chunks.values()])
alla = np.concatenate([np.concatenate(c['a']) for c in chunks.values()]); allb = np.concatenate([np.concatenate(c['b']) for c in chunks.values()])
scaleA = float(np.percentile(alla.max(axis=1), 99.8) * 1.5) or 1.0; scaleB = float(np.percentile(allb.max(axis=1), 99.8) * 1.5) or 1.0
def T3(v): return np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)
p3 = T3(allp); bmin = p3.min(axis=0) - .01; bmax = p3.max(axis=0) + .01
blob = bytearray()
def put(arr):
    while len(blob) % 4: blob.append(0)
    off = len(blob); blob.extend(arr.tobytes()); return off
def enc(c, s): return np.round(np.sqrt(np.clip(c / s, 0, 1)) * 65535).astype(np.uint16)
head = dict(v=1, bmin=bmin.tolist(), bmax=bmax.tolist(), scaleA=scaleA, scaleB=scaleB, chunks=[], bulbs=BULBS, strips=STRIPS, seats=SEAT_POS,
            room=dict(hw=HW, zBack=-YB, zFront=-YF, h=H, stageZ=-STAGE_Y, stageH=STAGE_H, rows=[-r for r in ROWS], aisle=AISLE, blockX=BLOCK_X1, pitch=PITCH,
                      screen=dict(x0=SCR['x0'], x1=SCR['x1'], y0=SCR['z0'], y1=SCR['z1'], z=-SCR['y']), booth=three(BOOTH)))
tot_v = tot_t = 0
for name, c in chunks.items():
    p = T3(np.concatenate(c['p'])); n = T3(np.concatenate(c['n'])); a = np.concatenate(c['a']); b = np.concatenate(c['b']); i = np.concatenate(c['i'])
    q = np.round((p - bmin) / (bmax - bmin) * 65535).astype(np.uint16)
    nn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    big = len(p) > 65535
    head['chunks'].append(dict(mat=name, nv=int(len(p)), ni=int(i.size), pos=put(q), nrm=put(np.round(nn * 127).astype(np.int8)), ca=put(enc(a, scaleA)), cb=put(enc(b, scaleB)),
                               idx=put(i.astype(np.uint32 if big else np.uint16)), idx32=bool(big)))
    tot_v += len(p); tot_t += len(i)
# probes: average each little quad
def probe_arr(layer):
    c = cols[('probes', layer)].reshape(len(PZ), len(PY), len(PX), 6, 4, 3).mean(axis=4)
    return c
pa, pbb = probe_arr('A'), probe_arr('B')
head['probes'] = dict(xs=PX, ys=PZ, zs=[-y for y in PY], order='y(height), z(row), x, face(+x -x +y -y +z -z), rgb', a=put(pa.astype(np.float32)), b=put(pbb.astype(np.float32)))
hj = json.dumps(head, separators=(',', ':')).encode()
while len(hj) % 4: hj += b' '
with open(os.path.join(OUT, 'theatre.bin'), 'wb') as f:
    f.write(np.array([0x54474F31, len(hj)], np.uint32).tobytes()); f.write(hj); f.write(blob)
with open(os.path.join(OUT, 'theatre.json'), 'w') as f:
    json.dump({k: v for k, v in head.items() if k not in ('seats', 'strips', 'bulbs')}, f, indent=1)
log('wrote theatre.bin', (8 + len(hj) + len(blob)) // 1024, 'KB;', tot_v, 'verts,', tot_t, 'triangles; scaleA %.3f scaleB %.3f' % (scaleA, scaleB))
log('layer A median %.4f p95 %.4f | layer B median %.4f p95 %.4f' % (np.median(alla), np.percentile(alla, 95), np.median(allb), np.percentile(allb, 95)))
