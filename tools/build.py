"""Builds the page from src/ into a folder a browser can open.

  python3 tools/build.py                  -> docs/index.html, docs/theatre.js, docs/jet.js, docs/lot.js
  python3 tools/build.py --out DIR        build somewhere else (an experiment, a cast you keep to yourself)
  python3 tools/build.py --artifact       leave off the document wrapper: the shape a Claude artifact is published in

Run tools/pack.py first if the cast changed: this script reads <out>/people.json, which pack.py writes.

The page is one inline script, joined in this order:
  src/base.js      small helpers
  src/kit.js       camera bodies, lens sets, film stocks, looks
  src/app-core.js  cast, locations, state, camera maths, prompt wording
  src/sound.js     the click sounds
  src/engine.js    the 3D view: sets, people, light, the lens passes
  src/rings.js     the lens rings
  src/app-ui.js    the stage from above, the fly-in, the dock and trays, the frame loop
src/head.html holds the title, fonts and styles; src/body.html holds the markup.

Each set is baked by a Blender script in sets/ into assets/bake/<id>.bin. A static host serves web file types only,
so a set ships as text: <id>.js sets one global to the file in base64, and the page loads it when the location opens."""
import argparse, base64, json, pathlib, re, shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, BAKE, DOCS = ROOT / 'src', ROOT / 'assets' / 'bake', ROOT / 'docs'
ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('--out', default=str(DOCS), help='folder to build into (default: docs)')
ap.add_argument('--artifact', action='store_true', help='write the page without <html>, <head> and <body>')
args = ap.parse_args()
OUT = pathlib.Path(args.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)

if OUT != DOCS:                                     # files that need no processing live in docs/
    for f in DOCS.iterdir():
        if re.match(r'(tex-|sky-|loc-|film\.|flora\.)', f.name): shutil.copy2(f, OUT / f.name)
pj = OUT / 'people.json'
if not pj.exists(): raise SystemExit(f'{pj} is missing: run tools/pack.py' + ('' if OUT == DOCS else f' --out {args.out}') + ' first')
people = json.loads(pj.read_text())

sets = {}
for sid in sorted(f.stem for f in BAKE.glob('*.json') if f.stem != 'theatre'):       # every baked set except the hall, which the page knows by heart
    jf, bf = BAKE / f'{sid}.json', BAKE / f'{sid}.bin'
    if not (jf.exists() and bf.exists()): continue
    sets[sid] = json.loads(jf.read_text())['meta']
    (OUT / f'{sid}.js').write_text('window.OPEN_GATE_SET="' + base64.b64encode(bf.read_bytes()).decode() + '";')
if 'lot' in sets and 'sun' not in sets['lot']:      # the way to the sun, read from the set script (page axes)
    m = re.search(r"sun\(\s*\(([^)]+)\)", (ROOT / 'sets' / 'build_lot.py').read_text())
    if m:
        try:
            v = [float(eval(x, {'__builtins__': {}}, {})) for x in m.group(1).split(',')]; l = sum(c * c for c in v) ** .5
            sets['lot']['sun'] = [round(-v[0] / l, 4), round(-v[2] / l, 4), round(v[1] / l, 4)]
        except Exception as e: print('could not read the lot sun:', e)
(OUT / 'theatre.js').write_text('window.OPEN_GATE_HALL="' + base64.b64encode((BAKE / 'theatre.bin').read_bytes()).decode() + '";')

rd = lambda n: (SRC / n).read_text()
core = rd('app-core.js').replace('__PEOPLE__', json.dumps(people, separators=(',', ':'))).replace('__SETS__', json.dumps(sets, separators=(',', ':')))
js = "<script>\n(function(){\n'use strict';\n" + rd('base.js') + "\n" + rd('kit.js') + core + "\n" + rd('sound.js') + rd('engine.js') + "\n" + rd('rings.js') + rd('app-ui.js')
if args.artifact:
    page = rd('head.html') + rd('body.html') + js
else:                                               # the same small reset a Claude artifact is wrapped in, so the page looks the same in both
    reset = ':root{color-scheme:light;padding:env(safe-area-inset-top,0px) 0 env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}img{max-width:100%}[hidden]{display:none!important}'
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
            '<meta name="description" content="Block a film shot from above, step in, see it through the lens, copy the prompt.">\n'
            f'<style>{reset}</style>\n' + rd('head.html') + '</head>\n<body>\n' + rd('body.html') + js + '</body>\n</html>\n')
(OUT / 'index.html').write_text(page)
print(f'{OUT.name}/index.html', len(page) // 1024, 'KB; cast:', ', '.join(people), '; sets: hall,', ', '.join(sets))
