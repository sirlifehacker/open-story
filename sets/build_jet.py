"""Open Story set: the cabin of a large private jet (interior only).

  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_jet.py -- assets/bake preview 64 -0.6
  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_jet.py -- assets/bake bake 600

Other modes, same arguments as preview:
  previewA, previewB   the four views with one light layer only          -> preview-jet-A-*.png, preview-jet-B-*.png
  detail               close-ups (seat, window, door, vase, low angles)   -> preview-jet-x-*.png
  bakeview             bakes and exports like `bake`, then shows the baked vertex light the way the page blends it,
                       single-sided (a face seen from behind is see-through) -> preview-jet-bkA/bkB/bkAB-*.png

Blender axes: X across, +Y toward the cockpit, Z up. Aft bulkhead at Y = -5.2, forward bulkhead at Y = +5.2.
Light layers: A = cabin lamps (two LED lines, reading lights, exit sign), B = daylight (window panes + a few sun patches).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setlib import *
import setlib as SL
import random
random.seed(7)

T = Matrix.Translation
def RX(d): return Matrix.Rotation(math.radians(d), 4, 'X')
def RZ(d): return Matrix.Rotation(math.radians(d), 4, 'Z')
UP = RX(90)                                    # lays a slab down: its bulged face looks up, its z runs toward -y
I4 = Matrix.Identity(4)
def lin(a, b, step):
    n = max(1, round((b - a) / step)); return [a + (b - a) * i / n for i in range(n + 1)]
def face_to(bm, ref, faces=None, away=False):
    """Turn faces so they look toward ref(centre) (or away from it)."""
    bm.normal_update()
    for f in (faces if faces is not None else bm.faces[:]):
        c = f.calc_center_median()
        if (f.normal.dot(Vector(ref(c)) - c) < 0) != away: f.normal_flip()
def merge(dst, src):
    append(dst, src, I4); src.free()

# ---------------------------------------------------------------- cabin numbers
YA, YF = -5.2, 5.2                             # aft and forward bulkheads
FW, WMAX, ZMAX, CW, CZ = .95, 1.18, .90, .45, 1.98   # floor half width, widest half width and its height, ceiling panel half width and height
WIN_Y = [-4.025 + 1.15 * k for k in range(8)]
WIN_Z = 1.05
SEATS = [(-.62, 3.4, -1), (-.62, 1.4, 1), (-.62, -1.2, 1), (-.62, -3.0, 1), (.62, 3.4, -1), (.62, 1.4, 1)]     # x, y, facing (+1 = toward the cockpit)
TAB = dict(x=-.655, y=2.4, w=.60, l=.80, top=.72)
CRED = dict(x0=.70, y0=-3.4, y1=-.4, top=.78)

# ---------------------------------------------------------------- materials (bake colours; the page textures them)
COLS = dict(leather=(.60, .54, .45), shell=(.66, .62, .54), wood=(.05, .035, .028), carpet=(.235, .21, .185), cloth=(.80, .79, .76),
            metal=(.50, .46, .40), glass=(.50, .58, .58), flower_a=(.80, .20, .30), flower_b=(.88, .84, .72), stem=(.07, .20, .06))
for n, c in COLS.items(): mat(n, c, .5 if n in ('wood', 'metal', 'glass') else .8)
emitter('em_window', (.92, .96, 1.0), 9.0, layer='B')
emitter('em_strip', (1.0, .80, .58), 6.0, layer='A')
emitter('em_read', (1.0, .84, .62), 30.0, layer='A')
emitter('em_exit', (.15, 1.0, .40), 4.0, layer='A')

# ---------------------------------------------------------------- the cross-section, by distance along the curve
_N = 600
_p = [(FW + (WMAX - FW) * math.sin(math.pi / 2 * i / _N), ZMAX * i / _N) for i in range(_N + 1)]
_p += [(CW + (WMAX - CW) * math.cos(math.pi / 2 * i / _N), ZMAX + (CZ - ZMAX) * math.sin(math.pi / 2 * i / _N)) for i in range(1, _N + 1)]
_p = np.array(_p); _d = np.r_[0, np.cumsum(np.hypot(*np.diff(_p, axis=0).T))]
SLEN = float(_d[-1])
def prof(s): return float(np.interp(s, _d, _p[:, 0])), float(np.interp(s, _d, _p[:, 1]))
def prof_n(s):
    """Outward normal (x, z) of the right-hand wall at s."""
    x0, z0 = prof(max(s - 2e-3, 0)); x1, z1 = prof(min(s + 2e-3, SLEN)); l = math.hypot(x1 - x0, z1 - z0)
    return (z1 - z0) / l, -(x1 - x0) / l
def s_at_z(z): return float(np.interp(z, _p[:, 1], _d))
def wall_x(z): return float(np.interp(z, _p[:, 1], _p[:, 0]))
def W(side, y, s):
    x, z = prof(s); return Vector((side * x, y, z))

# ---------------------------------------------------------------- shell: walls with window openings, ceiling, floor
DY, DS = .075, .06
RW, RH = .30, .36                              # half size of the patch of wall rebuilt around each window (in y and along the curve)
SC = s_at_z(WIN_Z)
A0, B0, AP, BP, DEPTH = .215, .265, .18, .24, .05        # opening at the wall surface, pane, how far the pane sits back
REVEAL = [(.203, .256, .12), (.190, .247, .5), (AP, BP, 1.0)]
segs, y = [], YA
for k, yw in enumerate(WIN_Y):
    segs.append((lin(y, yw - RW, DY), None)); segs.append((lin(yw - RW, yw + RW, DY), k)); y = yw + RW
segs.append((lin(y, YF, DY), None))
ALLY = []
for ys, k in segs: ALLY += ys if not ALLY else ys[1:]
S_LO, S_MID, S_HI = lin(0, SC - RH, DS), lin(SC - RH, SC + RH, DS), lin(SC + RH, SLEN, DS)
S_ALL = S_LO + S_MID[1:] + S_HI[1:]

def panel(bm, side, ys, ss, mi):
    nu, nv = len(ys) - 1, len(ss) - 1
    grid(bm, lambda u, v: W(side, ys[round(u * nu)], ss[round(v * nv)]), nu, nv, mi)

WIN = []                                       # (centre of the pane, the way it faces) for lights and bulbs
def window(bm, side, yw, ys, ss):
    """The wall around one window: from the patch rectangle in to an oval opening, a flared cream reveal, and the pane."""
    per = [(yy, ss[0]) for yy in ys[:-1]] + [(ys[-1], s_) for s_ in ss[:-1]] + [(yy, ss[-1]) for yy in ys[:0:-1]] + [(ys[0], s_) for s_ in ss[:0:-1]]
    def ang(yy, s_):
        u, v = (yy - yw) / RW, (s_ - SC) / RH
        if abs(u) >= abs(v): return math.pi / 4 * v if u > 0 else math.pi - math.pi / 4 * v
        return math.pi / 2 - math.pi / 4 * u if v > 0 else -math.pi / 2 + math.pi / 4 * u
    th = [ang(*p) for p in per]; n = len(per)
    nxo, nzo = prof_n(SC); cx, cz = prof(SC)
    Pc = Vector((side * cx, yw, cz)); no = Vector((side * nxo, 0, nzo)); ts = Vector((-side * nzo, 0, nxo))
    surf = lambda dy, ds: W(side, yw + dy, SC + ds)
    plane = lambda dy, ds: Pc + Vector((0, dy, 0)) + ts * ds + no * DEPTH
    rings = [[bm.verts.new(W(side, yy, s_)) for yy, s_ in per]]
    rings.append([bm.verts.new(surf(((yy - yw) + A0 * math.cos(t)) / 2, ((s_ - SC) + B0 * math.sin(t)) / 2)) for (yy, s_), t in zip(per, th)])
    rings.append([bm.verts.new(surf(A0 * math.cos(t), B0 * math.sin(t))) for t in th])
    for a, b, f in REVEAL:
        rings.append([bm.verts.new(surf(a * math.cos(t), b * math.sin(t)).lerp(plane(a * math.cos(t), b * math.sin(t)), f)) for t in th])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            f = bm.faces.new([r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]]); f.material_index = 0
    c = bm.verts.new(plane(0, 0))
    for i in range(n):
        f = bm.faces.new([c, rings[-1][i], rings[-1][(i + 1) % n]]); f.material_index = 2
    ref = Pc - no * .3
    face_to(bm, lambda c_: ref)
    WIN.append((side, yw, Pc + no * DEPTH, -no))

SHELLM = ['shell', 'carpet', 'em_window']
shell = bmesh.new()
for side in (1, -1):
    sb = bmesh.new()
    panel(sb, side, ALLY, S_LO, 0); panel(sb, side, ALLY, S_HI, 0)
    for ys, k in segs:
        if k is None: panel(sb, side, ys, S_MID, 0)
    face_to(sb, lambda c: (0, c.y, .95)); merge(shell, sb)
    for ys, k in segs:
        if k is not None:
            wb = bmesh.new(); window(wb, side, WIN_Y[k], ys, S_MID); merge(shell, wb)
cb = bmesh.new(); CXS = lin(-CW, CW, .075)
grid(cb, lambda u, v: Vector((CXS[round(u * (len(CXS) - 1))], ALLY[round(v * (len(ALLY) - 1))], CZ)), len(CXS) - 1, len(ALLY) - 1, 0)
face_to(cb, lambda c: (c.x, c.y, 0)); merge(shell, cb)
fb = bmesh.new(); quad(fb, [(-FW, YA, 0), (FW, YA, 0), (FW, YF, 0), (-FW, YF, 0)], 1); slice_bm(fb, (.07, .07, 0))
face_to(fb, lambda c: (c.x, c.y, 1)); merge(shell, fb)
shell_ob = to_object('shell', shell, SHELLM)

# ---------------------------------------------------------------- bulkheads, side ledges
BULKM = ['wood', 'metal', 'em_exit']
bulk = bmesh.new()
OUTLINE = [prof(s) for s in S_ALL]; OUTLINE = OUTLINE + [(-x, z) for x, z in OUTLINE[::-1]]
DOOR_W, DOOR_H, DOOR_IN = .30, 1.85, .028
for yb, door in ((YA, False), (YF, True)):
    b = bmesh.new(); b.faces.new([b.verts.new((x, yb, z)) for x, z in OUTLINE])
    if door:
        for co, no in (((-DOOR_W, 0, 0), (1, 0, 0)), ((DOOR_W, 0, 0), (1, 0, 0)), ((0, 0, DOOR_H), (0, 0, 1))):
            bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], dist=1e-5, plane_co=co, plane_no=no, clear_inner=False, clear_outer=False)
    slice_bm(b, (.12, 0, .12))
    if door:
        inside = lambda c: abs(c.x) < DOOR_W and c.z < DOOR_H
        bmesh.ops.delete(b, geom=[f for f in b.faces if inside(f.calc_center_median())], context='FACES')
        d = bmesh.new()
        quad(d, [(-DOOR_W, yb + DOOR_IN, 0), (DOOR_W, yb + DOOR_IN, 0), (DOOR_W, yb + DOOR_IN, DOOR_H), (-DOOR_W, yb + DOOR_IN, DOOR_H)], 0)
        for sx in (-1, 1): quad(d, [(sx * DOOR_W, yb, 0), (sx * DOOR_W, yb + DOOR_IN, 0), (sx * DOOR_W, yb + DOOR_IN, DOOR_H), (sx * DOOR_W, yb, DOOR_H)], 1)
        quad(d, [(-DOOR_W, yb, DOOR_H), (DOOR_W, yb, DOOR_H), (DOOR_W, yb + DOOR_IN, DOOR_H), (-DOOR_W, yb + DOOR_IN, DOOR_H)], 1)
        slice_bm(d, (.12, 0, .12)); merge(b, d)
    face_to(b, lambda c: (0, 0, 1.0)); merge(bulk, b)
# door handle, a slim plate and lever; and the exit sign above the door
box(bulk, (.205, YF + DOOR_IN - .006, .97), (.255, YF + DOOR_IN, 1.09), 1)
cyl(bulk, (.23, YF + DOOR_IN - .022, 1.03), (.13, YF + DOOR_IN - .022, 1.03), .008, 1, seg=8)
cyl(bulk, (.23, YF + DOOR_IN - .024, 1.03), (.23, YF + DOOR_IN, 1.03), .011, 1, seg=8)
box(bulk, (-.10, YF - .018, 1.885), (.10, YF, 1.95), 2)
light((0, YF - .15, 1.9), (.2, 1.0, .45), 1.2, .05, layer='A')
bulb((0, YF - .02, 1.917), (.5, 3.2, 1.2), .05, k='exit', d=(0, -1, 0), layer='A')
# a slim metal inlay across the aft bulkhead at ledge height
box(bulk, (-wall_x(.68) + .01, YA, .676), (wall_x(.68) - .01, YA + .004, .684), 1)

def ledge(bm, side, y0, y1):
    """The dark wood side rail between the seats and the windows."""
    zb, zt, xi = .55, .68, .95
    pf = [(wall_x(zb) - .003, zb), (1.05, zb), (xi + .012, zb), (xi + .003, zb + .003), (xi, zb + .012), (xi, zt - .012), (xi + .003, zt - .003), (xi + .012, zt),
          (1.05, zt), (wall_x(zt) - .003, zt)]
    ys = lin(y0, y1, .15); nu, nv = len(pf) - 1, len(ys) - 1
    lb = bmesh.new()
    grid(lb, lambda u, v: Vector((side * pf[round(u * nu)][0], ys[round(v * nv)], pf[round(u * nu)][1])), nu, nv, 0)
    face_to(lb, lambda c: (side * 1.06, c.y, .615), away=True); merge(bm, lb)
ledge(bulk, -1, YA, YF); ledge(bulk, 1, CRED['y1'], YF); ledge(bulk, 1, YA, CRED['y0'])
def trim(bm, side, z0, z1, proud=.005):
    """A slim metal line along the wall, just above the windows."""
    pf = []
    for z_, k in ((z0, -.001), (z0, proud), (z1, proud), (z1, -.001)):
        s_ = s_at_z(z_); x, z = prof(s_); nx_, nz_ = prof_n(s_); pf.append((x - nx_ * k, z - nz_ * k))
    ys = lin(YA, YF, .15); nu, nv = len(pf) - 1, len(ys) - 1
    lb = bmesh.new()
    grid(lb, lambda u, v: Vector((side * pf[round(u * nu)][0], ys[round(v * nv)], pf[round(u * nu)][1])), nu, nv, 1)
    xm, zm = prof(s_at_z((z0 + z1) / 2)); nx_, nz_ = prof_n(s_at_z((z0 + z1) / 2))
    face_to(lb, lambda c: (side * (xm + nx_ * .02), c.y, zm + nz_ * .02), away=True); merge(bm, lb)
for side in (1, -1): trim(bulk, side, 1.432, 1.444)
bulk_ob = to_object('bulk', bulk, BULKM)

# ---------------------------------------------------------------- seats: cream leather executive chairs
SEATM = ['leather', 'metal']
def pillow(bm, t, front, back=None):
    for v in bm.verts:
        if v.co.y > t - 1e-5: v.co.y += front(v.co.x, v.co.z)
        elif back and v.co.y < 1e-5: v.co.y -= back(v.co.x, v.co.z)
def edge_fall(x, z, w, h, m, px=4, pz=4):
    u = min(1, abs(x) / (w / 2 - m)); v = min(1, abs(z / h * 2 - 1) / (1 - 2 * m / h))
    return (1 - u ** px) * (1 - v ** pz)
OFF = .08                                      # the seat is modelled around its hip point; this centres its footprint
seat = bmesh.new()
BWD, BH, BT = .54, .77, .13                    # back: channelled front, smooth domed rear
b = slab(BWD, BH, BT, .10, .035, soft=.045, both=True)
pillow(b, BT, lambda x, z: edge_fall(x, z, BWD, BH, .045, 4, 6) * (.016 + .02 * abs(math.sin(math.pi * z / .14)) ** .7),
       lambda x, z: edge_fall(x, z, BWD, BH, .045) * .028)
append(seat, b, T((0, -.33, .24)) @ RX(11), 0); b.free()
HW_, HH, HT = .36, .22, .10                    # headrest
b = slab(HW_, HH, HT, .08, .045, soft=.04, both=True)
pillow(b, HT, lambda x, z: edge_fall(x, z, HW_, HH, .04, 3, 3) * .022, lambda x, z: edge_fall(x, z, HW_, HH, .04) * .01)
append(seat, b, T((0, -.415, .935)) @ RX(7), 0); b.free()
CWD, CD, CT_ = .42, .50, .20                   # seat cushion, channels running across
b = slab(CWD, CD, CT_, .05, .03125, soft=.045); slice_bm(b, (0, .06, 0))
pillow(b, CT_, lambda x, z: edge_fall(x, z, CWD, CD, .045) * (.012 + .016 * abs(math.sin(math.pi * z / .125)) ** .7))
append(seat, b, T((0, .30, .24)) @ UP, 0); b.free()
for sx in (-1, 1):
    b = slab(.10, .50, .36, .035, .07, soft=.02); slice_bm(b, (0, .06, 0)); append(seat, b, T((sx * .255, .28, .21)) @ UP, 0); b.free()          # arm body
    b = slab(.105, .42, .06, .045, .035, soft=.03)                                                                       # arm pad
    pillow(b, .06, lambda x, z: edge_fall(x, z, .105, .42, .03, 2, 4) * .008)
    append(seat, b, T((sx * .2525, .26, .565)) @ UP, 0); b.free()
b = slab(.46, .46, .23, .07, .12, soft=0); slice_bm(b, (0, .06, 0)); append(seat, b, T((0, .22, .02)) @ UP, 0); b.free()                           # plinth
b = slab(.50, .50, .022, .085, .25, soft=.006); append(seat, b, T((0, .24, 0)) @ UP, 1); b.free()                        # metal base plate
seat_me = to_mesh(seat, 'seat'); log('one seat', len(seat.verts), 'verts'); seat.free()
seats = bmesh.new()
for sx, sy, d in SEATS:
    append_mesh(seats, seat_me, T((sx, sy, 0)) @ RZ(0 if d > 0 else 180) @ T((0, OFF, 0)))
seats_ob = to_object('seats', seats, SEATM)

# ---------------------------------------------------------------- furniture: credenza, table, and what stands on them
FURNM = ['wood', 'metal', 'cloth', 'glass', 'flower_a', 'flower_b', 'stem']
furn = bmesh.new()
cx0, cy0, cy1, ct = CRED['x0'], CRED['y0'], CRED['y1'], CRED['top']
c = bmesh.new()
quad(c, [(cx0, cy0, .08), (cx0, cy1, .08), (cx0, cy1, ct - .02), (cx0, cy0, ct - .02)], 0)                               # front
quad(c, [(cx0, cy0, ct), (wall_x(ct) - .003, cy0, ct), (wall_x(ct) - .003, cy1, ct), (cx0, cy1, ct)], 0)                 # top
quad(c, [(cx0 + .05, cy0, 0), (cx0 + .05, cy1, 0), (cx0 + .05, cy1, .08), (cx0 + .05, cy0, .08)], 0)                     # toe kick
quad(c, [(cx0, cy0, .08), (cx0 + .05, cy0, .08), (cx0 + .05, cy1, .08), (cx0, cy1, .08)], 0)
for ye in (cy0, cy1):                                                                                                    # ends, cut to the wall curve
    c.faces.new([c.verts.new(p) for p in [(cx0, ye, .08)] + [(wall_x(z) - .003, ye, z) for z in (.08, .2, .32, .44, .56, .68, ct - .02)] + [(cx0, ye, ct - .02)]])
    quad(c, [(cx0 + .05, ye, 0), (wall_x(0) - .003, ye, 0), (wall_x(.08) - .003, ye, .08), (cx0 + .05, ye, .08)], 0)
face_to(c, lambda p: (.97, min(max(p.y, cy0 + .1), cy1 - .1), .42), away=True)
e = .006                                                                                                                 # slim metal edge round the top
box(c, (cx0 - e, cy0 - e, ct - .022), (cx0 + e, cy1 + e, ct + .002), 1)
for ye in (cy0, cy1): box(c, (cx0 + e, ye - e, ct - .022), (wall_x(ct - .022) - .004, ye + e, ct + .002), 1)
for yi in (cy0 + .75, cy0 + 1.5, cy0 + 2.25): box(c, (cx0 - .0015, yi - .0025, .09), (cx0 + .001, yi + .0025, ct - .023), 1)   # inlay lines between the doors
slice_bm(c, (.12, .15, .12)); merge(furn, c)
for k in range(4):                                                                                                       # bar handles
    yc = cy0 + .375 + .75 * k
    cyl(furn, (cx0 - .016, yc - .08, .66), (cx0 - .016, yc + .08, .66), .006, 1, seg=8)
    for dy in (-.06, .06): box(furn, (cx0 - .016, yc + dy - .004, .656), (cx0, yc + dy + .004, .664), 1)

# table: walnut top on a metal pedestal, under a white cloth that hangs a few centimetres over the edge
tx, ty, tw, tl, tt = TAB['x'], TAB['y'], TAB['w'], TAB['l'], TAB['top']
b = slab(tw, tl, .03, .03, .15, soft=.008, both=True); append(furn, b, T((tx, ty + tl / 2, tt - .03)) @ UP, 0); b.free()
CLW, CLL, CLT = tw + .07, tl + .07, .042
b = slab(CLW, CLL, CLT, .035, .035, open_back=True, soft=.012)
for v in b.verts:                                                                                                        # let the skirt ripple a little
    if v.co.y < CLT * .6:
        dx, dz = v.co.x, v.co.z - CLL / 2; a = math.atan2(dz, dx); r = Vector((dx, 0, dz)).normalized()
        v.co += r * .006 * (1 - v.co.y / CLT) * (.6 + .4 * math.sin(a * 12))
append(furn, b, T((tx, ty + CLL / 2, tt - CLT + .006)) @ UP, 2); b.free()
b = bmesh.new(); cyl(b, (tx, ty, .016), (tx, ty, tt - .03), .032, 1, seg=12, caps=False); slice_bm(b, (0, 0, .1)); merge(furn, b)
cyl(furn, (tx, ty, 0), (tx, ty, .014), .16, 1, seg=20)

def lathe(bm, c, pr, mi, seg=16):
    n = len(pr) - 1; lb = bmesh.new()
    grid(lb, lambda u, v: Vector((c[0] + pr[round(v * n)][0] * math.cos(2 * math.pi * u), c[1] + pr[round(v * n)][0] * math.sin(2 * math.pi * u), c[2] + pr[round(v * n)][1])), seg, n, mi)
    face_to(lb, lambda p: (c[0], c[1], p.z), away=True); merge(bm, lb)
def blob(bm, c, r, mi, squash=.85):
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=T(c) @ Matrix.Diagonal((1, 1, squash, 1)))
    for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = mi
# vase with a small bunch of flowers, between two windows so it does not shade a sun patch
vx, vy = .93, -2.3
VASE = [(.036, 0), (.046, .008), (.056, .025), (.063, .05), (.066, .08), (.064, .105), (.057, .13), (.047, .155), (.038, .178), (.033, .198), (.032, .215), (.035, .232), (.041, .245), (.044, .25)]
lathe(furn, (vx, vy, ct + .001), VASE, 3, seg=24)
disc(furn, (vx, vy, ct + .226), .031, (0, 0, 1), 6, 12)
for i in range(12):
    a = i * 2.4 + .3; sp = .03 + .065 * random.random(); hgt = .11 + .13 * random.random()
    tip = (vx + sp * math.cos(a) * .8 - .01, vy + sp * math.sin(a) * 1.2, ct + .24 + hgt)
    st = [Vector((vx, vy, ct + .2)).lerp(Vector(tip), f) for f in (0, .35, .7, 1)]              # in pieces, so the stem has vertices in open air
    for p0, p1 in zip(st, st[1:]): cyl(furn, p0, p1, .0035, 6, seg=5, caps=False)
    blob(furn, tip, .03 + .016 * random.random(), 4 if i % 3 else 5)
    if i % 2 == 0: blob(furn, (tip[0] * .5 + vx * .5 + .02 * math.sin(a * 3), tip[1] * .5 + vy * .5 + .02 * math.cos(a * 2), ct + .245 + hgt * .45), .022, 6, .5)
# tray with two tumblers
trx, try_ = .90, -1.15
b = slab(.26, .40, .014, .04, .2, soft=.005); append(furn, b, T((trx, try_ + .20, ct + .002)) @ UP, 1); b.free()
for dy in (-.07, .07): cyl(furn, (trx, try_ + dy, ct + .018), (trx, try_ + dy, ct + .106), .032, 3, seg=14)
furn_ob = to_object('furn', furn, FURNM)

# ---------------------------------------------------------------- lamps
LAMPM = ['em_strip', 'em_read', 'metal']
lamps = bmesh.new()
STRIP_C, READ_C = (8.0, 6.4, 4.5), (9.0, 7.4, 5.2)
for side in (1, -1):                           # the two LED lines where the ceiling panel meets the wall
    x0, x1 = sorted((side * CW, side * (CW + .022)))
    box(lamps, (x0, YA + .005, 1.967), (x1, YF - .005, 1.9793), 0)
    strip((side * (CW + .011), YA + .02, 1.972), (side * (CW + .011), YF - .02, 1.972), STRIP_C, r=.011, layer='A')
    for yl in lin(YA + .13, YF - .13, .26):    # small spots along each line, washing the far side of the cabin (close together: no scallops, even light on heads)
        light((side * (CW - .01), yl, 1.945), (1.0, .80, .58), 2.4, .04, spot=130, aim=(-side * .55, yl, .7), blend=.8, layer='A')
def ceil_at_x(x):
    a = math.acos((x - CW) / (WMAX - CW)); return ZMAX + (CZ - ZMAX) * math.sin(a)
for sx, sy, d in SEATS:                        # a reading light above each seat
    side = 1 if sx > 0 else -1; s_ = s_at_z(ceil_at_x(abs(sx))); nxo, nzo = prof_n(s_)
    no = Vector((side * nxo, 0, nzo)); yl = sy + d * (OFF + .05); p = W(side, yl, s_)
    disc(lamps, p - no * .003, .043, -no, 2, 14); disc(lamps, p - no * .005, .028, -no, 1, 12)
    light(p - no * .03, (1.0, .84, .62), 80.0, .02, spot=46, aim=(sx, yl, .45), blend=.6, layer='A')
    bulb(p - no * .006, READ_C, .028, k='read', d=tuple(-no), layer='A')
for sx, sy, d in SEATS:                        # a metal cup holder ring in the ledge beside each seat
    side = 1 if sx > 0 else -1
    disc(lamps, (side * 1.055, sy + d * .12, .6808), .042, (0, 0, 1), 2, 16)
lamps_ob = to_object('lamps', lamps, LAMPM)

# daylight: every pane glows; a few get a sun spot that lands on the far upper wall and ceiling
for side, yw, pc, nin in WIN:
    bulb(pc + nin * .004, (7.4, 7.7, 8.0), .20, k='window', d=tuple(nin), layer='B')
SUN_DIR = Vector((-2.0, .45, .60)).normalized()
for yw, lift in ((-2.875, 0.0), (-1.725, .10), (-.575, -.04), (.575, .14), (2.875, .04)):
    pc = next(w[2] for w in WIN if w[0] > 0 and abs(w[1] - yw) < 1e-6); nin = next(w[3] for w in WIN if w[0] > 0)
    loc = pc + nin * .20
    light(loc, (1.0, .90, .74), 300.0, .05, spot=15, aim=loc + (SUN_DIR + Vector((0, 0, lift))) * 2, blend=.6, layer='B')
for o in LIGHTS: o.visible_camera = False

STATIC = [shell_ob, bulk_ob, seats_ob, furn_ob, lamps_ob]
log('total verts', sum(len(o.data.vertices) for o in STATIC))

# ---------------------------------------------------------------- probes, page materials, meta
PY = [round(-4.6 + 9.2 * i / 9, 3) for i in range(10)]
probes = make_probes([-.25, .25], PY, [.3, 1.1, 1.75])

mats = dict(
    leather=dict(tex='tex-leather.jpg', tile=2.0, desat=0.0, target=list(COLS['leather']), sheen=.25, gloss=.2),
    shell=dict(tex='tex-leather.jpg', tile=2.0, desat=1.0, target=list(COLS['shell']), sheen=.2, gloss=.12),
    wood=dict(tex='tex-wood.jpg', tile=.83, desat=.3, target=list(COLS['wood']), gloss=.5, env=.25),
    carpet=dict(tex='tex-fabric.jpg', tile=2.5, desat=1.0, target=list(COLS['carpet']), sheen=.3, gloss=0),
    cloth=dict(tex='tex-fabric.jpg', tile=2.5, desat=1.0, target=list(COLS['cloth']), sheen=.15, gloss=.05),
    metal=dict(target=list(COLS['metal']), gloss=.9, env=.6),
    glass=dict(target=list(COLS['glass']), gloss=1, env=.7),
    flower_a=dict(target=list(COLS['flower_a']), sheen=.3), flower_b=dict(target=list(COLS['flower_b']), sheen=.3), stem=dict(target=list(COLS['stem'])),
    em_window=dict(emit=[7.4, 7.7, 8.0], rad=.18, layer='B'),
    em_strip=dict(emit=list(STRIP_C), rad=.011, layer='A'),
    em_read=dict(emit=list(READ_C), rad=.028, layer='A'),
    em_exit=dict(emit=[.5, 3.2, 1.2], rad=.04, layer='A'),
)
solids = []
for sx, sy, d in SEATS:
    y0, y1 = (sy - .42, sy + .38) if d > 0 else (sy - .38, sy + .42)
    solids.append(dict(x0=round(sx - .31, 3), z0=round(-y1, 3), x1=round(sx + .31, 3), z1=round(-y0, 3), h=1.17, label='seat'))
solids.append(dict(x0=-.95, z0=round(-(ty + CLL / 2), 3), x1=round(tx + CLW / 2 + .01, 3), z1=round(-(ty - CLL / 2), 3), h=.73, label='table'))
solids.append(dict(x0=cx0 - .01, z0=-cy1, x1=.95, z1=-cy0, h=.78, label='credenza'))
meta = dict(
    name='Private jet',
    bounds=dict(x0=-.95, x1=.95, z0=-5.0, z1=5.0),
    ceil=1.9,
    solids=solids,
    lines=[],
    labels=[dict(x=0, z=-5.3, text='COCKPIT'), dict(x=0, z=5.3, text='AFT')],
    zones=[dict(x0=-.95, z0=-5.0, x1=.95, z1=-3.9, text='in the aisle near the cockpit door'),
           dict(x0=-.95, z0=-3.9, x1=.95, z1=-2.9, text='in the aisle between the front pair of seats'),
           dict(x0=-.95, z0=-2.9, x1=.95, z1=-1.9, text='in the aisle beside the table'),
           dict(x0=-.95, z0=-1.9, x1=.95, z1=-.9, text='in the aisle between the second pair of seats'),
           dict(x0=-.95, z0=-.9, x1=.95, z1=.4, text='in the aisle in the middle of the cabin'),
           dict(x0=-.95, z0=.4, x1=.95, z1=3.4, text='in the aisle by the credenza'),
           dict(x0=-.95, z0=3.4, x1=.95, z1=5.0, text='at the back of the cabin')],
    fallback='in the aisle of the cabin',
    set_text='The cabin of a large private jet: cream leather executive seats along a carpeted aisle, dark walnut bulkheads and credenza, '
             'a table under a white cloth, and soft daylight through a row of oval windows.',
    turn=True,
)

SHOTS = {'a': ((0.0, -4.75, 1.6), (0.0, 5.2, 1.0), 18),          # standing at the aft end, looking forward
         'b': ((.58, 3.0, 1.12), (-1.0, 2.1, .74), 20),          # seated, across the table
         'c': ((0.0, 4.85, 1.55), (0.0, -5.2, .9), 18),          # from the forward door, looking aft
         'd': ((-.6, .35, 1.45), (1.0, -2.2, .65), 20)}          # the credenza
DETAIL = {'seat': ((.25, .1, 1.0), (-.62, -1.15, .62), 28), 'rear': ((.2, -2.2, 1.25), (-.62, -1.25, .7), 28),
          'win': ((.1, -.2, 1.2), (-1.2, -.7, 1.1), 22), 'ceil': ((0, 0, 1.0), (.75, 1.6, 1.98), 20), 'low': ((0, -2.2, .3), (0, 3, .95), 18),
          'under': ((.25, 1.3, .32), (-.8, 2.6, .75), 18), 'door': ((.2, 3.6, 1.5), (0, 5.2, 1.2), 22), 'vase': ((.25, -1.7, 1.25), (.93, -2.25, .98), 40)}
def render(shots, tag, which):
    """Like setlib's preview(), but for one light layer or for close-ups."""
    setup_cycles(); set_layer(which, look=True); probes.hide_render = True
    scene.render.resolution_x, scene.render.resolution_y = 1100, 520
    scene.cycles.use_denoising = True; scene.view_settings.exposure = EXPOSURE
    cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); COL.objects.link(cam); scene.camera = cam
    for k, (loc, tgt, lens) in shots.items():
        cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cd.lens = lens; cd.sensor_width = 36
        scene.render.filepath = os.path.join(OUT, 'preview-%s-%s.png' % (tag, k))
        bpy.ops.render.render(write_still=True); log('rendered', tag, k)

