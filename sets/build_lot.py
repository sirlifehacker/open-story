"""Open Story location 'lot': an open-air car park at golden hour with one black 1960s grand touring coupe parked in it.

  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_lot.py -- assets/bake preview 48 2.4 [flags]
  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_lot.py -- assets/bake bake 600 [car=box]

Blender axes: X across, Y forward, Z up, metres. The car sits at the origin with its nose toward +Y; its left (driver's) side is X < 0.

The car. CAR = 'glb' (default) uses the generated model assets/models/car-ref.glb: its hidden inner faces are removed, the body is
smoothed for a mirror finish, and its one texture is read to sort faces into paint, glass, chrome and lamps, with the borders cut
clean (see car_body()). The wheels are rebuilt as clean wire wheels in the model's wheel positions (flag wheels=glb keeps the
model's own). CAR = 'box' (flag car=box) is the earlier hand-built 1980s coupe, kept as it was.

Preview flags: 'clay' renders the car in light grey so its shape can be judged; 'night' switches the sun and sky off;
'backface' paints faces seen from behind magenta; 'shots=a,b' renders only those cameras; 'cam=name:x,y,z,tx,ty,tz,lens' adds one.
"""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setlib import *

FLAGS = argv[4:]
CLAY = 'clay' in FLAGS
PV = MODE == 'preview'
ONLY = next((f[6:].split(',') for f in FLAGS if f.startswith('shots=')), None)

# ---------------------------------------------------------------- materials (bake colours = the page's targets)
mat('asphalt', (.045, .045, .05)); mat('paint_white', (.5, .5, .47)); mat('concrete', (.15, .145, .135)); mat('building', (.035, .036, .04))
mat('metal', (.06, .06, .065), .5); mat('car_paint', (.006, .006, .008)); mat('car_glass', (.004, .005, .006)); mat('chrome', (.55, .55, .55))
mat('rubber', (.012, .012, .012)); mat('rim', (.35, .35, .36)); mat('plate', (.62, .6, .5))
emitter('em_head', (1, .9, .72), 9, layer='A'); emitter('em_tail', (1, .05, .03), 3, layer='A')
emitter('em_lamp', (1, .76, .46), 12, layer='A'); emitter('em_win', (1, .72, .42), 1.4, layer='A')
def _pv(name, **kw):
    b = MATS[name].node_tree.nodes[MATS[name]['bsdf']]
    for k, v in kw.items(): b.inputs[k.replace('_', ' ')].default_value = v
if PV and CLAY:
    _pv('car_paint', Base_Color=(.3, .3, .32, 1), Roughness=.45); _pv('car_glass', Base_Color=(.03, .04, .05, 1), Roughness=.15)
    _pv('rubber', Base_Color=(.035, .035, .035, 1))
elif PV:      # a rough idea of the page's look: glossy black paint, mirror glass, chrome
    _pv('car_paint', Roughness=.07); _pv('car_glass', Roughness=.03)
    _pv('chrome', Base_Color=(.8, .8, .8, 1), Metallic=1.0, Roughness=.1); _pv('rim', Metallic=1.0, Roughness=.3)

# ---------------------------------------------------------------- small maths
def lerp(a, b, t): return a + (b - a) * t
def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)
def spline(pts):
    """Natural cubic spline through (x, y) points: a smooth curve for body lines."""
    xs = np.array([p[0] for p in pts], float); ys = np.array([p[1] for p in pts], float); n = len(xs); h = np.diff(xs)
    A = np.zeros((n, n)); r = np.zeros(n); A[0, 0] = A[-1, -1] = 1
    for i in range(1, n - 1):
        A[i, i - 1] = h[i - 1]; A[i, i] = 2 * (h[i - 1] + h[i]); A[i, i + 1] = h[i]
        r[i] = 3 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])
    c = np.linalg.solve(A, r); b = (ys[1:] - ys[:-1]) / h - h * (2 * c[:-1] + c[1:]) / 3; d = (c[1:] - c[:-1]) / (3 * h)
    def f(x):
        i = min(max(int(np.searchsorted(xs, x, side='right')) - 1, 0), n - 2); t = x - xs[i]
        return float(ys[i] + b[i] * t + c[i] * t * t + d[i] * t ** 3)
    return f
def lin(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return lambda x: float(np.interp(x, xs, ys))

def sheet(bm, P, mi, hint):
    """A quad sheet from a 2D array of points. mi = slot, or mi(j, i) -> slot or None to leave a hole.
    hint = a vector (or hint(centre, j, i)) the faces should look along; each face is turned to agree."""
    V = [[bm.verts.new(p) for p in row] for row in P]
    for j in range(len(P) - 1):
        for i in range(len(P[0]) - 1):
            m = mi(j, i) if callable(mi) else mi
            if m is None: continue
            f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])); f.material_index = m; f.normal_update()
            h = hint(f.calc_center_median(), j, i) if callable(hint) else hint
            if f.normal.dot(Vector(h)) < 0: f.normal_flip()
def poly(bm, pts, mi, hint):
    f = bm.faces.new([bm.verts.new(p) for p in pts]); f.material_index = mi; f.normal_update()
    if f.normal.dot(Vector(hint)) < 0: f.normal_flip()
def prune(bm): bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
I4 = Matrix.Identity(4); MIRX = Matrix.Scale(-1, 4, (1, 0, 0))

# ================================================================ THE CAR
CAR = next((f[4:] for f in FLAGS if f.startswith('car=')), 'glb')            # 'glb' = the generated model, 'box' = the earlier hand-built coupe
WHEELS = next((f[7:] for f in FLAGS if f.startswith('wheels=')), 'wire')      # 'wire' = rebuilt wire wheels, 'glb' = the model's own, thinned
CM = ['car_paint', 'car_glass', 'chrome', 'rubber', 'rim', 'plate', 'em_head', 'em_tail']
PAINT, GLASS, CHROME, RUBBER, RIM, PLATE, EHEAD, ETAIL = range(8)
LAMP_R = .085                                                                    # headlamp radius on the generated car

# ---- the generated model (CAR = glb): load, clean, sort into materials
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

