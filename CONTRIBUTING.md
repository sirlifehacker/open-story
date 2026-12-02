# Sending a change

1. Fork the repository and make a branch.
2. Change what you need in `src/`, `sets/`, `tools/` or `assets/`.
3. Run `python3 tools/build.py` and include the rebuilt `docs/` in your change, so the live page matches the source.
4. Open it locally (`python3 -m http.server 8000 --directory docs`) and check the things below.
5. Open a pull request. Say what it does and add a screenshot or a short clip.

Built it with a coding agent? Good; `PROMPTS.md` and `AGENTS.md` are there for that. Say so in the pull request, and say what you checked with your own eyes.

## Check before you send

- All four locations open, from the stage and through the lens.
- People can be dragged, sat down and stood up. The prompt still reads as plain sentences.
- It works at phone width.
- The browser console is clean.

## Ground rules

- **No real people without their say-so.** A character sheet of a real person needs that person's agreement. Characters that imitate a real person will not be merged.
- **No logos, badges or brand marks** on anything modelled, and no number plates.
- **No keys.** `.env` stays out of git. If you paste a key into an issue or a pull request by mistake, revoke it straight away.
- **It stays a static page.** No server, no sign-in, no tracking. Anything a visitor drops into the page stays in their browser.
- **Say what is tested and what is not.** If you add prompt wording for a video model, say which model you tried it on and what came back.
- Keep new sets light: see the vertex counts in `sets/README.md`.

## Good first things to build

The list in the README under "Where this is going". Reference video is the smallest.