if MODE == 'preview':
    preview(SHOTS, 'jet', probes)
elif MODE in ('previewA', 'previewB'):
    render(SHOTS, 'jet-' + MODE[-1], MODE[-1])
elif MODE == 'detail':
    render(DETAIL, 'jet-x', 'AB')
elif MODE not in ('bake', 'bakeview'):
    raise SystemExit('unknown mode %r: use preview, previewA, previewB, detail, bake or bakeview' % MODE)
else:
    h = bake_export('jet', STATIC, probes, mats, meta)
    log('probes', h['probes']['xs'], h['probes']['ys'], h['probes']['zs'])
    if MODE == 'bakeview':
        # show the baked vertex light the way the page will blend it: colour x (A + B), no path tracing
        for o in STATIC:
            for L in 'AB':
                c = SL._smooth(o, SL._read(o, L)); o.data.color_attributes[L].data.foreach_set('color', np.concatenate([c, np.ones((len(c), 1), np.float32)], axis=1).ravel())
        def show(ka, kb):
            for name, m in MATS.items():
                nt = m.node_tree
                for n in list(nt.nodes): nt.nodes.remove(n)
                out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
                # single-sided like the page: a face seen from behind is see-through
                ge = nt.nodes.new('ShaderNodeNewGeometry'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
                nt.links.new(ge.outputs['Backfacing'], mx.inputs[0]); nt.links.new(em.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
                if name in EMITS:
                    em.inputs['Color'].default_value = (*mats[name]['emit'], 1); em.inputs['Strength'].default_value = ka if EMITS[name]['layer'] == 'A' else kb
                    continue
                va = nt.nodes.new('ShaderNodeAttribute'); va.attribute_name = 'A'; vb = nt.nodes.new('ShaderNodeAttribute'); vb.attribute_name = 'B'
                sa = nt.nodes.new('ShaderNodeVectorMath'); sa.operation = 'SCALE'; sa.inputs['Scale'].default_value = ka; nt.links.new(va.outputs['Color'], sa.inputs[0])
                sb_ = nt.nodes.new('ShaderNodeVectorMath'); sb_.operation = 'SCALE'; sb_.inputs['Scale'].default_value = kb; nt.links.new(vb.outputs['Color'], sb_.inputs[0])
                ad = nt.nodes.new('ShaderNodeVectorMath'); ad.operation = 'ADD'; nt.links.new(sa.outputs[0], ad.inputs[0]); nt.links.new(sb_.outputs[0], ad.inputs[1])
                mu = nt.nodes.new('ShaderNodeVectorMath'); mu.operation = 'MULTIPLY'; nt.links.new(ad.outputs[0], mu.inputs[0]); mu.inputs[1].default_value = COLS.get(name, (.5, .5, .5))
                nt.links.new(mu.outputs[0], em.inputs['Color'])
        for o in LIGHTS: o.hide_render = True
        scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
        scene.cycles.samples = 12; scene.cycles.use_denoising = False; probes.hide_render = True; scene.cycles.transparent_max_bounces = 16
        scene.render.resolution_x, scene.render.resolution_y = 1100, 520; scene.view_settings.exposure = EXPOSURE
        cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); COL.objects.link(cam); scene.camera = cam
        for tag, ka, kb in (('bkA', 1, 0), ('bkB', 0, 1), ('bkAB', .6, 1)):
            show(ka, kb)
            for k, (loc, tgt, lens) in {**SHOTS, **(DETAIL if tag == 'bkAB' else {})}.items():
                cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cd.lens = lens; cd.sensor_width = 36
                scene.render.filepath = os.path.join(OUT, 'preview-jet-%s-%s.png' % (tag, k)); bpy.ops.render.render(write_still=True)
            log('rendered', tag)