def glb_load(path, length):
    """The generated model as a welded bmesh in set coordinates (nose toward +Y, ground at z = 0), and its textures."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    ob = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH'); tex = {}
    for im in bpy.data.images:
        if im.size[0]: a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); tex[im.name] = a.reshape(im.size[1], im.size[0], 4)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    co = np.array([v.co[:] for v in bm.verts]); lo, hi = co.min(0), co.max(0); s = length / (hi[0] - lo[0])      # the model's nose points along -X
    bm.transform(Matrix(((0, s, 0, 0), (-s, 0, 0, s * (lo[0] + hi[0]) / 2), (0, 0, s, -s * lo[2]), (0, 0, 0, 1))))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
    for o in [o for o in bpy.data.objects if o not in before]: bpy.data.objects.remove(o)
    for m in [m for m in bpy.data.materials if m.name not in MATS]: bpy.data.materials.remove(m)
    return bm, tex

def mesh_arrays(bm):
    bm.verts.index_update(); bm.faces.index_update(); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    return np.array([v.co[:] for v in bm.verts]), np.array([[v.index for v in f.verts] for f in bm.faces])
def face_geo(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; n = np.cross(b - a, c - a); A = np.linalg.norm(n, axis=1) / 2
    return n / np.maximum(2 * A, 1e-12)[:, None], A, (a + b + c) / 3
def face_pairs(bm): return np.array([[e.link_faces[0].index, e.link_faces[1].index] for e in bm.edges if len(e.link_faces) == 2])
def islands(n, P):
    """Connected groups among n faces joined by the pairs P: a group number per face."""
    comp = np.arange(n)
    while len(P):
        m = np.minimum(comp[P[:, 0]], comp[P[:, 1]]); new = comp.copy(); np.minimum.at(new, P[:, 0], m); np.minimum.at(new, P[:, 1], m); new = new[new]
        if (new == comp).all(): break
        comp = new
    return comp
def drop(bm, faces):
    bmesh.ops.delete(bm, geom=faces, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')

def cull_hidden(bm, back=None, ndir=200, dense=800):
    """Delete faces no camera above the ground can see; turn round faces that can only be seen from behind.
    Faces left whose back can be seen as well (arch lips, the grille mouth, groove walls) are marked in the face layer back."""
    bm.normal_update(); bvh = BVHTree.FromBMesh(bm)
    def dirs(k):
        i = np.arange(k) + .5; ph = np.arccos(1 - 2 * i / k); th = math.pi * (1 + 5 ** .5) * i
        return [Vector(d) for d in np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1) if d[2] >= -.05]
    def look(f, D):                                        # 1 = seen from the front, -1 = only from behind, 0 = not at all
        c = f.calc_center_median(); n = f.normal
        for d in D:
            if d.dot(n) > .05 and bvh.ray_cast(c + n * 1e-3, d, 30.0)[0] is None: return 1
        for d in D:
            if d.dot(n) < -.05 and bvh.ray_cast(c - n * 1e-3, d, 30.0)[0] is None: return -1
        return 0
    D = dirs(ndir); state = {f: look(f, D) for f in bm.faces}
    # hidden faces next to seen ones get a closer look: the bottoms of grooves and the edges of openings are seen from few angles
    ring = set(); front = [f for f, s in state.items() if s]
    for _ in range(2):
        front = {g for f in front for v in f.verts for g in v.link_faces if not state[g] and g not in ring}; ring |= front
    D = dirs(dense)
    for f in ring: state[f] = look(f, D)
    turn = [f for f, s in state.items() if s < 0]; dead = [f for f, s in state.items() if not s]
    for f in turn: f.normal_flip()
    log('car: culled %d hidden faces, turned %d, kept %d' % (len(dead), len(turn), len(bm.faces) - len(dead))); drop(bm, dead)
    if back is None: return
    bm.normal_update(); bvh2 = BVHTree.FromBMesh(bm)
    def behind(f, D):
        c = f.calc_center_median(); n = f.normal
        return any(d.dot(n) < -.05 and bvh2.ray_cast(c - n * 1e-3, d, 30.0)[0] is None for d in D)
    D2 = dirs(ndir); seen = {f for f in bm.faces if behind(f, D2)}; ring = set(); front = seen
    for _ in range(2):
        front = {g for f in front for v in f.verts for g in v.link_faces if g not in seen and g not in ring}; ring |= front
    seen |= {f for f in ring if behind(f, D)}
    # and the other way round: many sight lines from outside, above the ground, into the car; whatever they meet from behind
    bm.faces.ensure_lookup_table(); bm.faces.index_update(); rng = np.random.default_rng(3); k = 700000
    co = np.array([v.co[:] for v in bm.verts]); lo, hi = co.min(0), co.max(0); z = .01 + .99 * rng.random(k); th = rng.random(k) * 2 * math.pi; r = np.sqrt(1 - z * z)
    O = (lo + hi) / 2 * (1, 1, 0) + 9 * np.stack([r * np.cos(th), r * np.sin(th), z], 1); Dv = lo + rng.random((k, 3)) * (hi - lo) - O; Dv /= np.linalg.norm(Dv, axis=1)[:, None]
    met = set()
    for o, d in zip(O.tolist(), Dv.tolist()):
        h = bvh2.ray_cast(o, d, 40.0)
        if h[0] is not None and h[1][0] * d[0] + h[1][1] * d[1] + h[1][2] * d[2] > 0: met.add(h[2])
    met = {bm.faces[i] for i in met}; seen |= met | {g for f in met for v in f.verts for g in v.link_faces}
    for f in seen: f[back] = 1
    log('car: %d faces are seen from both sides' % len(seen))

def split_long(bm, faces, lmax, passes=5):
    """Halve every edge longer than lmax among the given faces (their neighbours are re-triangulated)."""
    fs = set(faces)
    for _ in range(passes):
        es = {e for f in fs if f.is_valid for e in f.edges if e.calc_length() > lmax}
        if not es: break
        touched = {f for e in es for f in e.link_faces}
        bmesh.ops.bisect_edges(bm, edges=list(es), cuts=1)
        r = bmesh.ops.triangulate(bm, faces=[f for f in touched if f.is_valid and len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
        fs = {f for f in fs if f.is_valid} | set(r['faces'])

def fair(bm, sel, radius, it_v, stop=55.0, pin=None, gap=0.0):
    """Feature-keeping smoothing of the faces in sel (a yes/no per face): face normals are diffused over about `radius` metres
    (the same distance on fine and coarse parts of the mesh), though not across corners sharper than `stop` degrees, then the
    vertices are moved to agree with them. Returns the smoothed normal of every face (the plain normal outside sel)."""
    V, F = mesh_arrays(bm); n, A, C = face_geo(V, F)
    E = [(e.link_faces[0].index, e.link_faces[1].index, e.calc_length()) for e in bm.edges if len(e.link_faces) == 2]
    P = np.array([e[:2] for e in E]); EL = np.array([e[2] for e in E]); k = sel[P[:, 0]] & sel[P[:, 1]]; P = P[k]; EL = EL[k]; p0, p1 = P[:, 0], P[:, 1]
    def step(n, ref, cs):                                            # plain averaging with the neighbours
        ok = (np.einsum('ij,ij->i', ref[p0], ref[p1]) > cs).astype(float); acc = n * A[:, None]
        np.add.at(acc, p0, n[p1] * (A[p1] * ok)[:, None]); np.add.at(acc, p1, n[p0] * (A[p0] * ok)[:, None])
        return acc / np.maximum(np.linalg.norm(acc, axis=1), 1e-12)[:, None]
    for _ in range(2): n = step(n, n, math.cos(math.radians(80)))    # a first pass that only respects real corners
    ref = n.copy(); ok = (np.einsum('ij,ij->i', ref[p0], ref[p1]) > math.cos(math.radians(stop))).astype(float)
    dt = 8e-6
    def diffuse(n, ok, r):
        w = EL / np.maximum(np.linalg.norm(C[p0] - C[p1], axis=1), 1e-4) * ok                           # flux across each shared edge
        a0 = np.minimum(dt * w / np.maximum(A[p0], 1e-9), .3); a1 = np.minimum(dt * w / np.maximum(A[p1], 1e-9), .3)
        tot = np.zeros(len(F)); np.add.at(tot, p0, a0); np.add.at(tot, p1, a1); sc = np.minimum(1.0, .9 / np.maximum(tot, 1e-9)); a0 = a0 * sc[p0]; a1 = a1 * sc[p1]
        for _ in range(int(r * r / (2 * dt))):
            d = np.zeros_like(n); np.add.at(d, p0, (n[p1] - n[p0]) * a0[:, None]); np.add.at(d, p1, (n[p0] - n[p1]) * a1[:, None])
            n = n + d; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        return n
    n = diffuse(n, ok, radius)
    if gap:
        # islands cut off by the corner test that are too small to be panels (panel gaps, wiper lumps, dents) take on the normals round them...
        comp = islands(len(F), P[ok > 0]); small = sel & (np.bincount(comp, weights=A, minlength=len(F))[comp] < gap)
        for _ in range(60):
            acc = np.zeros_like(n); np.add.at(acc, p0, n[p1] * A[p1][:, None]); np.add.at(acc, p1, n[p0] * A[p0][:, None])
            m = .3 * n + .7 * acc / np.maximum(np.linalg.norm(acc, axis=1), 1e-12)[:, None]; n[small] = (m / np.maximum(np.linalg.norm(m, axis=1), 1e-12)[:, None])[small]
        # ...and then the panels on both sides of each closed gap are evened out across it; corners that are still sharp stay
        n = diffuse(n, (np.einsum('ij,ij->i', n[p0], n[p1]) > math.cos(math.radians(stop))).astype(float), radius * .7)
    if it_v:
        move = np.zeros(len(V), bool); move[np.unique(F[sel])] = True
        if pin is not None: move &= ~pin
        Fs = F[sel]; ns = n[sel]; cnt = np.zeros(len(V)); np.add.at(cnt, Fs.ravel(), 1); cnt = np.maximum(cnt, 1)
        for _ in range(it_v):
            Cs = (V[Fs[:, 0]] + V[Fs[:, 1]] + V[Fs[:, 2]]) / 3; d = np.zeros_like(V)
            for k in range(3): np.add.at(d, Fs[:, k], ns * np.einsum('ij,ij->i', ns, Cs - V[Fs[:, k]])[:, None])
            V[move] += (d / cnt[:, None])[move]
        for v, p in zip(bm.verts, V): v.co = p
    return n

# ---- what each face is, read from the model's texture: green = paint, dark, or bright
RAW_PAINT, RAW_DARK, RAW_BRIGHT = 0, 1, 2
L_PAINT, L_OPEN, L_TRIM, L_COVER, L_DARK = 0, 1, 2, 3, 4            # body paint, window opening, chrome, headlamp cover, matt dark
def raw_class(bm, tex):
    uvl = bm.loops.layers.uv.active; im = tex['Image_0']; h, w = im.shape[:2]
    UV = np.array([[l[uvl].uv[:] for l in f.loops] for f in bm.faces]); c = UV.mean(1); votes = np.zeros((len(UV), 3), int); first = None
    for p in [c] + [(UV[:, k] + c) / 2 for k in range(3)]:
        b = im[np.clip((p[:, 1] % 1.0) * h, 0, h - 1).astype(int), np.clip((p[:, 0] % 1.0) * w, 0, w - 1).astype(int), :3]
        mx = b.max(1); mn = b.min(1); d = np.maximum(mx - mn, 1e-6)
        H = np.where(mx == b[:, 0], ((b[:, 1] - b[:, 2]) / d) % 6, np.where(mx == b[:, 1], (b[:, 2] - b[:, 0]) / d + 2, (b[:, 0] - b[:, 1]) / d + 4)) * 60
        k = np.where((H > 120) & (H < 195) & ((mx - mn) / np.maximum(mx, 1e-6) > .3), RAW_PAINT, np.where(mx < .3, RAW_DARK, RAW_BRIGHT))
        if first is None: first = k
        votes[np.arange(len(k)), k] += 1
    return np.where((votes == votes.max(1)[:, None]).sum(1) > 1, first, votes.argmax(1))
def despeckle(bm, lab, amin):
    """Give small islands of one kind the kind of what surrounds them. amin = smallest area kept, per kind."""
    V, F = mesh_arrays(bm); _, A, _ = face_geo(V, F); P = face_pairs(bm); lab = lab.copy(); amin = np.array(amin)
    for _ in range(3):
        comp = islands(len(F), P[lab[P[:, 0]] == lab[P[:, 1]]]); small = np.bincount(comp, weights=A, minlength=len(F))[comp] < amin[lab]
        if not small.any(): break
        for _ in range(12):
            x = P[small[P[:, 0]] & ~small[P[:, 1]]]; lab[x[:, 0]] = lab[x[:, 1]]; small[x[:, 0]] = False
            x = P[small[P[:, 1]] & ~small[P[:, 0]]]; lab[x[:, 1]] = lab[x[:, 0]]; small[x[:, 1]] = False
    return lab
def body_zones(bm, wheels):
    V, F = mesh_arrays(bm); n, A, C = face_geo(V, F); ax = np.abs(C[:, 0])
    liner = np.zeros(len(F), bool)                                    # faces of the wheel arches that look at the wheel
    for w in wheels.values():
        d = np.array([w['x'], w['y'], w['z']]) - C; d /= np.linalg.norm(d, axis=1)[:, None]
        liner |= (np.abs(C[:, 1] - w['y']) < .42) & (C[:, 2] < .70) & (C[:, 0] * w['x'] > 0) & (np.einsum('ij,ij->i', n, d) > .35)
    grille = (C[:, 1] > 1.95) & (C[:, 2] < .56) & (ax < .37)
    return n, C, ax, liner, grille
def body_labels(bm, tex, wheels):
    raw = raw_class(bm, tex); n, C, ax, liner, grille = body_zones(bm, wheels); lab = np.full(len(raw), L_PAINT)
    glasshouse = (C[:, 2] > .735) & (C[:, 1] > -2.1) & (C[:, 1] < .6)
    cover = (raw == RAW_BRIGHT) & (C[:, 1] > 1.3) & (C[:, 1] < 2.1) & (C[:, 2] > .43) & (C[:, 2] < .70) & (ax > .3) & (ax < .72) & (n[:, 2] > .3)
    lab[(raw != RAW_PAINT) & glasshouse] = L_OPEN; lab[(raw == RAW_BRIGHT) & ~glasshouse & ~grille] = L_TRIM; lab[cover] = L_COVER
    lab[(raw == RAW_DARK) & ~glasshouse & ((n[:, 2] < -.3) | (C[:, 2] < .2) | grille)] = L_DARK; lab[liner] = L_DARK
    return despeckle(bm, lab, (6e-3, 6e-3, 5e-4, 2e-3, 3e-3)), raw

def vert_field(bm, mask, it):
    """A soft 0..1 value per vertex from a yes/no per face, blurred a little along the surface."""
    V, F = mesh_arrays(bm); _, A, _ = face_geo(V, F); num = np.zeros(len(V)); den = np.zeros(len(V))
    for k in range(3): np.add.at(num, F[:, k], A * mask); np.add.at(den, F[:, k], A)
    val = num / np.maximum(den, 1e-12); E = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    for _ in range(it):
        acc = np.zeros(len(V)); cnt = np.zeros(len(V)); np.add.at(acc, E[:, 0], val[E[:, 1]]); np.add.at(acc, E[:, 1], val[E[:, 0]]); np.add.at(cnt, E[:, 0], 1); np.add.at(cnt, E[:, 1], 1)
        val = .5 * val + .5 * acc / np.maximum(cnt, 1)
    return val
def cut_iso(bm, lay, iso, kind=None, only=None):
    """Split faces along the line where the vertex value `lay` equals iso (only next to faces of the kinds in `only`)."""
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    fl = bm.verts.layers.float.values(); new = set()
    for e in list(bm.edges):
        a, b = e.verts; fa = a[lay] - iso; fb = b[lay] - iso
        if fa * fb >= 0 or min(abs(fa), abs(fb)) < 1e-5: continue
        if only is not None and not any(f[kind] in only for f in e.link_faces): continue
        t = min(max(fa / (fa - fb), .06), .94); vals = [a[l] * (1 - t) + b[l] * t for l in fl]; p = a.co.lerp(b.co, t)
        nv = bmesh.utils.edge_split(e, a, t)[1]; nv.co = p
        for l, x in zip(fl, vals): nv[l] = x
        nv[lay] = iso; new.add(nv)
    for f in list(bm.faces):
        vs = [v for v in f.verts if v in new]
        if len(vs) == 2 and (only is None or f[kind] in only):
            try: bmesh.utils.face_split(f, vs[0], vs[1])
            except ValueError: pass
def fmean(f, lay): return sum(v[lay] for v in f.verts) / len(f.verts)
def outline(faces):
    """The vertices on the edge of a set of faces."""
    fs = set(faces); return {v for f in fs for v in f.verts if any(g not in fs for g in v.link_faces)}
def line_distance(bm, lay, line, verts, reach=.06):
    """Vertex value lay = distance from the polyline through the `line` vertices, for `verts`; 0 on the line, 1 everywhere else."""
    bl = list(line); bs = set(bl); kd = KDTree(len(bl))
    for i, v in enumerate(bl): kd.insert(v.co, i)
    kd.balance(); segs = [[e for e in v.link_edges if e.other_vert(v) in bs] for v in bl]
    for v in bm.verts: v[lay] = 1.0
    for v in bl: v[lay] = 0.0
    for v in verts:
        if v in bs: continue
        best = 1.0
        for co, i, dist in kd.find_n(v.co, 3):
            if dist > reach: break
            best = min(best, dist)
            for e in segs[i]:
                a = e.verts[0].co; ab = e.verts[1].co - a; t = max(0.0, min(1.0, (v.co - a).dot(ab) / max(ab.length_squared, 1e-12))); best = min(best, (v.co - a - ab * t).length)
        v[lay] = best

K_PAINT, K_GLASS, K_CHROME, K_DARK, K_LAMP, K_COVER = range(6)
def car_body(bm, tex, wheels, smooth=.07):
    """Turn the culled body shell into clean panels: smooth it, find windows, chrome and lamps, and cut their borders."""
    FL = {k: bm.verts.layers.float.new(k) for k in ('fK', 'fO', 'fC', 'fD', 'fB', 'dO', 'dK', 'dG', 'dP', 'dB', 'rL')}
    kind = bm.faces.layers.int.new('kind'); ln = bm.loops.layers.float_vector.new('ln')
    labels_of = lambda: body_labels(bm, tex, wheels)
    # an even base density on the outside, so smooth normals have something to live on
    n, C, ax, liner, grille = body_zones(bm, wheels); bm.faces.ensure_lookup_table()
    split_long(bm, [bm.faces[i] for i in np.nonzero((n[:, 2] > -.3) & (C[:, 2] > .15) & ~liner)[0]], .09)
    # smooth the panels and the glass; leave raised chrome (bumpers, handles) as modelled
    lab, raw = labels_of(); V, F = mesh_arrays(bm); n, C, ax, liner, grille = body_zones(bm, wheels)
    hard = np.zeros(len(V), bool); hard[np.unique(F[(lab == L_TRIM) | ((lab == L_OPEN) & (raw == RAW_BRIGHT) & (ax > .66) & (C[:, 1] > .2))])] = True     # chrome parts and the door mirrors
    sel = ~hard[F].any(1); pin = np.zeros(len(V), bool); pin[np.unique(F[~sel])] = True
    psel = np.zeros(len(V), bool); psel[np.unique(F[sel])] = True
    fn = fair(bm, sel, smooth, 30, pin=pin, gap=.05); fn[~sel] = fair(bm, ~sel, .03, 20, stop=45.0, pin=psel)[~sel]
    _, A, _ = face_geo(*mesh_arrays(bm)); cs = np.where(sel, math.cos(math.radians(50)), math.cos(math.radians(40)))
    for v in bm.verts:                                    # a normal per face corner: the average of the faces round the vertex that are not across a crease
        fs = [f.index for f in v.link_faces]; N = fn[fs] * A[fs][:, None]
        for l in v.link_loops:
            fi = l.face.index; m = N[fn[fs] @ fn[fi] > cs[fi]].sum(0)
            if m @ m < 1e-20: m = N.sum(0) if (N.sum(0) @ N.sum(0)) > 1e-20 else np.array((0, 0, 1.0))
            l[ln] = m / np.linalg.norm(m)
    log('car: body smoothed', len(bm.verts), 'verts')
    # fine mesh where two kinds meet, then soft fields and clean cuts
    for lmax, kinds in ((.045, (L_OPEN, L_COVER, L_TRIM)), (.024, (L_OPEN, L_COVER))):
        lab, raw = labels_of(); bm.faces.ensure_lookup_table()
        hot = {v for e in bm.edges if len(e.link_faces) == 2 and lab[e.link_faces[0].index] != lab[e.link_faces[1].index]
               and (lab[e.link_faces[0].index] in kinds or lab[e.link_faces[1].index] in kinds) for v in e.verts}
        split_long(bm, {f for v in hot for f in v.link_faces}, lmax); log('car: refined to', lmax, len(bm.verts), 'verts')
    lab, raw = labels_of()
    n, C, ax, liner, grille = body_zones(bm, wheels); bright = (lab == L_OPEN) & (raw == RAW_BRIGHT)
    for k, m, it in (('fK', lab == L_COVER, 2), ('fO', lab == L_OPEN, 2), ('fC', lab == L_TRIM, 1), ('fD', lab == L_DARK, 2), ('fB', bright & (ax > .66) & (C[:, 1] > .2), 1)):
        for v, x in zip(bm.verts, vert_field(bm, m.astype(float), it)): v[FL[k]] = float(x)
    for v in bm.verts: v[FL['dB']] = 1.0
    for s in (-1, 1):                                      # the bar between the door glass and the quarter light: where the texture shows one, a straight line is fitted
        m = bright & (C[:, 0] * s > 0) & (np.abs(n[:, 0]) > .6) & (C[:, 1] > -.8) & (C[:, 1] < -.15) & (C[:, 2] > .85) & (C[:, 2] < .98)
        if m.sum() < 8: continue
        q = C[m][:, 1:]; c0 = q.mean(0); ev, evec = np.linalg.eigh(np.cov((q - c0).T)); u = evec[:, 1]
        log('car: window bar side %d: %d faces, at y %.3f z %.3f, direction (%.2f, %.2f), spread %.3f x %.3f' % (s, m.sum(), c0[0], c0[1], u[0], u[1], ev[1] ** .5, ev[0] ** .5))
        if ev[1] ** .5 < .02 or ev[0] ** .5 > .03: continue
        for v in bm.verts:
            if v.co.x * s > .4 and v.co.z > .76 and -1.0 < v.co.y < .1: d = np.array((v.co.y, v.co.z)) - c0; v[FL['dB']] = float(abs(d[0] * u[1] - d[1] * u[0]))
    for k in ('fK', 'fO', 'fC', 'fD'): cut_iso(bm, FL[k], .5)
    for f in bm.faces:
        f[kind] = K_COVER if fmean(f, FL['fK']) > .5 else K_GLASS if fmean(f, FL['fO']) > .5 else K_CHROME if fmean(f, FL['fC']) > .5 else K_DARK if fmean(f, FL['fD']) > .5 else K_PAINT
    log('car: borders cut', len(bm.verts), 'verts')
    # thin pillars between two windows become chrome
    bm.faces.index_update(); bm.faces.ensure_lookup_table(); gl = np.array([f[kind] == K_GLASS for f in bm.faces]); P = face_pairs(bm)
    comp = islands(len(gl), P[gl[P[:, 0]] & gl[P[:, 1]]]); trees = []
    for c in np.unique(comp[gl]):
        ol = list(outline([bm.faces[i] for i in np.nonzero(gl & (comp == c))[0]]))
        if len(ol) < 12: continue
        kd = KDTree(len(ol)); [kd.insert(v.co, i) for i, v in enumerate(ol)]; kd.balance(); trees.append(kd)
    for v in bm.verts:
        d = sorted(kd.find(v.co)[2] for kd in trees); v[FL['dP']] = d[1] if len(d) > 1 and d[0] < .05 else 1.0
    cut_iso(bm, FL['dP'], .024, kind, (K_PAINT,))
    for f in bm.faces:
        if f[kind] == K_PAINT and fmean(f, FL['dP']) < .024: f[kind] = K_CHROME
    # a chrome surround of even width inside each window opening; mirrors and other bright parts in the glass stay chrome
    reg = [f for f in bm.faces if f[kind] == K_GLASS]; line_distance(bm, FL['dO'], outline(reg), {v for f in reg for v in f.verts})
    cut_iso(bm, FL['dO'], .013, kind, (K_GLASS,)); cut_iso(bm, FL['fB'], .5, kind, (K_GLASS,)); cut_iso(bm, FL['dB'], .008, kind, (K_GLASS,))
    for f in bm.faces:
        if f[kind] == K_GLASS and (fmean(f, FL['dO']) < .013 or fmean(f, FL['fB']) > .5 or fmean(f, FL['dB']) < .008): f[kind] = K_CHROME
    # the grille opening gets a chrome lip
    reg = [f for f in bm.faces if f[kind] == K_DARK and f.calc_center_median().y > 1.95 and abs(f.calc_center_median().x) < .37 and f.calc_center_median().z > .2]
    if reg:
        ol = outline(reg); near = {w for v in ol for e in v.link_edges for w in (e.other_vert(v),)} | {w for v in ol for f in v.link_faces for w in f.verts}
        near |= {w for v in near for e in v.link_edges for w in (e.other_vert(v),)}
        line_distance(bm, FL['dG'], ol, {v for v in near if not all(f[kind] == K_DARK for f in v.link_faces)})
        for f in reg:
            for v in f.verts:
                if v not in ol: v[FL['dG']] = 1.0
        cut_iso(bm, FL['dG'], .012, kind, (K_PAINT,))
        for f in bm.faces:
            if f[kind] == K_PAINT and fmean(f, FL['dG']) < .012: f[kind] = K_CHROME
    # headlamps: a chrome rim round each cover, a round lamp near its front end, a chrome ring round the lamp, glass elsewhere
    lamps = []
    reg = [f for f in bm.faces if f[kind] == K_COVER]
    if reg:
        line_distance(bm, FL['dK'], outline(reg), {v for f in reg for v in f.verts}); cut_iso(bm, FL['dK'], .010, kind, (K_COVER,))
        for v in bm.verts: v[FL['rL']] = 1.0
        for s in (-1, 1):
            fs = [f for f in bm.faces if f[kind] == K_COVER and f.calc_center_median().x * s > 0]
            if not fs: continue
            cen = np.array([f.calc_center_median()[:] for f in fs]); y0 = cen[:, 1].max() - .40 * np.ptp(cen[:, 1]); near = np.abs(cen[:, 1] - y0) < .03
            P0 = Vector(cen[near].mean(0)); nn = sum((fs[i].normal for i in np.nonzero(near)[0]), Vector()).normalized(); axis = (nn + Vector((0, .7, 0))).normalized()
            for v in {v for f in fs for v in f.verts}: v[FL['rL']] = ((v.co - P0) - axis * (v.co - P0).dot(axis)).length
            lamps.append((P0, axis))
        for r in (LAMP_R, LAMP_R + .009): cut_iso(bm, FL['rL'], r, kind, (K_COVER,))
        for f in bm.faces:
            if f[kind] == K_COVER:
                r = fmean(f, FL['rL']); f[kind] = K_CHROME if fmean(f, FL['dK']) < .010 else K_LAMP if r < LAMP_R else K_CHROME if r < LAMP_R + .009 else K_GLASS
    log('car: trim cut', len(bm.verts), 'verts')
    # finish: triangles, materials, split at creases and where the material changes, one stored normal per vertex
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update(); lnl = bm.loops.layers.float_vector['ln']; fold = [f for f in bm.faces if f.normal.dot(sum((l[lnl] for l in f.loops), Vector())) < 0]
    for f in fold: f.normal_flip()                             # lips folded over by the smoothing: wind them the way they are shaded, or the page drops them
    log('car: turned %d folded faces' % len(fold))
    for f in bm.faces: f.material_index = (PAINT, GLASS, CHROME, RUBBER, EHEAD, GLASS)[f[kind]]; f.smooth = True
    crease = []
    for e in bm.edges:
        if len(e.link_faces) != 2: continue
        f, g = e.link_faces
        if f.material_index != g.material_index or any(next(l for l in f.loops if l.vert == v)[ln].dot(next(l for l in g.loops if l.vert == v)[ln]) < .975 for v in e.verts): crease.append(e)
    bmesh.ops.split_edges(bm, edges=crease)
    en = bm.verts.layers.float_vector.new('export_normal'); ln = bm.loops.layers.float_vector['ln']
    for v in bm.verts:
        m = sum((l[ln] for l in v.link_loops), Vector()); v[en] = m.normalized() if m.length > 1e-9 else v.normal
    return lamps

def car_wheels(bm, tex, wheels, ratio):
    """The four wire wheels: tyre, rim and spokes by radius and texture, set on the ground, thinned."""
    raw = raw_class(bm, tex); V, F = mesh_arrays(bm); _, A, C = face_geo(V, F); part = bm.faces.layers.int['part']
    pid = np.array([f[part] for f in bm.faces]); lab = np.full(len(F), RUBBER)
    for k, w in wheels.items():
        m = pid == k; r = np.hypot(C[:, 1] - w['y'], C[:, 2] - w['z'])
        lab[m & (r < .208) & (raw == RAW_BRIGHT)] = RIM; lab[m & (r < .05) & (raw == RAW_BRIGHT)] = CHROME
    amin = np.zeros(8); amin[[RUBBER, RIM, CHROME]] = 1.5e-4; lab = despeckle(bm, lab, amin)
    for f in bm.faces: f.material_index = int(lab[f.index])
    for k, w in wheels.items():                                        # each tyre presses 4 mm into the ground
        vs = {v for f in bm.faces if f[part] == k for v in f.verts}; dz = -.004 - min(v.co.z for v in vs)
        for v in vs: v.co.z += dz
    me = bpy.data.meshes.new('wheels'); bm.to_mesh(me); ob = bpy.data.objects.new('wheels', me); COL.objects.link(ob)
    md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = ratio
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bm.clear(); bm.from_mesh(out)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); bpy.data.meshes.remove(out)

def lathe(bm, P, axis, prof, mi, seg=28):
    """Turn a profile [(radius, height along the axis)] round an axis through P. Faces look outward."""
    a = Vector(axis).normalized(); u = a.orthogonal().normalized(); w = a.cross(u)
    R = [[bm.verts.new(Vector(P) + a * h + (u * math.cos(2 * math.pi * j / seg) + w * math.sin(2 * math.pi * j / seg)) * r) for r, h in prof] for j in range(seg)]
    for j in range(seg):
        for i in range(len(prof) - 1):
            q = [R[j][i], R[j][i + 1], R[(j + 1) % seg][i + 1], R[(j + 1) % seg][i]]
            f = bm.faces.new(q); f.material_index = mi[i] if isinstance(mi, (list, tuple)) else mi; f.normal_update()
            c = f.calc_center_median() - Vector(P); out = c - a * c.dot(a) + a * .02
            if f.normal.dot(out) < 0: f.normal_flip()
    if prof[0][0] > 1e-6: return
    bmesh.ops.remove_doubles(bm, verts=[R[j][0] for j in range(seg)], dist=1e-6)

def car_from_glb(path, length, smooth=.07, own_wheels=False, wheel_ratio=.5):
    """Returns the finished body bmesh (materials set, normals stored), a bmesh for the other parts (the model's own wheels
    if asked for, else empty), the headlamps [(centre, axis)] and where the wheels are {id: x side, y, z of the axle, R, xo outer face}."""
    bm, tex = glb_load(path, length); V, F = mesh_arrays(bm); _, A, C = face_geo(V, F)
    comp = islands(len(F), face_pairs(bm)); area = np.bincount(comp, weights=A, minlength=len(F)); order = np.argsort(-area)
    part = bm.faces.layers.int.new('part'); back = bm.faces.layers.int.new('back'); pid = np.zeros(len(F), int); pid[comp == order[0]] = 1; wheels = {}
    for k, c in enumerate(order[1:5]):
        m = comp == c; pid[m] = k + 2; vv = V[np.unique(F[m])]; lo, hi = vv.min(0), vv.max(0)
        wheels[k + 2] = dict(x=float(np.sign(lo[0] + hi[0]) * .68), y=float(lo[1] + hi[1]) / 2, z=float(hi[2] - lo[2]) / 2 - .004, R=float(hi[2] - lo[2]) / 2, xo=float(np.abs(vv[:, 0]).max()))
    for f in bm.faces: f[part] = int(pid[f.index])
    drop(bm, [f for f in bm.faces if f[part] != 1 and not (own_wheels and f[part] > 1)]); cull_hidden(bm, back)        # without its own wheels the arches are seen into, and kept
    wb = bm.copy(); wpart = wb.faces.layers.int['part']; drop(bm, [f for f in bm.faces if f[part] != 1]); drop(wb, [f for f in wb.faces if f[wpart] == 1])
    lamps = car_body(bm, tex, wheels, smooth)
    if own_wheels: car_wheels(wb, tex, wheels, wheel_ratio)
    else: wb.free(); wb = bmesh.new()
    # faces are drawn single-sided: where the back of a panel can be seen it gets a dark lining facing the other way
    back = bm.faces.layers.int['back']; en = bm.verts.layers.float_vector['export_normal']; vmap = {}; nb = 0
    for f in bm.faces:
        if not f[back]: continue
        for v in f.verts:
            if v not in vmap: vmap[v] = wb.verts.new(v.co - Vector(v[en]) * .0015)
        try: wb.faces.new([vmap[v] for v in reversed(f.verts)]).material_index = RUBBER; nb += 1
        except ValueError: pass                                # the model already has a face there
    log('car: lining %d faces, %d verts' % (nb, len(vmap)))
    for im in [i for i in bpy.data.images if i.users == 0]: bpy.data.images.remove(im)
    return bm, wb, lamps, wheels

def body_object(name, bm, mats):
    """A scene object from a bmesh that carries its own normals in the vertex layer 'export_normal': the bake and the page use them."""
    for e in bm.edges: e.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(MATS[m])
    no = np.zeros(len(me.vertices) * 3, np.float32); me.attributes['export_normal'].data.foreach_get('vector', no)
    me.normals_split_custom_set_from_vertices([tuple(x) for x in no.reshape(-1, 3)])
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob); log(name, len(me.vertices), 'verts'); return ob

def tube(bm, a, b, r, mi, seg=6):
    """An open round rod from a to b."""
    a, b = Vector(a), Vector(b); ax = (b - a).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u)
    ring = lambda p: [p + (u * math.cos(2 * math.pi * k / seg) + w * math.sin(2 * math.pi * k / seg)) * r for k in range(seg + 1)]
    sheet(bm, [ring(a), ring(b)], mi, lambda c, j, i: (c - a) - ax * (c - a).dot(ax))

def wire_wheel(R, RR=.205, hw=.095):
    """A wire wheel on its axle: the axle is X and the outer face looks along +X. Tyre, polished rim, 72 laced spokes,
    hub and a two-eared spinner. R = tyre radius, RR = rim radius, hw = half the tyre's width."""
    w = bmesh.new(); SEG = 44
    def turn(prof, mi, hint, seg=SEG):
        sheet(w, [[(x, r * math.cos(2 * math.pi * j / seg), r * math.sin(2 * math.pi * j / seg)) for x, r in prof] for j in range(seg + 1)], mi, hint)
    sh = [(hw - .032 + .032 * math.sin(math.radians(a)), R - .032 + .032 * math.cos(math.radians(a))) for a in (0, 18, 36, 54, 72, 90)]
    half = sh + [(hw + .004, R - .072), (hw, RR + .028), (.084, RR + .006)]; core = (R + RR) / 2
    turn([(-x, r) for x, r in half[::-1]] + half, RUBBER, lambda c, j, i: c - Vector((0, c.y, c.z)).normalized() * core)
    rim = [(.084, RR + .006), (.090, RR + .003), (.091, RR - .005), (.085, RR - .013), (.072, RR - .019), (.048, RR - .034), (-.05, RR - .034), (-.074, RR - .019), (-.084, RR + .006)]
    turn(rim, RIM, lambda c, j, i: Vector((2.0 if c.x > .08 else 0, -c.y, -c.z)))
    ra = RR - .034
    for k in range(36):                                   # two rows, laced in opposite directions
        s = 1 if k % 2 else -1
        for xh, rh, xr, t, off in ((.074, .036, -.012, 2 * math.pi * k / 36, s * math.radians(24)), (.004, .060, .030, 2 * math.pi * (k + .5) / 36, -s * math.radians(15))):
            tube(w, (xh, rh * math.cos(t), rh * math.sin(t)), (xr, ra * math.cos(t + off), ra * math.sin(t + off)), .0032, RIM)
    hub = [(-.03, .070), (.0, .066), (.012, .058), (.04, .044), (.074, .040), (.086, .034), (.094, .030), (.110, .027), (.118, .018), (.121, 0)]
    out = lambda c, j, i: Vector((.02, c.y, c.z))
    turn(hub[:6], RIM, out, 20); turn(hub[5:], CHROME, out, 20)
    for a0 in (0, math.pi):                               # the spinner's two ears
        e = bmesh.new(); box(e, (-.5, -.5, 0), (.5, .5, 1), CHROME)
        for v in e.verts:
            u = v.co.z; v.co = Vector((.103 + lerp(.016, .008, u) * v.co.x + .006 * u, lerp(.026, .013, u) * v.co.y, lerp(.022, .082, u)))
        append(w, e, Matrix.Rotation(a0 + .5, 4, 'X')); e.free()
    disc(w, (-.02, 0, 0), ra, (1, 0, 0), RUBBER, 24)      # a dark drum behind the spokes
    return to_mesh(w, 'wheel')

