"""Makes the pictures and models the sets and the cast are built from, on fal.ai (queue API).

EVERY CALL HERE COSTS MONEY on your own fal account. Read fal's price for the model before you run one.
Put your key in a file named .env at the top of this repository (see .env.example). It is read from there and never printed.
.env is in .gitignore: keep it that way.

  python3 tools/generate.py sheetnew <name>            a new person from text alone: five standing views in a row -> assets/sheets/sheet-<name>.png
  python3 tools/generate.py sheet <name> <image>       the same, with a picture of the person as the reference
  python3 tools/generate.py pose <name> <ref sheet>    someone you already have, in a new pose (their own sheet is the reference)
  python3 tools/generate.py matte <png path>           cut the background off a sheet -> <same name>-cut.png beside it
  python3 tools/generate.py depth <png path>           a depth map of a sheet -> <same name>-depth.png beside it
  python3 tools/generate.py tex <name>                 a square material photograph -> assets/textures/<name>.png
  python3 tools/generate.py wide <name>                a wide sky -> assets/textures/<name>.png
  python3 tools/generate.py ref <name>                 one object on white, as the source for a 3D model -> assets/models/<name>.png
  python3 tools/generate.py mesh <name>                image to 3D from assets/models/<name>.png -> assets/models/<name>.glb

The prompt for <name> is assets/prompts/<name>.txt (for a sheet: assets/prompts/sheet-<name>.txt). The ones that made this
repository's cast, textures and car are in that folder: copy one and change it.

Models used: GPT Image 2 (pictures), BiRefNet (cut-outs), Depth Anything V2 (depth), Meshy 7.1 (image to 3D).
A marker in jobs/ stops the same paid request being sent twice; rerun a command to pick up a job that was still running.
If fal refuses a request, read why. Do not resend it and do not try to get round it.

Only make a sheet of a real person if that person has agreed to it."""
import base64, json, re, subprocess, sys, time, urllib.request, urllib.error, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
A = ROOT / 'assets'
JOBS = ROOT / 'jobs'


def key():
    env = ROOT / '.env'
    m = re.search(r'^\s*(?:export\s+)?FAL_KEY\s*=\s*["\']?([^"\'\s#]+)', env.read_text(), re.M) if env.exists() else None
    if not m:
        sys.exit('No fal key found. Copy .env.example to .env and put your key in it.')
    return m.group(1)


def uri(p, side=2048, q='3', png=False):
    args = ['ffmpeg', '-v', 'error', '-i', str(p), '-vf', f"scale='min({side},iw)':-2"]
    args += ['-f', 'image2pipe', '-vcodec', 'png', '-'] if png else ['-q:v', q, '-f', 'mjpeg', '-']
    data = subprocess.run(args, capture_output=True, check=True).stdout
    return ('data:image/png;base64,' if png else 'data:image/jpeg;base64,') + base64.b64encode(data).decode()


def req(url, data=None):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                               headers={'Authorization': f'Key {key()}', 'Content-Type': 'application/json'},
                               method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        return {'_http_error': e.code, '_body': e.read().decode(errors='replace')[:1500]}
    except Exception as e:
        return {'_error': repr(e)}


def job(tag, ep, body, out, pick):
    if out.exists():
        return f'{out.name} exists, skipped'
    marker = JOBS / f'{tag}.submitted.json'
    if marker.exists():
        info = json.loads(marker.read_text())
    else:
        info = req(f'https://queue.fal.run/{ep}', body)
        if 'status_url' not in info:
            return f'{tag} SUBMIT FAILED {info}'
        marker.write_text(json.dumps({k: info.get(k) for k in ('request_id', 'status_url', 'response_url')}))
    for _ in range(200):
        if req(info['status_url']).get('status') == 'COMPLETED':
            break
        time.sleep(4)
    else:
        return f'{tag} still running; rerun to resume'
    res = req(info['response_url'])
    url = pick(res)
    if not url:
        marker.rename(marker.with_suffix('.failed.json'))
        return f'{tag} FAILED {json.dumps(res)[:1200]}'
    with urllib.request.urlopen(url, timeout=300) as r:
        out.write_bytes(r.read())
    marker.rename(marker.with_suffix('.done.json'))
    return f'saved {out.relative_to(ROOT)}'


