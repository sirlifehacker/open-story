"""Shared toolkit for Open Story location scripts (Blender 5.x). A location script builds a set from primitives, bakes
path-traced light into its vertices in two layers, and writes one binary file the page loads.

Run a location script like this (always with --factory-startup, so the user's Blender add-ons stay out of it):
  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_<id>.py -- assets/bake preview [samples] [exposure]
  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_<id>.py -- assets/bake bake [samples]

In the script:  import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from setlib import *

Axes. Blender: X across, Y forward, Z up, metres. The page uses x = X, y = Z, z = -Y. Use three(p) when handing a point to the page.

Two light layers, mixed live by the page:
  A = lamps a gaffer could switch: practicals, strips, signs, car lights.
  B = the one big source of the place: daylight through windows, sun and sky outdoors, a cinema screen.
Tag every light, emitter and bulb with its layer. See README.md beside this file for the file format and the rules.
"""
import bpy, bmesh, math, sys, json, os, time
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else '.'
MODE = argv[1] if len(argv) > 1 else 'preview'
SAMPLES = int(argv[2]) if len(argv) > 2 else (64 if MODE == 'preview' else 600)
EXPOSURE = float(argv[3]) if len(argv) > 3 else 0.0
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
def log(*a): print('[set %6.1fs]' % (time.time() - T0), *a, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection

# ---------------------------------------------------------------- materials (for the bake: plain diffuse colours)
MATS, EMITS = {}, {}
def mat(name, color, rough=0.85):
    """A surface for the bake. color = the average colour the real surface has (it tints bounced light)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(b.outputs['BSDF'], o.inputs['Surface'])
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    m['bsdf'] = b.name; MATS[name] = m
    return m
def _emit(name, color, strength):
    b = MATS[name].node_tree.nodes[MATS[name]['bsdf']]
    b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = strength
def emitter(name, color, strength, layer='A', look=None):
    """A glowing surface (a light strip, a window pane, a lamp head). It lights the bake in its layer.
    look = strength to use in preview renders if different."""
    if name not in MATS: mat(name, (.02, .02, .02))
    EMITS[name] = dict(color=color, strength=strength, layer=layer, look=look if look is not None else strength)

# ---------------------------------------------------------------- mesh helpers (all build into a bmesh)
def slice_bm(bm, step):
    """Cut the mesh on a regular lattice so no edge is longer than the step: baked light lives on vertices,
    so big flat faces need vertices where the light changes. step = (dx, dy, dz), 0 to skip an axis."""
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
    """Axis-aligned box from corner a to corner b, material slot mi. Faces point outward."""
    S = Matrix.Diagonal((b[0] - a[0], b[1] - a[1], b[2] - a[2], 1))
    M = Matrix.Translation(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)) @ S
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    faces = set()
    for v in r['verts']:
        for f in v.link_faces: faces.add(f)
    for f in faces: f.material_index = mi

def quad(bm, pts, mi):
    """One face from 3+ points, counter-clockwise seen from the side it faces. Faces are single-sided on the page."""
    f = bm.faces.new([bm.verts.new(p) for p in pts]); f.material_index = mi; return f

def disc(bm, c, r, normal, mi, seg=10):
    n = Vector(normal).normalized(); u = n.orthogonal().normalized(); w = n.cross(u)
    vs = [bm.verts.new(Vector(c) + (u * math.cos(2 * math.pi * i / seg) + w * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)]
    f = bm.faces.new(vs); f.material_index = mi
    if f.normal.dot(n) < 0: f.normal_flip()

def grid(bm, fn, nu, nv, mi, flip=False):
    """A sheet: fn(u, v) -> point for u, v in 0..1. Use for curved walls, drapes, body panels."""
    vs = [[bm.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            q = [vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]]
            f = bm.faces.new(q[::-1] if flip else q); f.material_index = mi

def cyl(bm, a, b, r, mi, seg=16, caps=True):
    """A cylinder from point a to point b."""
    a, b = Vector(a), Vector(b); ax = (b - a).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u)
    ring = lambda c: [bm.verts.new(c + (u * math.cos(2 * math.pi * i / seg) + w * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)]
    ra, rb = ring(a), ring(b)
    for i in range(seg):
        f = bm.faces.new([ra[i], ra[(i + 1) % seg], rb[(i + 1) % seg], rb[i]]); f.material_index = mi
    if caps:
        f = bm.faces.new(ra[::-1]); f.material_index = mi
        f = bm.faces.new(rb); f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index == mi and any(v in ra or v in rb for v in f.verts)])

def slab(w, h, t, r, lat, open_back=False, bulge=None, soft=0.03, both=False):
    """A rounded cushion or panel as its own bmesh: x across (centred), z up from 0 to h, y from 0 (back) to t (front).
    r rounds the four corners, soft rounds the front rim (and the back rim if both), lat is the vertex spacing,
    bulge(x, z) -> extra thickness on the front face (pillowing). Place it with append(dst, slab(...), matrix, slot)."""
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
    """Copy bmesh src into dst through matrix M; mi overrides the material slot of the copied faces."""
    me = bpy.data.meshes.new('tmp'); src.to_mesh(me)
    n0, f0 = len(dst.verts), len(dst.faces)
    dst.from_mesh(me)
    dst.verts.ensure_lookup_table(); dst.faces.ensure_lookup_table()
    for i in range(n0, len(dst.verts)): dst.verts[i].co = M @ dst.verts[i].co
    if mi is not None:
        for i in range(f0, len(dst.faces)): dst.faces[i].material_index = mi
    if M.determinant() < 0:
        for i in range(f0, len(dst.faces)): dst.faces[i].normal_flip()
    bpy.data.meshes.remove(me)

def to_mesh(bm, name='part'):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); return me
def append_mesh(dst, me, M):
    """Stamp a ready mesh (from to_mesh) into dst through M. Use for anything repeated: seats, posts, bays."""
    n0, f0 = len(dst.verts), len(dst.faces)
    dst.from_mesh(me); dst.verts.ensure_lookup_table(); dst.faces.ensure_lookup_table()
    for i in range(n0, len(dst.verts)): dst.verts[i].co = M @ dst.verts[i].co
    if M.determinant() < 0:
        for i in range(f0, len(dst.faces)): dst.faces[i].normal_flip()

def subdivide_smooth(bm, levels=1):
    """Catmull-Clark the whole bmesh in place (for organic shells such as a car body). Mark hard creases first with
    e[bm.edges.layers.float.new('crease_edge')] if you need them; simplest is to model with support loops."""
    me = bpy.data.meshes.new('sub'); bm.to_mesh(me)
    ob = bpy.data.objects.new('sub', me); COL.objects.link(ob)
    m = ob.modifiers.new('s', 'SUBSURF'); m.levels = levels; m.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    out = bpy.data.meshes.new_from_object(ev)
    bm.clear(); bm.from_mesh(out)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); bpy.data.meshes.remove(out)

def to_object(name, bm, mats, sharp=40):
    """Finish a bmesh into a scene object. mats = material names in slot order. Edges sharper than `sharp` degrees
    are split so light and normals do not smear across corners."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and (e.calc_face_angle(0) > math.radians(sharp) or e.link_faces[0].material_index != e.link_faces[1].material_index)]
    bmesh.ops.split_edges(bm, edges=edges)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    log(name, len(me.vertices), 'verts')
    return ob

# ---------------------------------------------------------------- lights, and what the page needs to draw them
LIGHTS, BULBS, STRIPS = [], [], []
def three(p): return [round(p[0], 4), round(p[2], 4), round(-p[1], 4)]
def light(loc, color, power, radius=.03, spot=None, aim=None, blend=.4, layer='A'):
    """A point light, or a spot when spot (cone degrees) and aim (a point) are given. power in Blender watts."""
    d = bpy.data.lights.new('l', 'SPOT' if spot else 'POINT')
    d.color = color; d.energy = power; d.shadow_soft_size = radius
    if spot: d.spot_size = math.radians(spot); d.spot_blend = blend
    o = bpy.data.objects.new('l', d); o.location = loc; COL.objects.link(o)
    if aim: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    o['layer'] = layer; LIGHTS.append(o); return o
def sun(toward, color, strength, angle=1.0, layer='B'):
    """A sun shining in the direction `toward` (a vector the light travels along). strength in W/m2, angle in degrees."""
    d = bpy.data.lights.new('sun', 'SUN'); d.color = color; d.energy = strength; d.angle = math.radians(angle)
    o = bpy.data.objects.new('sun', d); COL.objects.link(o)
    o.rotation_euler = Vector(toward).normalized().to_track_quat('-Z', 'Y').to_euler()
    o['layer'] = layer; LIGHTS.append(o); return o
WORLD = {'A': ((0, 0, 0), 0.0), 'B': ((0, 0, 0), 0.0)}
def sky(color, strength, layer='B'):
    """Even light from the whole sky in that layer (open air, or what leaks through windows)."""
    WORLD[layer] = (color, strength)
def bulb(p, c, r, k='lamp', d=None, layer='A'):
    """Tell the page where a small lamp is, so the lens can draw it as an out-of-focus disc.
    p in Blender coords, c = linear rgb radiance (2..10 for lamps), r = radius in metres, d = the way it faces (or None)."""
    b = dict(p=three(p), c=[round(float(x), 3) for x in c], r=r, k=k, layer=layer)
    if d: b['d'] = [round(d[0], 3), round(d[2], 3), round(-d[1], 3)]
    BULBS.append(b)
def strip(a, b, c, r=.011, layer='A'):
    """Tell the page where a line light is (an LED strip, a tube): a and b are its ends in Blender coords."""
    STRIPS.append(dict(a=three(a), b=three(b), c=[round(float(x), 3) for x in c], r=r, layer=layer))

# ---------------------------------------------------------------- probes: light arriving where people stand
def make_probes(xs, ys, zs):
    """A grid of tiny six-sided probes. xs, ys = Blender X and Y positions (each sorted, at least 2), zs = heights.
    Keep every probe in open air: not inside furniture, not under a table."""
    mat('probe', (.5, .5, .5))
    DIRS = [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (0, 1, 0)]      # page order: +x -x +y -y +z -z
    pb = bmesh.new()
    for z in zs:
        for y in ys:
            for x in xs:
                for d in DIRS:
                    n = Vector(d); u = n.orthogonal().normalized(); w = n.cross(u); c = Vector((x, y, z)) + n * .03
                    f = pb.faces.new([pb.verts.new(c + (u * a + w * b_) * .02) for a, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
                    if f.normal.dot(n) < 0: f.normal_flip()
    me = bpy.data.meshes.new('probes'); pb.to_mesh(me); pb.free(); me.materials.append(MATS['probe'])
    ob = bpy.data.objects.new('probes', me); COL.objects.link(ob)
    ob['grid'] = json.dumps(dict(xs=list(xs), ys=list(ys), zs=list(zs)))
    return ob

# ---------------------------------------------------------------- render setup
def setup_cycles():
    scene.render.engine = 'CYCLES'
    cy = scene.cycles
    cy.samples = SAMPLES; cy.max_bounces = 6; cy.diffuse_bounces = 4; cy.glossy_bounces = 2
    cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 4.0
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'; prefs.get_devices()
        for d in prefs.devices: d.use = True
        cy.device = 'GPU'
    except Exception as e:
        log('GPU setup failed, using CPU', e)
    w = bpy.data.worlds.new('w'); w.use_nodes = True; scene.world = w

def set_layer(which, look=False):
    """Switch the scene to one light layer ('A', 'B') or to both ('AB', for previews)."""
    for o in LIGHTS: o.hide_render = o['layer'] not in which
    for n, e in EMITS.items(): _emit(n, e['color'], (e['look'] if look else e['strength']) if e['layer'] in which else 0)
    col = np.zeros(3); st = 0.0
    for l in which:
        c, s = WORLD[l]; col += np.array(c) * s; st += s
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (*(col / st if st else col), 1); bg.inputs['Strength'].default_value = st

def preview(shots, name, probes_ob=None, size=(1100, 520)):
    """Render check frames with both layers on: shots = {'a': (camera position, look-at point, lens mm), ...}.
    Writes <OUT>/preview-<name>-<key>.png. Look at them: they are the only way to judge the model."""
    setup_cycles(); set_layer('AB', look=True)
    if probes_ob: probes_ob.hide_render = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.cycles.use_denoising = True; scene.view_settings.exposure = EXPOSURE
    cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); COL.objects.link(cam); scene.camera = cam
    for k, (loc, tgt, lens) in shots.items():
        cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cd.lens = lens; cd.sensor_width = 36
        scene.render.filepath = os.path.join(OUT, 'preview-%s-%s.png' % (name, k))
        bpy.ops.render.render(write_still=True); log('rendered', k)

# ---------------------------------------------------------------- bake and export
def _bake(objs, name):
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
def _read(o, name):
    a = o.data.color_attributes[name]; arr = np.zeros(len(o.data.vertices) * 4, np.float32); a.data.foreach_get('color', arr)
    return arr.reshape(-1, 4)[:, :3].copy()
def _smooth(o, c, w=.5):
    n = len(o.data.vertices); e = np.zeros(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    acc = np.zeros_like(c); cnt = np.zeros(n, np.float32)
    np.add.at(acc, e[:, 0], c[e[:, 1]]); np.add.at(acc, e[:, 1], c[e[:, 0]]); np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
    return np.where(cnt[:, None] > 0, c * (1 - w) + acc / np.maximum(cnt, 1)[:, None] * w, c)

def bake_export(name, static, probes_ob, mats, meta, fine=()):
    """Bake both layers into every object in `static` and into the probes, then write <OUT>/<name>.bin and <name>.json.
    mats = how the page draws each material name (see README.md). meta = what the page needs to know about the place.
    Optional, for mirror-like surfaces: a mesh may carry a per-vertex vector attribute 'export_normal', written in place of its
    own vertex normals; and the chunks of the materials named in `fine` also get 16-bit normals and positions quantised over
    the chunk's own box: extra chunk keys nrm16 (offset; nv x 3 int16, value / 32767), posl (offset; nv x 3 uint16), lmin and lmax
    (page axes, metres; position = lmin + posl / 65535 * (lmax - lmin)). Readers that do not know the keys are unaffected."""
    setup_cycles(); scene.render.bake.target = 'VERTEX_COLORS'
    grid_ = json.loads(probes_ob['grid']); cols = {}
    for layer in ('A', 'B'):
        set_layer(layer)
        probes_ob.hide_render = True; _bake(static, layer); log('baked set', layer)
        probes_ob.hide_render = False; _bake([probes_ob], layer); log('baked probes', layer)
        for o in static + [probes_ob]: cols[(o.name, layer)] = _read(o, layer)
    chunks = {}
    for o in static:
        me = o.data; me.calc_loop_triangles(); nv = len(me.vertices)
        co = np.zeros(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        no = np.zeros(nv * 3, np.float32)
        if 'export_normal' in me.attributes: me.attributes['export_normal'].data.foreach_get('vector', no)
        else: me.vertices.foreach_get('normal', no)
        no = no.reshape(-1, 3)
        tri = np.zeros(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', tri); tri = tri.reshape(-1, 3)
        tm = np.zeros(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('material_index', tm)
        ca = _smooth(o, cols[(o.name, 'A')]); cb = _smooth(o, cols[(o.name, 'B')])
        for mi, m in enumerate(me.materials):
            t = tri[tm == mi]
            if not len(t): continue
            used, inv = np.unique(t.ravel(), return_inverse=True)
            ch = chunks.setdefault(m.name, dict(p=[], n=[], a=[], b=[], i=[], nv=0))
            ch['p'].append(co[used]); ch['n'].append(no[used]); ch['a'].append(ca[used]); ch['b'].append(cb[used]); ch['i'].append(inv.reshape(-1, 3) + ch['nv']); ch['nv'] += len(used)
    missing = [m for m in chunks if m not in mats]
    if missing: raise SystemExit('materials used in the model but missing from mats: %s' % missing)
    lit = [n for n in chunks if 'emit' not in mats[n]]
    alla = np.concatenate([np.concatenate(chunks[n]['a']) for n in lit]); allb = np.concatenate([np.concatenate(chunks[n]['b']) for n in lit])
    scaleA = float(np.percentile(alla.max(axis=1), 99.8) * 1.5) or 1.0; scaleB = float(np.percentile(allb.max(axis=1), 99.8) * 1.5) or 1.0
    T3 = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)
    allp = T3(np.concatenate([np.concatenate(c['p']) for c in chunks.values()])); bmin = allp.min(axis=0) - .01; bmax = allp.max(axis=0) + .01
    blob = bytearray()
    def put(arr):
        while len(blob) % 4: blob.append(0)
        off = len(blob); blob.extend(arr.tobytes()); return off
    enc = lambda c, s: np.round(np.sqrt(np.clip(c / s, 0, 1)) * 65535).astype(np.uint16)
    head = dict(v=2, id=name, bmin=bmin.tolist(), bmax=bmax.tolist(), scaleA=scaleA, scaleB=scaleB, chunks=[], bulbs=BULBS, strips=STRIPS, mats=mats, meta=meta)
    tv = tt = 0
    for cname, c in chunks.items():
        p = T3(np.concatenate(c['p'])); n = T3(np.concatenate(c['n'])); a = np.concatenate(c['a']); b = np.concatenate(c['b']); i = np.concatenate(c['i'])
        q = np.round((p - bmin) / (bmax - bmin) * 65535).astype(np.uint16)
        nn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6); big = len(p) > 65535
        ch = dict(mat=cname, nv=int(len(p)), ni=int(i.size), pos=put(q), nrm=put(np.round(nn * 127).astype(np.int8)), ca=put(enc(a, scaleA)), cb=put(enc(b, scaleB)),
                  idx=put(i.astype(np.uint32 if big else np.uint16)), idx32=bool(big))
        if cname in fine:
            lmin = p.min(axis=0) - .001; lmax = p.max(axis=0) + .001
            ch.update(nrm16=put(np.round(nn * 32767).astype(np.int16)), posl=put(np.round((p - lmin) / (lmax - lmin) * 65535).astype(np.uint16)), lmin=lmin.tolist(), lmax=lmax.tolist())
        head['chunks'].append(ch)
        tv += len(p); tt += len(i)
    nx, ny, nz = len(grid_['xs']), len(grid_['ys']), len(grid_['zs'])
    pr = lambda layer: cols[('probes', layer)].reshape(nz, ny, nx, 6, 4, 3).mean(axis=4)
    # the page wants its z axis (= -Y) in file order, so the row order is kept and the coordinates negated
    head['probes'] = dict(xs=grid_['xs'], ys=grid_['zs'], zs=[-y for y in grid_['ys']], a=put(pr('A').astype(np.float32)), b=put(pr('B').astype(np.float32)))
    hj = json.dumps(head, separators=(',', ':')).encode()
    while len(hj) % 4: hj += b' '
    with open(os.path.join(OUT, name + '.bin'), 'wb') as f:
        f.write(np.array([0x54474F31, len(hj)], np.uint32).tobytes()); f.write(hj); f.write(blob)
    with open(os.path.join(OUT, name + '.json'), 'w') as f:
        json.dump({k: v for k, v in head.items() if k not in ('bulbs', 'strips')} | dict(nbulbs=len(BULBS), nstrips=len(STRIPS)), f, indent=1)
    kb = (8 + len(hj) + len(blob)) // 1024
    log('wrote %s.bin %d KB; %d verts, %d triangles; scaleA %.3f scaleB %.3f' % (name, kb, tv, tt, scaleA, scaleB))
    log('layer A median %.4f p95 %.4f | layer B median %.4f p95 %.4f' % (np.median(alla), np.percentile(alla, 95), np.median(allb), np.percentile(allb, 95)))
    return head