if CAR == 'box':

    # ---- the body: plan outline, shoulder line, crown
    Wf = spline([(-2.45, .872), (-1.9, .9), (-1.2, .92), (0, .925), (1.3, .918), (1.9, .902), (2.45, .88)])         # half width along the car
    zsh = spline([(-2.45, .872), (-2.0, .893), (-1.5, .908), (-.8, .916), (0, .918), (.8, .91), (1.5, .887), (2.0, .86), (2.45, .828)])   # shoulder height
    crown = spline([(-2.45, .03), (-1.6, .04), (0, .045), (.84, .047), (2.45, .04)])                                 # centre line above the shoulders
    ENDS = {1: dict(yc=2.382, B=.04, R=.12), -1: dict(yc=2.382, B=.03, R=.10)}       # nose, tail: centre of the face, bow, corner radius
    WHEEL_Y = (1.50, -1.35); WHEEL_X = .775; RA = .372; ZC = .32                      # axles, track, arch radius, wheel centre height
    zbase = lin([(-2.5, .265), (-1.8, .24), (-.95, .165), (1.1, .165), (1.95, .215), (2.5, .235)])                    # lower edge of the body
    FB = (.395, .535); RB = (.42, .56)                                              # bumper heights, front and rear
    RFIL, QC, ZM, CHAM = .028, .09, .56, .40                                         # shoulder fillet, crease below the shoulder, widest height, lean above the crease                                                   # shoulder fillet, crease below the shoulder, widest height
    DOORS = (.62, -.62)                                                              # door shut lines
    COWL, BOOTL = .52, -1.66                                                         # deck rows just ahead of the windscreen and just behind the rear window
    _eg = {}
    def end_geom(sign, d):
        k = (sign, round(d, 6))
        if k in _eg: return _eg[k]
        E = ENDS[sign]; yc = E['yc'] - d; B = E['B']; r = max(E['R'] - d, .012); yend = yc - B
        xf = Wf(sign * yend) - d - r
        for _ in range(4):
            th1 = math.pi / 2 - math.atan2(2 * B, xf); xf = Wf(sign * yend) - d - r * (1 - math.cos(th1))
        cy = yend - r * math.sin(th1)
        _eg[k] = g = dict(yc=yc, B=B, r=r, yend=yend, xf=xf, th1=th1, cy=cy, cx=Wf(sign * cy) - d - r)
        return g
    def bp(sm, d=0.0):
        """A point of the body's plan outline, inset by d (negative = outside the body). sm = a path sample:
        ('F', s) across the nose face, ('CF', f) round the front corner, ('S', y) along the side, ('CR', f), ('R', s) for the tail."""
        k = sm[0]
        if k == 'S': return (Wf(sm[1]) - d, sm[1])
        sign = 1 if k in ('F', 'CF') else -1; g = end_geom(sign, d)
        if k in ('F', 'R'): s = sm[1]; return (s * g['xf'], sign * (g['yc'] - g['B'] * s * s))
        th = sm[1] * g['th1']; y = g['cy'] + g['r'] * math.sin(th)
        return (g['cx'] + g['r'] * math.cos(th) + Wf(sign * y) - Wf(sign * g['cy']), sign * y)
    def tum(sm): return 1.0 if sm[0] == 'S' else (.35 if sm[0] in 'FR' else lerp(1.0, .35, sm[1]))
    def dmain(z):
        """How far the flank sits inside the widest outline at height z: tumblehome above ZM, tuck-under below."""
        return .010 * ((z - ZM) / .283) ** 2 if z >= ZM else .05 * ((ZM - z) / (ZM - .165)) ** 1.8
    def Dcap(sm):
        """Inset of the top deck's edge for this sample, and the shoulder height it was worked out from."""
        if sm[0] == 'F': sm = ('CF', 1.0)
        if sm[0] == 'R': sm = ('CR', 1.0)
        zr = zsh(bp(sm, .05)[1])
        return tum(sm) * (dmain(zr - QC) + (QC - RFIL) * CHAM) + RFIL, zr
    YJF = bp(('CF', 1.0), Dcap(('CF', 1.0))[0])[1]; YJR = bp(('CR', 1.0), Dcap(('CR', 1.0))[0])[1]     # where the deck meets nose and tail
    def bend(y):
        """Deck rows bow forward at the nose and at the windscreen, backward at the tail and the rear window."""
        return (ENDS[1]['B'] * sstep(YJF - 1.0, YJF, y) - ENDS[-1]['B'] * sstep(YJR + .9, YJR, y)
                + .15 * math.exp(-((y - COWL) / .28) ** 2) - .10 * math.exp(-((y - BOOTL - .07) / .25) ** 2))
    def ztop(s, y):
        """Height of the deck: s = 0 centre line .. 1 edge, y = the row's edge position. A low raised centre runs back from the grille."""
        return zsh(y) + crown(y) * (1 - s * s) + .010 * sstep(1.0, 2.2, y) * (1 - sstep(.30, .46, s))
    def body_top(x, y):
        yj = y
        for _ in range(8):
            s = min(abs(x) / (Wf(yj) - Dcap(('S', yj))[0]), 1.0); yj = y - bend(yj) * (1 - s * s)
        return ztop(s, yj)

    # ---- path samples round half the body, nose centre to tail centre
    CAP_S = [.855 * i / 18 for i in range(19)] + [.866, .933, 1.0]; NLINE = 18         # the narrow column is the bonnet and boot shut line
    def zlow(y):
        """Lower edge of the flank: the sill, or the wheel arch where there is one (a half circle with straight drops to the sill)."""
        for yc in WHEEL_Y:
            if abs(y - yc) <= RA + 1e-6: return max(zbase(y), ZC + math.sqrt(max(RA * RA - (y - yc) ** 2, 0)))
        return zbase(y)
    st = set()
    for yc in WHEEL_Y:
        for k in range(31): st.add(round(yc + RA * math.cos(math.radians(6 * k)), 5))
        for s_ in (-1, 1):
            for e in (.004, .022, .05): st.add(round(yc + s_ * (RA + e), 5))
    for y in (DOORS[0] + .004, DOORS[0] - .004, DOORS[1] + .004, DOORS[1] - .004, COWL, COWL + .045, COWL + .054, BOOTL, BOOTL - .009): st.add(round(y, 5))
    for y in np.arange(-2.19, 2.1901, .05):
        if any(abs(y - yc) < RA + .06 for yc in WHEEL_Y) or any(abs(y - q) < .018 for q in st): continue
        st.add(round(float(y), 5))
    SIDE = [('S', y, zlow(y)) for y in sorted(st, reverse=True)]
    NCF, NCR = 9, 9
    SMS = ([('F', s) for s in CAP_S[:-1]] + [('CF', 1 - k / NCF) for k in range(NCF + 1)] + SIDE
           + [('CR', k / NCR) for k in range(NCR + 1)] + [('R', s) for s in CAP_S[-2::-1]])
    def sm_zl(sm): return sm[2] if sm[0] == 'S' else zbase(2.3 if sm[0] in ('F', 'CF') else -2.3)
    def flare(sm, z):
        """A small lip pushed out round the wheel arches."""
        if sm[0] != 'S': return 0.0
        f = 0.0
        for yc in WHEEL_Y:
            dist = math.hypot(sm[1] - yc, z - ZC) - RA if z >= ZC else abs(sm[1] - yc) - RA
            f = max(f, .014 * (1 - sstep(0, .04, max(dist, 0))))
        return f
    LOWF = [0, .05, .12, .22, .34, .47, .60, .73, .86, 1.0]; TOPQ = [.108, .096, .084, .062, .044, RFIL]; NWALL = len(LOWF) + len(TOPQ)
    def tuck(sm, z):
        """Under the bumpers the nose and tail roll in toward the underside."""
        if sm[0] == 'S': return 0.0
        zb = (FB[0] if sm[0] in ('F', 'CF') else RB[0]) + .02; zl = sm_zl(sm)
        return (1.0 if sm[0] in 'FR' else sm[1]) * .085 * ((zb - z) / (zb - zl)) ** 1.6 if z < zb else 0.0
    def wall_d(sm, z, ze, zref):
        q = ze - z; t = tum(sm)
        return t * (dmain(zref - QC) + (QC - q) * CHAM if q < QC else dmain(z)) - flare(sm, z) + tuck(sm, z)
    def wall_col(sm):
        D, zref = Dcap(sm); xb, yb = bp(sm, D); t = tum(sm)
        ze = ztop(sm[1], YJF if sm[0] == 'F' else YJR) if sm[0] in 'FR' else zsh(yb)
        zl = sm_zl(sm); col = []
        for z in [lerp(zl, ze - .13, f) for f in LOWF] + [ze - q for q in TOPQ]: col.append((*bp(sm, wall_d(sm, z, ze, zref)), z))
        dA = D - RFIL; A = (dA, ze - RFIL); C = (dA - t * RFIL * CHAM, ze); B = (D, ze)
        for u in (.2, .4, .6, .8, 1.0):
            col.append((*bp(sm, (1 - u) ** 2 * A[0] + 2 * u * (1 - u) * C[0] + u * u * B[0]), (1 - u) ** 2 * A[1] + 2 * u * (1 - u) * C[1] + u * u * B[1]))
        return col
    def body_x(y, z):
        """Where the flank is at (y, z), for trim that sits on it."""
        sm = ('S', y); D, zref = Dcap(sm); return Wf(y) - wall_d(sm, z, zsh(y), zref)
    def body_hint(c, j=0, i=0): return c - Vector((0, min(max(c.y, -1.75), 1.75), .5))

    half = bmesh.new()
    cols = [wall_col(sm) for sm in SMS]
    PW = [[c[k] for c in cols] for k in range(len(cols[0]))]
    def wall_mat(k, j):
        a, b = SMS[j], SMS[j + 1]
        if a[0] == 'S' and b[0] == 'S' and abs(a[1] - b[1]) < .0085 and any(abs((a[1] + b[1]) / 2 - y) < .001 for y in DOORS) and 1 <= k < NWALL - 1: return RUBBER
        if a[0] == 'F' and b[0] == 'F' and max(a[1], b[1]) < .58 and k in (1, 2): return RUBBER          # air intake under the front bumper
        return PAINT
    sheet(half, PW, wall_mat, body_hint)
    CAPSM = [sm for sm in SMS if sm[0] not in 'FR']
    capy = []; PC = []
    for sm in CAPSM:
        xb, yb = bp(sm, Dcap(sm)[0]); capy.append(yb)
        PC.append([(s * xb, yb + bend(yb) * (1 - s * s), ztop(s, yb)) for s in CAP_S])
    def cap_mat(j, i):
        hi, lo = max(capy[j], capy[j + 1]), min(capy[j], capy[j + 1]); e = 1e-4
        if hi <= COWL - .10 + e and lo >= BOOTL + .16 - e and i < NLINE: return None         # hidden under the glasshouse
        if i <= NLINE:
            if lo >= COWL - e and hi <= COWL + .054 + e: return RUBBER                       # the vent panel under the wipers, and the bonnet's rear edge
            if lo >= BOOTL - .009 - e and hi <= BOOTL + e: return RUBBER                     # the boot lid's front edge
        if i == NLINE and (lo >= COWL + .054 - e or hi <= BOOTL - .009 + e): return RUBBER   # bonnet and boot side shut lines
        return PAINT
    sheet(half, PC, cap_mat, (0, 0, 1))
    # wheel arches: a painted return, then a dark liner
    for yc in WHEEL_Y:
        js = [j for j, sm in enumerate(SMS) if sm[0] == 'S' and abs(sm[1] - yc) <= RA + .0041]
        edge = [PW[0][j] for j in js]; inner = [(p[0] - .035, p[1], p[2]) for p in edge]; liner = [(.50, p[1], p[2]) for p in edge]
        ah = lambda c, j, i, yc=yc: Vector((0, yc - c.y, ZC + .1 - c.z))
        sheet(half, [edge, inner], PAINT, ah); sheet(half, [inner, liner], RUBBER, ah)
        poly(half, liner, RUBBER, (1, 0, 0))
    # underbody: dark plates just above the lower edges, left open at the wheel wells
    YA = (WHEEL_Y[1] - RA - .004, WHEEL_Y[1] + RA + .004, WHEEL_Y[0] - RA - .004, WHEEL_Y[0] + RA + .004)
    UY = [-2.26, -1.8, YA[0], YA[1], -.95, 1.1, YA[2], YA[3], 1.95, 2.24]            # it follows the lower edge of the body, just above it
    sheet(half, [[(x, y, zbase(y) + .003) for x in (0, .5, .86 if YA[1] <= y <= YA[2] else .82)] for y in UY],
          lambda j, i: None if i == 1 and (YA[0] - 1e-6 <= UY[j] < YA[1] or YA[2] - 1e-6 <= UY[j] < YA[3]) else RUBBER, (0, 0, -1))

    # ---- sweeps along the outline: bumpers, rubbing strips, tail lights
    def sweep(bm, sms, prof, mi, base=0.0, caps=(True, True), mode='centroid'):
        """prof = [(out, z)]: distance outside the outline and height. mi = one slot or one per profile segment."""
        P = [[(*bp(sm, (base(sm) if callable(base) else base) - o), z) for o, z in prof] for sm in sms]
        cen = [Vector(np.mean(np.array(r), axis=0)) for r in P]
        if mode == 'centroid': hint = lambda c, j, i: c - (cen[j] + cen[j + 1]) / 2
        else: hint = lambda c, j, i: Vector((c.x, 0, 0)) + (c - Vector((0, min(max(c.y, -1.9), 1.9), c.z)))
        sheet(bm, P, (lambda j, i: mi[i]) if isinstance(mi, (list, tuple)) else mi, hint)
        for on, a, b in ((caps[0], 0, 1), (caps[1], -1, -2)):
            if on: poly(bm, P[a], mi[0] if isinstance(mi, (list, tuple)) else mi, cen[a] - cen[b])
    def bumper(bm, sms, z0, z1):
        zm = (z0 + z1) / 2
        sweep(bm, sms, [(-.015, z1 - .004), (.040, z1), (.058, z1 - .010), (.066, z1 - .032), (.066, z0 + .032), (.058, z0 + .010), (.040, z0), (-.015, z0 + .004)], CHROME, caps=(False, True))
        sweep(bm, sms[:-1], [(.060, zm + .024), (.078, zm + .019), (.078, zm - .019), (.060, zm - .024)], RUBBER, caps=(False, True))
    bumper(half, [('F', s) for s in np.linspace(0, 1, 13)[:-1]] + [('CF', f) for f in np.linspace(1, 0, 10)] + [('S', y) for y in np.linspace(2.19, 1.96, 5)], *FB)
    bumper(half, [('R', s) for s in np.linspace(0, 1, 13)[:-1]] + [('CR', f) for f in np.linspace(1, 0, 10)] + [('S', y) for y in np.linspace(-2.19, -1.80, 6)], *RB)
    side_run = [('S', y) for y in np.linspace(WHEEL_Y[0] - RA - .06, WHEEL_Y[1] + RA + .06, 30)]
    sweep(half, side_run, [(-.004, .480), (.009, .477), (.009, .453), (-.004, .450)], CHROME, base=lambda sm: Wf(sm[1]) - body_x(sm[1], .465))      # rubbing strip
    sweep(half, side_run, [(-.006, .222), (.010, .218), (.012, .176), (.004, .168), (-.012, .168)], CHROME, base=lambda sm: Wf(sm[1]) - body_x(sm[1], .214))   # sill moulding
    # tail lights: red ribs with dark grooves, chrome above and below, wrapping the corner
    TL = (.655, .795); tl_sms = [('R', s) for s in np.linspace(.37, 1, 8)[:-1]] + [('CR', f) for f in np.linspace(1, .42, 6)]
    prof = [(-.012, TL[0])]; pm = []
    for k in range(5):
        a = TL[0] + k * .028; prof += [(.006, a + .003), (.014, a + .007), (.014, a + .021), (.006, a + .025)]; pm += [RUBBER, ETAIL, ETAIL, ETAIL]
    prof.append((-.012, TL[1])); pm.append(RUBBER)
    sweep(half, tl_sms, prof, pm, mode='out')
    def lens_frame(bm, sms, z0, z1):
        """A chrome surround for a lens band: a bar above and below, and a short upright at each end."""
        def beyond(a, b):                          # a sample 9 mm past the end a, away from b
            st_ = .012 if a[0] in 'FR' else .055; return (a[0], a[1] + (st_ if a[1] > b[1] or a[0] != b[0] else -st_))
        ends = [beyond(sms[0], sms[1]), beyond(sms[-1], sms[-2])]; run = [ends[0]] + list(sms) + [ends[1]]
        for z in (z0 - .009, z1):
            sweep(bm, run, [(-.012, z), (.018, z), (.018, z + .009), (-.012, z + .009)], CHROME)
        for pair in ((ends[0], sms[0]), (sms[-1], ends[1])):
            sweep(bm, pair, [(-.012, z0), (.018, z0), (.018, z1), (-.012, z1)], CHROME)
    lens_frame(half, tl_sms, TL[0], TL[1])

    # ---- flat details bent onto the bowed nose and tail. Local coordinates: (x, o, z), o = how far it stands out of the face.
    def facepart(dst, sign, fn):
        t = bmesh.new(); fn(t); E = ENDS[sign]; xf = end_geom(sign, 0.0)['xf']
        for v in t.verts: v.co.y = sign * (E['yc'] + v.co.y - E['B'] * (v.co.x / xf) ** 2)
        if sign < 0: bmesh.ops.reverse_faces(t, faces=t.faces[:])
        append(dst, t, I4); t.free()
    def frame(t, x0, x1, z0, z1, w, o0, o1, mi):
        box(t, (x0 - w, o0, z0 - w), (x1 + w, o1, z0), mi); box(t, (x0 - w, o0, z1), (x1 + w, o1, z1 + w), mi)
        box(t, (x0 - w, o0, z0), (x0, o1, z1), mi); box(t, (x1, o0, z0), (x1 + w, o1, z1), mi)
    HL = [(.305, .505), (.525, .725)]; HZ = (.642, .748)                              # two rectangular lamps a side
    cl_sms = [('CF', f) for f in np.linspace(.84, .08, 8)]                             # pale corner lamps wrap the front corners beside them
    sweep(half, cl_sms, [(-.012, HZ[0] - .008), (.009, HZ[0] - .004), (.009, HZ[1] + .004), (-.012, HZ[1] + .008)], PLATE, mode='out')
    lens_frame(half, cl_sms, HZ[0] - .008, HZ[1] + .008)
    def headlamps(t):
        box(t, (.293, -.03, HZ[0] - .02), (.740, .006, HZ[1] + .02), RUBBER)
        frame(t, .293, .740, HZ[0] - .02, HZ[1] + .02, .009, -.03, .014, CHROME)
        for x0, x1 in HL:
            box(t, (x0, -.01, HZ[0]), (x1, .012, HZ[1]), EHEAD); frame(t, x0, x1, HZ[0], HZ[1], .008, -.01, .022, CHROME)
    facepart(half, 1, headlamps)

    # ---- the glasshouse: windscreen, side glass, rear window, pillars and roof as one ringed box
    GH = {1: dict(y0=.66, y1=-.02, b0=.15, b1=.10, r0=.07, r1=.09), -1: dict(y0=1.66, y1=1.14, b0=.10, b1=.07, r0=.12, r1=.13)}   # set back and low: a long bonnet
    XW0, XW1, GTAP, RCROWN, AR = .845, .665, .02, .032, .05
    zrc = spline([(-1.33, 1.255), (-1.14, 1.285), (-.85, 1.315), (-.5, 1.33), (-.15, 1.322), (-.02, 1.308), (.15, 1.285)])        # roof line, 1.33 m at its highest
    def zroof(x, y): return zrc(y) - RCROWN * (x / XW1) ** 2
    _gg = {}
    def g_geom(sign, h, e):
        k = (sign, round(h, 6), round(e, 6))
        if k in _gg: return _gg[k]
        G = GH[sign]; yc = lerp(G['y0'], G['y1'], h) + .012 * 4 * h * (1 - h) - e; B = lerp(G['b0'], G['b1'], h); r = max(lerp(G['r0'], G['r1'], h) - e, .012)
        xe = lerp(XW0, XW1, h) + .010 * 4 * h * (1 - h) - e - GTAP; xf = xe - r
        for _ in range(4):
            th1 = math.pi / 2 - math.atan2(2 * B, xf); xf = xe - r * (1 - math.cos(th1))
        yend = yc - B
        _gg[k] = g = dict(yc=yc, B=B, r=r, xf=xf, th1=th1, yend=yend, cy=yend - r * math.sin(th1), cx=xe - r, xe=xe)
        return g
    def gp(sm, h, e=0.0):
        """A point of the glasshouse outline at height fraction h (0 = on the body, 1 = the roof edge), inset by e."""
        k = sm[0]
        if k == 'S':
            a = g_geom(1, h, e); b = g_geom(-1, h, e); t = sm[1]
            return (a['xe'] + GTAP * (1 - (2 * t - 1) ** 2), lerp(a['cy'], -b['cy'], t))
        sign = 1 if k in ('F', 'CF') else -1; g = g_geom(sign, h, e)
        if k in ('F', 'R'): s = sm[1]; return (s * g['xf'], sign * (g['yc'] - g['B'] * s * s))
        th = sm[1] * g['th1']; return (g['cx'] + g['r'] * math.cos(th), sign * (g['cy'] + g['r'] * math.sin(th)))
    GS = [.98 * i / 16 for i in range(17)] + [1.0]
    TB, TQ = .565, .80                                                               # door glass ends, quarter glass ends (along the side)
    GT = [.010] + list(np.linspace(.010, TB, 13)[1:]) + [TB + .010] + list(np.linspace(TB + .010, TQ, 6)[1:]) + [TQ + .010, .85, .89, .93, .965]
    GSM = ([('F', s) for s in GS[:-1]] + [('CF', 1 - k / 6) for k in range(7)] + [('S', float(t)) for t in GT]
           + [('CR', k / 7) for k in range(8)] + [('R', s) for s in GS[-2::-1]])
    def gcoord(sm): return {'F': sm[1], 'CF': 2 - sm[1], 'S': 2 + sm[1], 'CR': 3 + sm[1], 'R': 5 - sm[1]}[sm[0]]
    def gcol(j):
        c = (gcoord(GSM[j]) + gcoord(GSM[j + 1])) / 2
        for lim, m in ((.98, GLASS), (1, CHROME), (2, PAINT), (2.010, CHROME), (2 + TB, GLASS), (2 + TB + .010, CHROME), (2 + TQ, GLASS), (2 + TQ + .010, CHROME), (4, PAINT), (4.02, CHROME)):
            if c < lim: return m
        return GLASS
    GH_H = [0, .025] + list(np.linspace(.025, .93, 9)[1:]) + [.955]
    def g_col(sm):
        x0, y0 = gp(sm, 0); x1, y1 = gp(sm, 1); zb = body_top(x0, y0) - .004; zt = zroof(x1, y1)
        col = [(*gp(sm, h), lerp(zb, zt, h)) for h in GH_H]
        A = Vector(col[-1]); C = Vector((x1, y1, zt)); xb, yb = gp(sm, 1, AR); B = Vector((xb, yb, zroof(xb, yb)))
        for u in (.2, .4, .6, .8, 1.0): col.append(tuple((1 - u) ** 2 * A + 2 * u * (1 - u) * C + u * u * B))
        return col
    gcols = [g_col(sm) for sm in GSM]
    PG = [[c[k] for c in gcols] for k in range(len(gcols[0]))]
    def g_mat(k, j):
        m = gcol(j)
        if k >= len(GH_H) - 1: return PAINT
        if k == 0 or k == len(GH_H) - 2: return CHROME if m != PAINT else PAINT
        return m
    def g_hint(c, j=0, i=0): return c - Vector((0, min(max(c.y, -.9), .2), 1.0))
    sheet(half, PG, g_mat, g_hint)
    RSM = [sm for sm in GSM if sm[0] not in 'FR']
    rb = [gp(sm, 1, AR) for sm in RSM]; yjf, yjr = rb[0][1], rb[-1][1]
    PR = []
    for xb, yb in rb:
        bd = lerp(-g_geom(-1, 1, AR)['B'], g_geom(1, 1, AR)['B'], (yb - yjr) / (yjf - yjr))
        PR.append([(s * xb, yb + bd * (1 - s * s), zroof(s * xb, yb + bd * (1 - s * s))) for s in GS])
    sheet(half, PR, PAINT, (0, 0, 1))

    # ---- door handle, door mirror
    hy = DOORS[1] + .13; hz = zsh(hy) - .135; hx = body_x(hy, hz)
    box(half, (hx - .03, hy - .075, hz - .022), (hx + .007, hy + .075, hz + .022), RUBBER)
    box(half, (hx - .03, hy - .062, hz - .011), (hx + .017, hy + .062, hz + .011), CHROME)
    mb = slab(.17, .098, .075, .03, .05, soft=.024, both=True)
    MM = Matrix.Translation((.972, .32, .938)) @ Matrix.Rotation(math.radians(-9), 4, 'Z'); mb.normal_update()
    for f in mb.faces: f.material_index = CHROME if f.normal.y < -.95 else PAINT              # its flat back is the mirror
    append(half, mb, MM); mb.free()
    box(half, (.84, .325, .915), (.905, .38, .958), PAINT)
    prune(half)

    car = bmesh.new()
    append(car, half, I4); append(car, half, MIRX); half.free()

    # ---- centre parts: grille, number plates, exhaust
    GX, GZ0 = .27, .548; GZ1 = ztop(0, YJF) + .012
    def grille(t):
        box(t, (-GX, -.075, GZ1 - .024), (GX, .046, GZ1), CHROME)                              # the shell's top runs back into the bonnet
        box(t, (-GX, -.03, GZ0), (GX, .046, GZ0 + .02), CHROME)
        for sx in (-1, 1): box(t, (min(sx * GX, sx * (GX - .024)), -.03, GZ0 + .02), (max(sx * GX, sx * (GX - .024)), .046, GZ1 - .024), CHROME)
        box(t, (-GX + .024, -.03, GZ0 + .02), (GX - .024, .012, GZ1 - .024), RUBBER)
        n = 19
        for k in range(n):
            x = lerp(-GX + .048, GX - .048, k / (n - 1)); box(t, (x - .0045, .0, GZ0 + .02), (x + .0045, .034, GZ1 - .024), CHROME)
    facepart(car, 1, grille)
    def plate_f(t):
        box(t, (-.26, .05, FB[0] + .012), (.26, .084, FB[1] - .012), PLATE); frame(t, -.26, .26, FB[0] + .012, FB[1] - .012, .008, .05, .08, RUBBER)
    facepart(car, 1, plate_f)
    def plate_r(t):
        box(t, (-.26, -.02, .668), (.26, .012, .782), PLATE); frame(t, -.26, .26, .668, .782, .009, -.02, .018, CHROME)
    facepart(car, -1, plate_r)
    def screen_pt(x, h, lift=.014):
        """A point just above the windscreen: x across, h = 0 at its base .. 1 at the roof."""
        def at(hh):
            g = g_geom(1, hh, 0.0); sm = ('F', x / g['xf']); x0, y0 = gp(sm, 0); x1, y1 = gp(sm, 1)
            return Vector((*gp(sm, hh), lerp(body_top(x0, y0) - .004, zroof(x1, y1), hh)))
        p = at(h); up = (at(h + .05) - p).normalized()
        return p + up.cross(Vector((-1, 0, 0))).normalized() * lift
    t = bmesh.new()
    for xa, xb, xp in ((-.66, -.06, -.30), (.02, .62, .38)):                          # two wipers parked low on the glass, and their arms
        pts = [screen_pt(lerp(xa, xb, u), lerp(.085, .05, u)) for u in np.linspace(0, 1, 6)]
        for a, b in zip(pts, pts[1:]): cyl(t, a, b, .007, 0, seg=6)
        cyl(t, screen_pt(xp, .0, .02), screen_pt(lerp(xa, xb, .5), .0675, .022), .006, 0, seg=6)
    append(car, t, I4, RUBBER); t.free()
    t = bmesh.new(); cyl(t, (-.48, -2.26, .262), (-.48, -2.43, .255), .032, 0, seg=14); append(car, t, I4, CHROME); t.free()

    # ---- wheels: tyre, flat-faced alloy with 15 slots, centre cap
    def build_wheel():
        w = bmesh.new(); SEG = 60; ring = lambda j: 2 * math.pi * j / SEG
        def lathe(prof, mi, hint):
            sheet(w, [[(x, r * math.cos(ring(j)), r * math.sin(ring(j))) for x, r in prof] for j in range(SEG + 1)], mi, hint)
        sh = [(.0725 + .03 * math.sin(math.radians(a)), .29 + .03 * math.cos(math.radians(a))) for a in (0, 22.5, 45, 67.5, 90)]
        tyre = [(-.095, .2), (-.1025, .215), (-.1045, .25)] + [(-x, r) for x, r in sh[::-1]] + sh + [(.1045, .25), (.1025, .215), (.095, .2)]
        lathe(tyre, RUBBER, lambda c, j, i: c - Vector((0, c.y, c.z)).normalized() * .262)
        FX = .082
        rimp = [(.095, .2), (.100, .196), (.100, .186), (.088, .180), (FX, .174), (FX, .150), (FX, .106), (FX, .046)]
        lathe(rimp, lambda j, i: None if (i == 5 and j % 4 < 2) else RIM, (1, 0, 0))
        for k in range(15):
            a = [ring(4 * k), ring(4 * k + 1), ring(4 * k + 2)]; P = lambda r, an, x: (x, r * math.cos(an), r * math.sin(an))
            per = [(.150, a[0]), (.150, a[1]), (.150, a[2]), (.106, a[2]), (.106, a[1]), (.106, a[0])]; cen = Vector(P(.128, a[1], FX - .009))
            sheet(w, [[P(r, an, FX - .018) for r in (.106, .150)] for an in a], RUBBER, (1, 0, 0))
            for q in range(6):
                (r0, a0), (r1, a1) = per[q], per[(q + 1) % 6]
                sheet(w, [[P(r0, a0, FX), P(r1, a1, FX)], [P(r0, a0, FX - .018), P(r1, a1, FX - .018)]], RUBBER, lambda c, j, i: cen - c)
        cyl(w, (FX - .004, 0, 0), (FX + .012, 0, 0), .046, CHROME, seg=20)
        for k in range(5):
            an = 2 * math.pi * (k + .5) / 5; cyl(w, (FX - .004, .076 * math.cos(an), .076 * math.sin(an)), (FX + .008, .076 * math.cos(an), .076 * math.sin(an)), .0085, CHROME, seg=8)
        disc(w, (-.09, 0, 0), .2, (-1, 0, 0), RUBBER, 24)
        return to_mesh(w, 'wheel')
    wheel = build_wheel()
    for yc in WHEEL_Y:
        append_mesh(car, wheel, Matrix.Translation((WHEEL_X, yc, ZC)))
        append_mesh(car, wheel, Matrix.Translation((-WHEEL_X, yc, ZC)) @ MIRX)
    prune(car)
    co = np.array([v.co[:] for v in car.verts])
    CAR_H = float(co[:, 2].max())
    log('car size: length %.3f  width %.3f  height %.3f  (y %.3f..%.3f)' % (np.ptp(co[:, 1]), np.ptp(co[:, 0]), co[:, 2].max(), co[:, 1].min(), co[:, 1].max()))
    car_ob = to_object('car', car, CM)

    # car lights: what the page draws, and what lights the bake
    XF0 = end_geom(1, 0.0)['xf']; XR0 = end_geom(-1, 0.0)['xf']
    for s in (-1, 1):
        for x0, x1 in HL:
            x = (x0 + x1) / 2; bulb((s * x, ENDS[1]['yc'] + .03 - ENDS[1]['B'] * (x / XF0) ** 2, sum(HZ) / 2), (9, 8.2, 6.6), .06, k='car', d=(0, 1, 0), layer='A')
        light((s * .515, 2.47, .69), (1, .9, .72), 260, .06, spot=75, aim=(s * .7, 14, 0), blend=.5, layer='A')
        for x in (.42, .66):
            bulb((s * x, -(ENDS[-1]['yc'] + .02 - ENDS[-1]['B'] * (x / XR0) ** 2), sum(TL) / 2), (3.2, .13, .06), .055, k='car', d=(0, -1, 0), layer='A')
        light((s * .55, -2.52, .72), (1, .05, .03), 6, .08, layer='A')
    car_obs = [car_ob]; FX, FZ, DZ = .95, 2.5, (-1.0, 1.3)                         # half footprint on the map, and where the doors are (page z)
    CAR_TEXT = 'one black 1980s luxury coupe'
