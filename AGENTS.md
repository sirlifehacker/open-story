# For coding agents

You are working in Open Story: a static web page where someone blocks a film shot on a map, steps into a 3D set, looks through a lens and copies the shot as a prompt for a video model. There is no framework, no bundler and no server. Read this file before you change anything. Ready-made tasks are in `PROMPTS.md`; the person you work for will usually paste one of those.

## Commands

Run everything from the top of the repository.

| What | Command |
| --- | --- |
| Build the page | `python3 tools/build.py` (`src/` and `assets/bake/` into `docs/`) |
| Pack the cast | `python3 tools/pack.py` (`assets/cast.json` and `assets/sheets/` into `docs/`). Needs `pip install opencv-python numpy` |
| Open it | `python3 -m http.server 8000 --directory docs`, then http://localhost:8000 |
| Preview a set | `/Applications/Blender.app/Contents/MacOS/Blender --factory-startup -b -P sets/build_<id>.py -- assets/bake preview 48 <exposure>` |
| Bake a set | the same with `-- assets/bake bake 600` |
| Paid generation | `python3 tools/generate.py <kind> <name>`. Read rule 1 first |

The order is always: generate, pack, build. If the cast changed, pack before you build.

## Rules

1. **`tools/generate.py` spends the person's money on fal.ai with every call.** Before each call, show them the prompt, say what it makes and what fal charges for that model, and wait for a yes. One call per yes. Never loop it or retry it on your own. If fal refuses a request, report what it said; do not reword and resend.
2. **The fal key lives in `.env`.** Never print it, never copy it into another file, never commit it. `.env` is in `.gitignore`; keep it there.
3. **No real people without consent.** Make a character sheet of a real person only if the person you work for tells you that person agreed. Do not imitate a real person.
4. **No logos, badges, brand marks or number plates** on anything modelled or generated.
5. **It stays a static page.** No server, no sign-in, no analytics. Anything a visitor adds to the page stays in their browser.
6. **Do not edit `docs/index.html` or `docs/<set>.js` by hand.** `tools/build.py` writes them. Change `src/` and rebuild, and include the rebuilt `docs/` in the change. The textures, skies, location pictures and `film.jpg` in `docs/` are source files: those you edit in place.
7. **Mara, Don and the woman on the cinema screen are not open-licensed.** See `ASSETS.md`. Do not reuse them outside the tool.
8. **Say what you checked and what you did not.** Do not report a feature as working unless you opened the page and saw it.

## Map

| Path | What it is |
| --- | --- |
| `src/app-core.js` | Cast, locations (`LOCS`), seats (`SEATS`), saved state, camera maths, prompt wording (`buildSegs`) |
| `src/engine.js` | The 3D view on three.js r128: loading sets, drawing people and props, light, the lens passes |
| `src/app-ui.js` | The stage from above, the fly-in, the dock and its trays, menus, the frame loop |
| `src/kit.js` | Camera bodies, lens sets, film stocks, looks |
| `src/base.js`, `sound.js`, `rings.js` | Small helpers, click sounds, the lens rings |
| `src/head.html`, `body.html` | Title, fonts and styles; the markup |
| `tools/build.py` | Joins `src/` into one inline script and writes `docs/` |
| `tools/pack.py` | Turns character sheets into the atlases the page draws |
| `tools/generate.py` | Paid: sheets, cut-outs, depth maps, textures, skies, 3D models |
| `sets/` | One Blender script per location and the toolkit they share. `sets/README.md` is the manual |
| `assets/cast.json` | Who is in the page |
| `assets/sheets/`, `prompts/`, `bake/`, `models/` | Character sheets, the prompts that made everything, baked sets, the car |
| `docs/` | The built page, as GitHub Pages serves it |

## How a person gets into the page

