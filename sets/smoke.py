import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setlib import *
mat('floor', (.3, .3, .3)); mat('wall', (.5, .4, .3)); emitter('em_win', (1, 1, 1), 5, layer='B'); emitter('em_strip', (1, .7, .4), 20, layer='A')
bm = bmesh.new()
quad(bm, [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], 0)
quad(bm, [(-2, 2, 0), (2, 2, 0), (2, 2, 2.4), (-2, 2, 2.4)], 1)
quad(bm, [(-2, -2, 0), (-2, 2, 0), (-2, 2, 2.4), (-2, -2, 2.4)], 1)
slice_bm(bm, (.25, .25, .25))
box(bm, (-.5, 1.96, 1.0), (.5, 2.0, 1.8), 2)
box(bm, (-1.99, -1, 2.2), (-1.96, 1, 2.22), 3)
cyl(bm, (1, 0, 0), (1, 0, 1), .1, 1)
room = to_object('room', bm, ['floor', 'wall', 'em_win', 'em_strip'])
light((0, 0, 2.2), (1, .8, .6), 30, layer='A'); sun((.3, .5, -1), (1, .95, .9), 3); sky((.5, .7, 1), .3)
bulb((0, 0, 2.2), (4, 3, 2), .04); strip((-1.96, -1, 2.21), (-1.96, 1, 2.21), (7, 5, 3))
pr = make_probes([-1, 1], [-1, 1], [.3, 1.5])
if MODE == 'preview':
    preview({'a': ((1.5, -1.8, 1.5), (-.5, 1.5, 1), 24)}, 'smoke', pr)
else:
    h = bake_export('smoke', [room], pr, dict(floor=dict(target=[.3, .3, .3]), wall=dict(target=[.5, .4, .3]), em_win=dict(emit=[5, 5, 5], rad=.3, layer='B'), em_strip=dict(emit=[7, 5, 3], rad=.011, layer='A')), dict(name='Smoke', bounds=dict(x0=-2, x1=2, z0=-2, z1=2)))
    print('probes', h['probes']['xs'], h['probes']['ys'], h['probes']['zs'])