else:
    GLB = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'models', 'car-ref.glb'))
    body, parts, lamps, wheels_at = car_from_glb(GLB, 4.55, own_wheels=WHEELS == 'glb')
    co = np.array([v.co[:] for v in body.verts]); CAR_H = float(co[:, 2].max())
    log('car body: length %.3f  width %.3f  height %.3f' % (np.ptp(co[:, 1]), np.ptp(co[:, 0]), CAR_H))
    if WHEELS != 'glb':
        for front in (True, False):
            ws = [w for w in wheels_at.values() if (w['y'] > 0) == front]; R = sum(w['R'] for w in ws) / len(ws); wm = wire_wheel(R)
            for w in ws:
                xc = min(w['xo'], .835) - .111; M = Matrix.Translation((math.copysign(xc, w['x']), w['y'], R - .004))
                append_mesh(parts, wm, M if w['x'] > 0 else M @ MIRX)
            log('wheels %s: radius %.3f, axle y %.3f' % ('front' if front else 'rear', R, ws[0]['y']))
    # two round tail lamps on the tail panel above the bumper (the model has none), on chrome pods
    bvh = BVHTree.FromBMesh(body); tails = []
    for s in (-1, 1):
        hit, hn = bvh.ray_cast(Vector((s * .42, -4, .575)), Vector((0, 1, 0)), 3.0)[:2]
        P = hit + Vector((0, -.016, 0)); tails.append(P); log('tail lamp at', tuple(round(x, 3) for x in P), 'panel normal', tuple(round(x, 2) for x in hn))
        lathe(parts, P, (0, -1, 0), [(.0, .024), (.02, .022), (.036, .017), (.045, .010)], ETAIL, 24)
        lathe(parts, P, (0, -1, 0), [(.045, .010), (.050, .010), (.053, .005), (.053, -.045)], CHROME, 24)
    car_ob = body_object('car', body, CM); parts_ob = to_object('car_parts', parts, CM, sharp=62); car_obs = [car_ob, parts_ob]
    # car lights: what the page draws, and what lights the bake
    for P0, ax in lamps:
        bulb(P0 + ax * .01, (9, 8.2, 6.6), .07, k='car', d=tuple(ax), layer='A')
        light(P0 + ax * .06, (1, .9, .72), 260, .06, spot=75, aim=(P0.x * 1.3, 14, 0), blend=.5, layer='A')
        log('headlamp at', tuple(round(x, 3) for x in P0), 'facing', tuple(round(x, 2) for x in ax))
    for P in tails:
        bulb(P + Vector((0, -.03, 0)), (3.2, .13, .06), .045, k='car', d=(0, -1, 0), layer='A')
        light(P + Vector((0, -.10, .02)), (1, .05, .03), 6, .05, layer='A')
    FX, FZ, DZ = .88, 2.3, (-.75, .75)
    CAR_TEXT = 'one black 1960s grand touring coupe with wire wheels and chrome bumpers'

