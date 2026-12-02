# Open Story

Block a film shot from above, step in, see it through the lens, copy the prompt.

![The stage from above, and three frames through the lens](media/open-story.jpg)

Open Story is a film set in a browser tab. You place people, props and the camera on a map of the location, then step into the scene and look through the lens. Focal length, aperture, camera height, tripod or shoulder, the move and the light all change the picture as you change them. When the frame is right, the page writes the shot as a prompt you can paste into a video model.

**Try it:** https://sirlifehacker.github.io/open-story/ (no account, nothing to install)

It does not generate video. It is the part before you generate: finding the shot.

## What you can do

- Work in four places: a cinema hall, a private jet, a car park with a 1960s coupe at golden hour, and a flower field.
- Drag up to four people, three props and eight cameras around the stage. Sit people down or stand them up.
- Step in and drag to look around. Tap anything to focus on it.
- Use the five tools in the dock: **Look** (camera, lens set and era), **Lens** (focal length, aperture, focus), **Frame** (shot size, frame shape, angle, lens height), **Move** (tripod or shoulder, camera moves, how it is operated) and **Light** (the presets of each place).
- Press **Prompt** to read or copy the shot: place, light, frame, move, focus, iris, camera.

## What it is not, yet

- **The prompts have not been tested on a video model.** They describe the frame you see. Whether a given model reproduces that frame is not something this project has measured.
- People are photographs on flat cards, five views each, with two poses: standing and sitting upright. Close up and from odd angles you can tell.
- Light is baked into each set when it is built. You choose between presets; you cannot move a lamp.
- The car holds up at a few metres, not in a sharp close-up. Nobody can sit in it.
- Camera and lens figures (sensor sizes, stops, focal sets) were written from memory and not checked against the makers' sheets. Camera and lens names belong to their makers and are used only to describe a look.
- The whole page is about 19 MB. Each location loads when you open it.

## Run it on your own machine

```bash
python3 -m http.server 8000 --directory docs
```

Then open http://localhost:8000. The page needs a network connection for three.js and its fonts. Opening `docs/index.html` straight from disk will not work: browsers block the textures.

## Have your coding agent extend it

You do not need to know the code. Clone the repository, open the folder in Claude Code, Codex, Cursor or whichever agent you use, and paste a prompt from [`PROMPTS.md`](PROMPTS.md):

- add your own character, from a description or from pictures you already have
- add a pose: leaning, talking, walking
- add a location
- build the bigger pieces: characters added inside the page, more than two people, your own props, reference video

[`AGENTS.md`](AGENTS.md) tells the agent how the project is laid out, how to build and check it, and what it must ask you first (anything that costs money). The prompts are starting points written from the code; they have not each been run from start to finish.

## Change it

Nothing here needs a build system. The page is plain JavaScript joined into one file.

```bash
python3 tools/build.py        # src/ + assets/bake/ -> docs/
```

| Folder | What is in it |
| --- | --- |
| `src/` | The page. `app-core.js` (cast, locations, state, prompt wording), `engine.js` (the 3D view and the lens), `app-ui.js` (stage, dock, trays), `kit.js` (cameras, lenses, stocks) |
| `docs/` | The built page, served by GitHub Pages. Textures, skies and location thumbnails live here directly |
| `tools/` | `build.py` (builds the page), `pack.py` (turns character sheets into what the page draws), `generate.py` (makes sheets, textures and models on fal.ai, paid) |
| `sets/` | One Blender script per location, and the toolkit they share. See `sets/README.md` |
| `assets/` | `cast.json`, character sheets, baked sets, the car model, and every prompt that made them |

### Add your own character

A character is one picture: five photographs of the same person in a row, turning from front to back in 45 degree steps, on plain grey. The prompts that made Mara are in `assets/prompts/`; copy one and change the description.

```bash
pip install opencv-python numpy
python3 tools/generate.py sheetnew ava                           # five views, from assets/prompts/sheet-ava.txt
python3 tools/generate.py matte assets/sheets/sheet-ava.png      # background off
python3 tools/generate.py depth assets/sheets/sheet-ava.png      # depth map
```

Add them to `assets/cast.json` (the fields are explained at the top of `tools/pack.py`), then:

```bash
python3 tools/pack.py && python3 tools/build.py
```

`generate.py` runs on your own [fal.ai](https://fal.ai) key and **every call costs money**. When this was made a sheet was roughly 40 cents, and the cut-out and the depth map much less. Check fal's prices yourself. It also needs `ffmpeg`. You can also make the three pictures any other way; `pack.py` only needs `sheet-<name>-cut.png` and `sheet-<name>-depth.png`.

The first person in `cast.json` is the lead and the second plays opposite. The opening scenes in `src/app-core.js` are written for a woman in the lead and a man opposite her, so rewrite those lines when you change the cast.

**Only make a sheet of a real person if that person has agreed to it.**

### Add a pose

A pose is one more sheet of the same person. `generate.py pose` redraws someone from their own standing sheet, so the face and clothes stay the same. Sitting is wired in (`sit` in `cast.json`); a new kind of pose also needs a few lines in `src/` to say when it is used.

### Add a location

A location is one Blender script that models the place, path-traces its light once and writes it into the model. `sets/README.md` explains the toolkit and how to put the new place in the page. Needs Blender 5.

### Swap the car, or add a model

The car began as one generated reference photo (`assets/models/car-ref.jpg`) turned into a 3D model (`generate.py ref`, then `generate.py mesh`; the model cost $1.20 when this was made). `sets/build_lot.py` imports it, sorts its faces into paint, glass, chrome and tyres by colour, and rebuilds the wheels. The same route works for other objects.

## Where this is going

Things people will want that are not built yet, smallest first:

1. **Reference video.** Drop in a clip and see it beside or over the viewfinder, to match a frame by eye.
2. **Drop-in props.** Place any `.glb` model on the stage without a Blender bake.
3. **Character packs.** Load a character into the page by dragging in a folder, with no rebuild.
4. **Simpler environments.** A plain unbaked room as a quick way to start a location.
5. More poses (talking, leaning, walking), and sitting in the car.

If you build one of these, send it. See `CONTRIBUTING.md`.

## It started as a Claude artifact

Open Story was built as a [Claude](https://claude.ai) artifact and still runs as one. Inside Claude it has one extra button, which asks Claude to develop your scene line; everywhere else that button hides itself.

```bash
python3 tools/pack.py --out somewhere/else
python3 tools/build.py --artifact --out somewhere/else    # the page in the shape an artifact is published in
```

## Credit

- The idea of a layer of real camera, lens and aperture controls on top of a video model is from Higgsfield's write-up, [How We Built Cinema Studio](https://higgsfield.ai/blog/how-we-built-cinema-studio). This project is not connected to Higgsfield and uses none of its code or wording.
- Looking at a place from above and then flying into it follows a cinema seat-booking concept seen on godly.design. Its author is not known to us; if it is yours, say so and you will be credited here.
- [three.js](https://threejs.org) draws it. [Blender](https://www.blender.org) built and lit the sets. The cast, textures and skies were generated with GPT Image 2, cut out with BiRefNet and given depth with Depth Anything V2; the car's base model came from Meshy. All of those ran on fal.ai.

Made by [@sirlifehacker](https://x.com/sirlifehacker).

## Licence

The code, sets, textures and models are under the MIT licence (`LICENSE`). The characters are not: see `ASSETS.md`.