first = lambda r: (r.get('images') or [{}])[0].get('url')
prompt = lambda n: (A / 'prompts' / f'{n}.txt').read_text()
gpt = lambda n, w, h: {'prompt': prompt(n), 'num_images': 1, 'output_format': 'png', 'image_size': {'width': w, 'height': h}, 'quality': 'high'}

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__); sys.exit()
    kind, name = sys.argv[1], sys.argv[2]
    JOBS.mkdir(exist_ok=True)
    for d in ('sheets', 'textures', 'models'): (A / d).mkdir(parents=True, exist_ok=True)
    if kind == 'sheetnew':
        print(job('sheet-' + name, 'openai/gpt-image-2', gpt('sheet-' + name, 3840, 2160), A / 'sheets' / f'sheet-{name}.png', first), flush=True)
    elif kind == 'sheet':
        body = dict(gpt('sheet-' + name, 3840, 2160), image_urls=[uri(pathlib.Path(sys.argv[3]).resolve())])
        print(job('sheet-' + name, 'openai/gpt-image-2/edit', body, A / 'sheets' / f'sheet-{name}.png', first), flush=True)
    elif kind == 'pose':       # their own sheet is the reference; a .jpg copy of it will do
        ref = next(p for p in (A / 'sheets' / f'sheet-{sys.argv[3]}.png', A / 'sheets' / f'sheet-{sys.argv[3]}.jpg') if p.exists())
        body = dict(gpt('sheet-' + name, 3840, 1280), image_urls=[uri(ref, side=3072)])
        print(job('sheet-' + name, 'openai/gpt-image-2/edit', body, A / 'sheets' / f'sheet-{name}.png', first), flush=True)
    elif kind == 'matte':
        p = pathlib.Path(name).resolve()
        body = {'image_url': uri(p, side=3840, png=True), 'model': 'General Use (Heavy)', 'operating_resolution': '2048x2048', 'output_format': 'png', 'refine_foreground': True}
        print(job(p.stem + '-cut', 'fal-ai/birefnet/v2', body, p.with_name(p.stem + '-cut.png'), lambda r: (r.get('image') or {}).get('url')), flush=True)
    elif kind == 'depth':
        p = pathlib.Path(name).resolve()
        body = {'image_url': uri(p, side=2560, png=True)}
        print(job(p.stem + '-depth', 'fal-ai/image-preprocessors/depth-anything/v2', body, p.with_name(p.stem + '-depth.png'), lambda r: (r.get('image') or {}).get('url')), flush=True)
    elif kind == 'tex':
        print(job(name, 'openai/gpt-image-2', gpt(name, 2048, 2048), A / 'textures' / f'{name}.png', first), flush=True)
    elif kind == 'wide':       # skies: a 3:1 panorama
        print(job(name, 'openai/gpt-image-2', gpt(name, 3840, 1280), A / 'textures' / f'{name}.png', first), flush=True)
    elif kind == 'ref':
        print(job(name, 'openai/gpt-image-2', gpt(name, 2560, 1440), A / 'models' / f'{name}.png', first), flush=True)
    elif kind == 'mesh':
        src = next(p for p in (A / 'models' / f'{name}.png', A / 'models' / f'{name}.jpg') if p.exists())
        body = {'image_url': uri(src, side=2048, png=True), 'topology': 'triangle', 'target_polycount': 120000,
                'symmetry_mode': 'on', 'should_remesh': True, 'should_texture': True, 'enable_pbr': True, 'geometry_resolution': '2k'}
        print(job(name + '-mesh', 'fal-ai/meshy/v7.1/image-to-3d', body, A / 'models' / f'{name}.glb', lambda r: (r.get('model_glb') or {}).get('url')), flush=True)
    else:
        print(__doc__)