# ================================================================ THE PLACE
# ---- ground: one sheet, fine near the car and where its shadow falls, coarse far out
def axis(mid, fine):
    c = [-15 + 30 * i / 86 for i in range(87)]                                   # 0.35 m over the inner 30 m
    for lo, hi in (mid, fine):                                                   # halved near the car, halved again where its shadow lies
        c = sorted(c + [(a + b) / 2 for a, b in zip(c, c[1:]) if lo <= (a + b) / 2 <= hi])
    return sorted(c + [s * v for s in (-1, 1) for v in (17, 20, 25, 32, 42, 60)])
GX_, GY_ = axis((-2.8, 6.4), (-1.45, 3.75)), axis((-3.5, 8.6), (-2.95, 6.15))
g = bmesh.new(); sheet(g, [[(x, y, 0) for x in GX_] for y in GY_], 0, (0, 0, 1))
# ---- bay lines: 2.6 m bays, 5.2 m deep, the car in the centre bay; a second row across the driving lane
BAY_X = [s * v for v in (1.3, 3.9, 6.5, 9.1, 11.7) for s in (-1, 1)]; ROWS = [(-2.6, 2.6), (9.6, 14.8)]
for y0, y1 in ROWS:
    for x in BAY_X:
        ys = [y0] + [y for y in GY_ if y0 + .05 < y < y1 - .05] + [y1]
        sheet(g, [[(x - .06, y, .004), (x + .06, y, .004)] for y in ys], 1, (0, 0, 1))
