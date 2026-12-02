# Prompts for your coding agent

You do not need to know the code to extend Open Story. Clone the repository, open the folder in Claude Code, Codex, Cursor or whichever agent you use, and paste one of the prompts below. Fill in the parts in `[BRACKETS]`.

Your agent reads `AGENTS.md` first. That file tells it how the project is laid out, how to build and check it, and what it must ask you before it does.

**Read this before you start:**

- These prompts were written from the code as starting points. They have not each been run from start to finish, so read what your agent proposes before you say yes.
- Making a character or a pose with `tools/generate.py` costs money on your own [fal.ai](https://fal.ai) account, roughly 40 cents a sheet when this was written. Your agent is told to show you the price and wait. Put your key in `.env` (copy `.env.example`).
- Only make a character of a real person if that person has agreed to it.

## Start here

```text
Read AGENTS.md and README.md in this repository. Start the page on my machine, open it, and give me a short tour of how it is put together: where the cast, the locations and the prompt wording live. Change nothing yet.
```

## Add your own character, from a description

Costs about three paid calls: the sheet, the cut-out and the depth map.

```text
Add a new character to Open Story, following AGENTS.md ("How a person gets into the page").

Who they are: [AGE, BUILD, HAIR, CLOTHES, SHOES, MOOD].
Name on the stage: [NAME]. They replace [MARA or DON].

Write assets/prompts/sheet-[name].txt by copying sheet-mara2.txt (a woman) or sheet-don.txt (a man) and changing only the description of the person. Show me the prompt and the price of each paid step before you run anything, and wait for my yes each time.

Then make the sheet, the cut-out and the depth map, add the entry to assets/cast.json, run pack and build, and open the page so I can look at them from the front, the side and behind. Rewrite the opening scene lines in src/app-core.js if they no longer fit this cast. Tell me what you checked and what you did not.
```

## Add a character from pictures you already have

No paid calls.

```text
I already have a character sheet: [PATH TO IMAGE]. It is five full-body views of one person in a single row, turning from front to back in 45 degree steps. Add them to Open Story as [NAME], replacing [MARA or DON], following AGENTS.md. Do not call tools/generate.py or any paid service.

The page needs two files from my sheet: a cut-out with a transparent background and a depth map. If my picture does not already have them, make them with free tools that run on this machine, tell me what you want to install first, and stop and tell me if you cannot. Then add the entry to assets/cast.json, run pack and build, and open the page so I can check the character from every side.
```

## Add a pose

One paid call for the new sheet, plus its cut-out and depth map.

```text
Add a new pose to Open Story for [NAME]: [LEANING AGAINST A WALL / MID-CONVERSATION WITH ONE HAND RAISED / WALKING]. Follow AGENTS.md ("How a pose works").

Sitting is the only pose wired in today; use it as the worked example. Make poses a general thing rather than a second special case: keep sitting working and keep saved scenes loading.

Write the sheet prompt by copying assets/prompts/sheet-mara-sit.txt and changing only the pose. Show me the prompt and the price before each paid step and wait for my yes.

When it is in: tapping the person on the stage should offer the new pose, and the prompt should describe it in a plain sentence. Build, open the page, and show me the pose from the front, the side and behind, at desktop and at phone width.
```

## Add a location

Needs Blender 5. No paid calls unless you want a new material photo.

```text
Add a new location to Open Story: [A DINER AT NIGHT / A ROOFTOP AT DUSK / A HOTEL CORRIDOR]. Read sets/README.md from top to bottom first, then AGENTS.md ("How a place works"). Blender is at [PATH TO BLENDER].

Start from sets/smoke.py and model the place with the helpers in sets/setlib.py. Render the previews, look at them yourself, and improve the model at least three times before you bake. Stay under about 100,000 vertices. Use the material photos the page already has; ask me before generating a new one, because that costs money.

Then bake it, add its entry to LOCS in src/app-core.js (copy the jet's): light presets with the sentence each adds to the prompt, where people start, three opening shots, and seats if it has any. Add the 480 by 200 picture for the location picker. Build, open the page, and check the place from the stage and through the lens under every light preset.
```

## Build the bigger pieces

These add abilities the page does not have yet. They are larger jobs; ask your agent for a plan first.

### Characters added inside the page

```text
Build a way to add a character inside the page, with no rebuild. Read AGENTS.md and tools/pack.py first, then show me a plan before you write code.

A visitor picks or drops in a five-view sheet with a transparent background, and a depth map if they have one. They give a name, a height and a short description for the prompt. The page packs the sheet in the browser the way tools/pack.py does, keeps it in the browser's own storage so it survives a reload, and lists the character in the Add menu beside the built-in cast. Nothing leaves the browser. With no depth map, use flat relief and say so on screen.

Keep the controls few and the words plain. Check: add a character, reload, remove them; all four locations; phone width; a clean console.
```

### More than two people

```text
The page only uses the first two people in assets/cast.json. Change it so every person in the cast can be chosen from the Add menu, with a small portrait for each. Keep the lead and the second as the defaults in the opening scenes, keep saved scenes loading, and check that the prompt names each person by their own description.
```

### Your own props

```text
Let a visitor place their own 3D model on the stage: drop in a .glb file, see it on the map and through the lens, drag and turn it, and name it so the prompt can mention it. It stays in their browser. Light it from the set's baked light as well as you can and tell me honestly how it compares with the built-in props. Show me a plan first.
```

### Reference video

```text
Let a visitor drop in a video clip and see it beside the viewfinder or over it at an opacity they choose, with play, pause and frame-step, so they can match a frame by eye. The clip stays in their browser. Show me a plan first.
```

## When it works

Send it back so everyone gets it. `CONTRIBUTING.md` says how.