1. **A sheet.** One picture: five full-body photographs of the same person in a row, turning from front to back in 45 degree steps, on plain grey. `assets/prompts/sheet-mara2.txt` (a woman) and `sheet-don.txt` (a man) are the prompts that made the current cast. `generate.py sheetnew <name>` makes one from `assets/prompts/sheet-<name>.txt`; `generate.py sheet <name> <image>` does the same with a reference picture.
2. **A cut-out and a depth map** of that sheet: `assets/sheets/sheet-<name>-cut.png` (RGBA) and `sheet-<name>-depth.png` (grey, nearer is brighter). `generate.py matte` and `generate.py depth` make them. Any other tool that produces the same two files will do.
3. **An entry in `assets/cast.json`.** The fields are explained at the top of `tools/pack.py`. Get `side` right: it says which way the profile view faces.
4. **`tools/pack.py`** writes `docs/<name>.jpg` (colour), `docs/<name>-a.png` (alpha in red, relief in green) and `docs/people.json`.
5. **`tools/build.py`** puts `people.json` into the page in place of `__PEOPLE__` at the top of `src/app-core.js`.

In the page a person is five flat cards, one per view; the engine picks the card nearest the camera's angle and relights it from the set.

## How a pose works

A pose is one more sheet of the same person. `generate.py pose <new sheet name> <their standing sheet name>` redraws them from their own sheet, so face and clothes stay the same; `assets/prompts/sheet-mara-sit.txt` is the prompt to copy. Then the same cut-out and depth steps.

Sitting is the only pose wired in, and it is the worked example:

- `cast.json`: a `sit` block inside the person (`sheet`, `height`, `side`, `flip`).
- `tools/pack.py`: packs the seated sheet differently from a standing one. The card is pinned at the spine instead of the picture's middle, and depth is stored in metres from the spine, so a seat hides and shows the right parts. A new upright pose (leaning, talking, walking) can be packed like a standing sheet.
- `src/app-core.js`: `metaOf` and the engine already look up `CAST[who][pose]`, so a pose named `lean` would draw from a `lean` block. `canSit`, `seatOf`, `sitDown` and `SEATS` are the sitting-only parts.
- `src/app-ui.js`: the "Sit down" and "Stand up" actions when a person is tapped, and how a seated person is dragged from seat to seat.
- Prompt wording: search for `pose==='sit'` and `sitText`.

Search all three `src` files for `.pose` before you start. The camera's position is also called a pose in `src/app-ui.js` (`poseOf`, `poseFor`); those are not about people.

## How a place works

A place is one Blender script that models the set, path-traces its light once and stores it in the vertices. Read `sets/README.md` from top to bottom before you write one: axes, the two light layers, vertex budgets, materials and `meta` are all there. Start from `sets/smoke.py`. Look at your own preview renders and improve the model before you bake.

Then the place needs an entry in `LOCS` in `src/app-core.js` (copy the `jet` entry), a picture for the picker at `docs/loc-<id>.jpg` (480 by 200), and seats in `SEATS` if people can sit there. `tools/build.py` picks up every baked set in `assets/bake/` on its own.

## How the prompt is written

`buildSegs` in `src/app-core.js` returns the parts of a shot's prompt in order: the person's own scene line, then place, light, frame, move, genre, focus, iris, camera body, glass, era, house style and frame shape. Each part is a plain sentence built from the current settings. The place sentence comes from the set's `set_text`, the light sentence from the location's light presets, and how a character is named from `desc` in `cast.json`.

The prompts have not been tested on a video model. If you change the wording to suit one, say which model you tried and what came back.

## Things that will trip you up

- **Two people.** The page uses the first two entries in `cast.json` (`LEAD` and `SECOND`). A third is ignored until someone builds a way to choose.
- **Opening scenes are written for this cast.** `defaults()` in each `LOCS` entry places people and writes the first scene lines. Rewrite them when the cast changes.
- **Saved state.** The page keeps the scene in `localStorage` under `opengate.v7`. If you change the shape of what is saved, raise the number, or old scenes will break the page. Clear it before you judge defaults.
- **three.js r128, loaded from a CDN as the global `THREE`.** No modules. Do not upgrade it as a side effect of another change.
- **Sets ship as text.** A static host serves web file types only, so each set is a `.js` file holding base64. The whole page is about 19 MB; watch what you add.
- **Opening `docs/index.html` from disk does not work.** Browsers block the textures. Serve the folder.
- **Dense code.** The source is written in long lines. Match the style of the file you are in and keep changes small.

## Check your work

Serve `docs/`, open the page and confirm:

- all four locations open, from the stage and through the lens;
- people can be dragged, sat down and stood up;
- the prompt still reads as plain sentences;
- it works at phone width (about 400 px);
- the browser console is clean.

If you cannot open a browser, say so plainly and tell the person what to look at.