ground_ob = to_object('ground', g, ['asphalt', 'paint_white'])

# ---- kerbs, low walls, lamp posts
SM_ = ['concrete', 'metal', 'em_lamp']
sur = bmesh.new()
box(sur, (-22.25, 17.7, 0), (22.25, 18.0, .15), 0); box(sur, (-22.25, 18.0, 0), (22.25, 18.25, 1.1), 0)
for s in (-1, 1):
    box(sur, (min(s * 21.7, s * 22.0), -40, 0), (max(s * 21.7, s * 22.0), 17.7, .15), 0)
    box(sur, (min(s * 22.0, s * 22.25), -40, 0), (max(s * 22.0, s * 22.25), 18.0, 1.1), 0)
slice_bm(sur, (1.5, 1.5, .55))
post = bmesh.new()
cyl(post, (0, 0, 0), (0, 0, .5), .2, 0, seg=12); cyl(post, (0, 0, .5), (0, 0, 8.0), .075, 1, seg=10)
slice_bm(post, (0, 0, 1.0))
cyl(post, (0, 0, 7.92), (1.5, 0, 8.06), .045, 1, seg=8); box(post, (1.3, -.17, 7.95), (2.15, .17, 8.08), 1); box(post, (1.38, -.13, 7.925), (2.07, .13, 7.95), 2)
post_me = to_mesh(post, 'post')
POSTS = [(-11, 8), (11, 8), (-11, -10), (11, -10)]
for x, y in POSTS:
    M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(0 if x < 0 else math.pi, 4, 'Z'); append_mesh(sur, post_me, M)
    hx = x + (1.72 if x < 0 else -1.72)
    light((hx, y, 7.88), (1, .74, .46), 2600, .15, spot=140, aim=(hx, y, 0), blend=.7, layer='A')
    bulb((hx, y, 7.92), (10, 7.4, 4.4), .13, k='lamp', d=(0, 0, -1), layer='A')
