# Location scripts

Each location is a 3D set built in Blender by one Python script, `build_<id>.py`. The script models the place from primitives, bakes path-traced light into the vertices in two layers, and writes `assets/bake/<id>.bin`, which `tools/build.py` turns into a file the page loads. There are no texture UVs and no lightmaps: the page textures surfaces by world position and lights them from the baked vertex colours.

Read `setlib.py` first: it has every helper, with comments. `smoke.py` is the smallest complete script; start a new place by copying it. `build_jet.py` is a full interior and `build_lot.py` a full exterior with an imported model. `build_hall.py` is older than the toolkit and carries its own helpers; read it as a worked example of the modelling style (how seats are made from `slab()` pieces and stamped, how walls are sliced so baked light has vertices to live on).

## How to run

```
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_<id>.py -- assets/bake preview 48 <exposure>
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_<id>.py -- assets/bake bake 600
```

Run from the top of the repository. Written for Blender 5 on a Mac; on other systems change the path to Blender. `--factory-startup` keeps your own add-ons out of it. `preview` renders `assets/bake/preview-<id>-<key>.png` with both light layers on; open the pictures and judge them (they are in `.gitignore`). `bake` takes about a minute and writes `<id>.bin` and a readable `<id>.json`. Then run `python3 tools/build.py`.

## Axes and scale

Blender: X across, Y forward, Z up, metres, floor at Z = 0. The page: x = X, y = Z, z = -Y. Anything handed to the page in `meta` is in page coordinates (x, z); use `three(p)` for 3D points. People are photo cut-outs up to 1.9 m tall and 0.7 m wide who stand on the floor; the camera works from 0.3 m up.

Faces are drawn single-sided. A wall you stand inside must face inward. Check the previews from the inside.

## Light layers

- **A**: lamps someone could switch off: strips, practicals, signs, car lights, lit windows of distant buildings.
- **B**: the one big source of the place: daylight through windows, sun and sky outdoors.

The page mixes A and B live (day, dusk, night), so each must look right alone. Tag every `light()`, `sun()`, `sky()`, `emitter()`, `bulb()` and `strip()` with its layer.

Every lamp the lens could see gets three things: glowing geometry (an `emitter()` material), a real light near it for the bake (`light()`), and a `bulb()` or `strip()` record so the page can blur it properly. Bulb colours are linear radiance, about 2 to 10.

## Baked light lives on vertices

Light is stored per vertex and blended across triangles. So:

- Slice big flat faces with `slice_bm()`: about 0.12 to 0.2 m indoors, 0.35 m on open ground near the action, coarse far away.
- Split objects where light changes sharply; `to_object()` already splits edges sharper than 40 degrees.
- Watch the vertex count, which `to_object()` logs. The jet is about 57,000 vertices, the car park 93,000 and the hall 153,000; much heavier than that and the page is slow to open.

## `mats`: how the page draws each material

`bake_export(name, static, probes, mats, meta)` needs one entry per material name used in the model:

```python
mats = {
  'leather':  dict(tex='tex-leather.jpg', tile=2.0, desat=0.0, target=[.60, .54, .45], sheen=.25, gloss=.15),
  'wood':     dict(tex='tex-wood.jpg', tile=.83, desat=.3, target=[.05, .035, .028], gloss=.5, env=.3),
  'paint':    dict(target=[.006, .006, .008], gloss=1, env=.85),
  'em_strip': dict(emit=[7, 5.4, 3.6], rad=.011, layer='A'),
}
```

- `target`: the average linear RGB the surface ends up as. Use the same colour you gave `mat()` for the bake.
- `tex`: a photo texture, or leave it out for a flat colour. Available: `tex-fabric.jpg` (dense velvet-like fabric, 0.4 m across), `tex-carpet.jpg` (navy patterned carpet, 2 m), `tex-wall.jpg` (ribbed wool cloth, 1 m), `tex-wood.jpg` (walnut veneer, 1.2 m), `tex-leather.jpg` (cream leather, 0.5 m), `tex-asphalt.jpg` (asphalt, 2 m).
- `tile`: repeats per metre, 1 / (the photo's size in metres).
- `desat`: 0 keeps the photo's colour, 1 uses only its texture and takes the colour from `target`.
- `sheen`: fabric rim glow, 0 to 1.2. `gloss`: 0 dull to 1 shiny. `env`: 0 to 1 mirror reflection of the sky and surroundings (car paint, glass, chrome, lacquer).
- Lamp materials: `emit` = the radiance the lens sees (linear RGB), `rad` = half its width in metres, `layer`.

## `meta`: what the page needs to know about the place

```python
meta = dict(
  name='Private jet',
  bounds=dict(x0=-.95, x1=.95, z0=-5.0, z1=5.0),      # where people, props and the camera may be (page x, z)
  ceil=1.9,                                           # highest the camera may go
  solids=[dict(x0=.., z0=.., x1=.., z1=.., h=1.1, label='seat'), ...],   # footprints people cannot stand in; drawn on the map
  lines=[[x0, z0, x1, z1], ...],                      # thin lines to draw on the map (parking bays, an aisle edge)
  labels=[dict(x=0, z=-5.3, text='COCKPIT')],         # words on the map
  zones=[dict(x0=.., z0=.., x1=.., z1=.., text='in the aisle, by the forward door'), ...],   # first match wins; completes "She stands ..."
  fallback='in the cabin',
  set_text='One or two sentences describing the place for a video prompt.',
)
```

## Putting a new place in the page

1. Bake it: `assets/bake/<id>.bin` and `<id>.json`. `tools/build.py` picks up every set in that folder.
2. Give it an entry in `LOCS` in `src/app-core.js`. Copy the `jet` entry: its name and one-line blurb, `spec` (the file to load and the fog), `gain` (how bright the two light layers are), the light presets with the sentence each one adds to the prompt, and `defaults()` (who stands where and the opening shots).
3. Add a small picture for the location picker, `docs/loc-<id>.jpg` (480 by 200).
4. If people can sit there, add the seats to `SEATS` in `src/app-core.js`.

## House rules

- No brand names, logos or badges on anything you model, and no number plates.
- Look at your own previews and improve the model before baking. Three rounds at least.
- A material photo the page does not have yet goes in `docs/` as `tex-<name>.jpg`, 1024 by 1024.