sur_ob = to_object('surround', sur, SM_)

# ---- a ring of plain dark blocks with a few lit windows: the out-of-focus city. Kept low toward the sun so the lot stays sunlit.
random.seed(11)
BLD = [(78, 0, 22, 16, 22), (65, 26, 18, 14, 14), (60, 60, 26, 18, 30), (28, 70, 20, 14, 18), (0, 88, 30, 16, 26), (-30, 72, 18, 14, 12),
       (-58, 58, 24, 18, 24), (-80, 32, 20, 14, 16), (-72, 0, 24, 16, 20), (-78, -32, 20, 16, 18), (-55, -55, 22, 14, 10), (-33, -78, 26, 14, 9),
       (2, -76, 22, 14, 12), (30, -72, 18, 14, 20), (58, -58, 24, 18, 28), (72, -28, 20, 14, 15)]          # x, y, width, depth, height
city = bmesh.new(); nwin = 0
for x, y, w, d, h in BLD:
    b = bmesh.new(); box(b, (-d / 2, -w / 2, -2), (d / 2, w / 2, h), 0); slice_bm(b, (0, 8, 7))
    ang = math.atan2(-y, -x) + math.radians(random.uniform(-14, 14)); M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(ang, 4, 'Z')
    nrm = M.to_3x3() @ Vector((1, 0, 0))
    for fz in np.arange(2.2, h - 2.4, 3.3):
        for fy in np.arange(-w / 2 + 1.8, w / 2 - 1.7, 3.2):
            if random.random() > .27: continue
            fx = d / 2 + .08; poly(b, [(fx, fy - .5, fz), (fx, fy + .5, fz), (fx, fy + .5, fz + 1.3), (fx, fy - .5, fz + 1.3)], 1, (1, 0, 0))
            u = random.uniform(.55, 1.25); c = (1.3 * u, .85 * u, .42 * u) if random.random() < .7 else (.62 * u, .82 * u, 1.15 * u)
            bulb(M @ Vector((fx + .05, fy, fz + .65)), c, .25, k='window', d=tuple(nrm), layer='A'); nwin += 1
    append(city, b, M); b.free()
city_ob = to_object('city', city, ['building', 'em_win'])
log('lit windows', nwin)

# ---- light: lamps are layer A (set above); the low sun and the sky are layer B
SUN_TO = Vector((.45, .89, -.2487)).normalized()                         # the way the sunlight travels: 14 degrees up, from behind and to the left of the car
sun(SUN_TO, (1, .72, .45), 3.0, angle=1.5, layer='B')
sky((.45, .6, 1.0), .5, layer='B')

STATIC = car_obs + [ground_ob, sur_ob, city_ob]
if PV and 'backface' in FLAGS:                        # the page draws faces single-sided: paint any face seen from behind bright magenta
    for m in MATS.values():
        nt = m.node_tree; out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); geo = nt.nodes.new('ShaderNodeNewGeometry')
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1, 0, 1, 1); em.inputs['Strength'].default_value = .4; mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac']); nt.links.new(nt.nodes[m['bsdf']].outputs['BSDF'], mix.inputs[1])
        nt.links.new(em.outputs['Emission'], mix.inputs[2]); nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
log('total verts', sum(len(o.data.vertices) for o in STATIC))
pr = make_probes([-11, -6, -2.2, 2.2, 6, 11], [-11, -6.5, -3.4, 0, 3.4, 6.5, 11], [.25, 1.1, 1.9])

if PV:
    shots = {'front': ((-4.3, 5.5, 1.62), (0, .3, .55), 42), 'side': ((-8, .1, 1.3), (0, .1, .6), 46), 'high': ((-4.4, 5.4, 6.0), (0, 0, .4), 40),
             'low': ((3.4, 7.4, .32), (0, .2, .62), 38), 'rear': ((4.6, -5.6, 1.5), (0, -.4, .62), 42), 'wide': ((-9.5, -11.5, 2.4), (3, 9, 2.2), 22)}
    if ONLY: shots = {k: v for k, v in shots.items() if k in ONLY}
    for f in FLAGS:                                   # cam=name:x,y,z,tx,ty,tz,lens adds a camera for a closer look
        if f.startswith('cam='):
            n, v = f[4:].split(':'); v = [float(q) for q in v.split(',')]; shots[n] = (tuple(v[:3]), tuple(v[3:6]), v[6])
    if CLAY: shots = {'clay-' + k: v for k, v in shots.items()}
    if 'night' in FLAGS:                              # lamps only: the sun and the sky are switched off
        shots = {'night-' + k: v for k, v in shots.items()}; WORLD['B'] = ((0, 0, 0), 0.0)
        for o in LIGHTS:
            if o['layer'] == 'B': o['layer'] = 'off'
    preview(shots, 'lot', pr)
    sys.exit(0)

mats = {
    'asphalt': dict(tex='tex-asphalt.jpg', tile=.5, desat=.3, target=[.045, .045, .05], gloss=.12, env=.05),
    'paint_white': dict(target=[.5, .5, .47], gloss=.1),
    'car_paint': dict(target=[.006, .006, .008], gloss=1, env=.85),
    'car_glass': dict(target=[.004, .005, .006], gloss=1, env=1),
    'chrome': dict(target=[.55, .55, .55], gloss=1, env=1),
    'rubber': dict(target=[.012, .012, .012], gloss=.15),
    'rim': dict(target=[.35, .35, .36], gloss=.9, env=.7),
    'plate': dict(target=[.62, .6, .5], gloss=.3),
    'concrete': dict(target=[.15, .145, .135], gloss=.05),
    'building': dict(target=[.035, .036, .04], gloss=.1),
    'metal': dict(target=[.06, .06, .065], gloss=.5, env=.15),
    'em_head': dict(emit=[9, 8.2, 6.6], rad=.06, layer='A'),
    'em_tail': dict(emit=[3.2, .13, .06], rad=.07, layer='A'),
    'em_lamp': dict(emit=[10, 7.4, 4.4], rad=.13, layer='A'),
    'em_win': dict(emit=[1.3, .9, .5], rad=.6, layer='A'),
}
B = 12
lines = []
for y0, y1 in ROWS:
    for x in sorted(BAY_X):
        z0, z1 = max(-y1, -B), min(-y0, B)
        if z0 < z1 and abs(x) <= B: lines.append([x, z0, x, z1])
meta = dict(
    name='Car park',
    bounds=dict(x0=-B, x1=B, z0=-B, z1=B), ceil=6,
    solids=[dict(x0=-FX, z0=-FZ, x1=FX, z1=FZ, h=round(CAR_H, 2), label='car')] + [dict(x0=x - .3, z0=-y - .3, x1=x + .3, z1=-y + .3, h=8, label='lamp post') for x, y in POSTS],
    lines=lines,
    labels=[dict(x=0, z=0, text='CAR')],
    zones=[
        dict(x0=-2.3, z0=DZ[0], x1=-FX, z1=DZ[1], text="beside the driver's door"),
        dict(x0=FX, z0=DZ[0], x1=2.3, z1=DZ[1], text='beside the passenger door'),
        dict(x0=-2.3, z0=-FZ - .1, x1=-FX, z1=DZ[0], text="by the front wheel on the driver's side"),
        dict(x0=FX, z0=-FZ - .1, x1=2.3, z1=DZ[0], text='by the front wheel on the passenger side'),
        dict(x0=-2.3, z0=DZ[1], x1=-FX, z1=FZ + .1, text="by the rear wheel on the driver's side"),
        dict(x0=FX, z0=DZ[1], x1=2.3, z1=FZ + .1, text='by the rear wheel on the passenger side'),
        dict(x0=-1.6, z0=-FZ - 3.1, x1=1.6, z1=-FZ, text='in front of the car'),
        dict(x0=-1.6, z0=FZ, x1=1.6, z1=FZ + 3.1, text='behind the car'),
        dict(x0=-3.9, z0=-2.6, x1=-1.3, z1=2.6, text='in the empty bay to the left of the car'),
        dict(x0=1.3, z0=-2.6, x1=3.9, z1=2.6, text='in the empty bay to the right of the car'),
        dict(x0=-B, z0=-2.6, x1=B, z1=2.6, text='in the row of empty bays'),
        dict(x0=-B, z0=-9.6, x1=B, z1=-2.6, text='in the driving lane'),
        dict(x0=-B, z0=-B, x1=B, z1=-9.6, text='in the far row of bays, across the driving lane'),
        dict(x0=-B, z0=2.6, x1=B, z1=B, text='on the open asphalt behind the row of bays'),
    ],
    fallback='in the open car park',
    sun=[round(-SUN_TO.x, 4), round(-SUN_TO.z, 4), round(SUN_TO.y, 4)],        # unit vector toward the sun, page axes
    set_text='An almost empty open-air car park at golden hour: ' + CAR_TEXT + ' parked alone between worn white bay lines, '
             'low sun throwing long shadows across the asphalt, tall lamp posts, and city lights coming on in the distance.',
)
head = bake_export('lot', STATIC, pr, mats, meta, fine=CM)        # the car's chunks also carry 16-bit normals and fine positions
log('chunks', [(c['mat'], c['nv'], c['ni'] // 3) for c in head['chunks']])
