"""Packs the people into the files the page draws them from.

  python3 tools/pack.py                              public cast (assets/cast.json) -> docs/
  python3 tools/pack.py --cast FILE --out DIR        another cast, built somewhere else
  python3 tools/pack.py --sheets DIR                 look for the sheets in another folder

Needs:  pip install opencv-python numpy

A character is five photographs of one person in one row, front to back in 45 degree steps, on plain grey:
  assets/sheets/sheet-<name>-cut.png     the row with the background removed (RGBA)
  assets/sheets/sheet-<name>-depth.png   a depth map of the same row (grey, nearer is brighter)
Out come <name>.jpg (colour) and <name>-a.png (alpha in red, relief in green, half size), plus people.json, which
tools/build.py writes into the page. A seated pose is a second sheet and a second pair of files, <name>-sit.*.

assets/cast.json, one entry per person:
  label   the name shown on the stage
  desc    how the prompt refers to them ("the woman in the black halter top")
  intro   how an opening scene line introduces them ("a woman in a black halter top"); optional
  height  metres, standing
  side    1 if the profile view (third from the left) faces the left of the picture, -1 if it faces the right
  tint    the colour of their marker on the stage
  sheet   the sheet's name, if it is not the person's key
  sit     optional: {sheet, height (floor to the top of the head, seated), side, flip: views to mirror, 0 to 4}"""
import argparse, base64, json, pathlib
import cv2, numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('--cast', default=str(ROOT / 'assets' / 'cast.json'))
ap.add_argument('--sheets', default=str(ROOT / 'assets' / 'sheets'))
ap.add_argument('--out', default=str(ROOT / 'docs'))
args = ap.parse_args()
SHEETS, OUT = pathlib.Path(args.sheets).resolve(), pathlib.Path(args.out).resolve()
OUT.mkdir(parents=True, exist_ok=True)
PEOPLE = json.loads(pathlib.Path(args.cast).read_text())
# seated: how deep each of the five views really is, front to back, in metres (knees to the back of the seat)
SIT_RANGE = [.60, .62, .46, .62, .60]


def pack(name, out, src, height, side, sit=False, flip=()):
    """One row of five views -> <out>.jpg and <out>-a.png. Standing: relief is relative to the figure's own depth.
    Seated: relief is in metres from the spine, and each view carries where the spine is across its cell."""
    cut = cv2.imread(str(SHEETS / f'sheet-{src}-cut.png'), cv2.IMREAD_UNCHANGED)
    dep = cv2.imread(str(SHEETS / f'sheet-{src}-depth.png'), cv2.IMREAD_GRAYSCALE)
    dep = cv2.resize(dep, (cut.shape[1], cut.shape[0]), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    a = cut[:, :, 3]
    on = (a > 40).sum(axis=0) > 8
    runs, s = [], None
    for x, v in enumerate(on):
        if v and s is None: s = x
        if not v and s is not None:
            if x - s > 60: runs.append((s, x))
            s = None
    if s is not None: runs.append((s, len(on)))
    assert len(runs) == 5, runs
    figs = []
    for x0, x1 in runs:
        rows = np.where((a[:, x0:x1] > 40).sum(axis=1) > 3)[0]
        y0, y1 = int(rows.min()), int(rows.max()) + 1
        figs.append((x0, x1, y0, y1))
    Hc = figs[0][3] - figs[0][2]                       # the front view sets the scale
    ppm = Hc / height
    crops = []
    for i, (x0, x1, y0, y1) in enumerate(figs):
        m = 10; x0, x1, y0 = max(0, x0 - m), min(cut.shape[1], x1 + m), max(0, y0 - m)
        c = cut[y0:y1, x0:x1].copy(); d = dep[y0:y1, x0:x1].copy()
        if i in flip: c = c[:, ::-1].copy(); d = d[:, ::-1].copy()
        k = Hc / (y1 - y0 - m)
        c = cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); d = cv2.resize(d, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_LINEAR)
        al = c[:, :, 3].astype(np.float32) / 255
        inside = al > .6
        lo, med, hi = np.percentile(d[inside], [3, 50, 97])
        if sit:
            top = int(c.shape[0] * .42)                  # head and chest: the spine is under their middle
            ax = float((al[:top].sum(axis=0) * np.arange(al.shape[1])).sum() / al[:top].sum())
            ref = float(np.median(d[:top][inside[:top]]))
            rel = np.clip((d - ref) / max(hi - lo, 1e-3) * SIT_RANGE[i], -.35, 1.0)
            rel = cv2.GaussianBlur(rel, (0, 0), 4)
        else:
            ax = float((al.sum(axis=0) * np.arange(al.shape[1])).sum() / al.sum())
            rel = np.clip((d - med) / max(hi - lo, 1e-3), -.6, .6)
            rel = cv2.GaussianBlur(rel, (0, 0), 5)
        crops.append((c, rel, ax))
    if sit:
        cw = max(c.shape[1] for c, _, _ in crops) + 16
        offs = [(cw - c.shape[1]) // 2 for c, _, _ in crops]
    else:
        half = int(max(max(ax, c.shape[1] - ax) for c, _, ax in crops)) + 8
        cw = half * 2
        offs = [half - int(round(ax)) for _, _, ax in crops]
    chh = max(c.shape[0] for c, _, _ in crops) + 8
    W, Hh = cw * 5, chh
    col = np.zeros((Hh, W, 3), np.float32); alp = np.zeros((Hh, W), np.float32); rel = np.zeros((Hh, W), np.float32)
    for i, (c, r, ax) in enumerate(crops):
        x = i * cw + offs[i]; y = Hh - 4 - c.shape[0]
        col[y:y + c.shape[0], x:x + c.shape[1]] = c[:, :, :3]; alp[y:y + c.shape[0], x:x + c.shape[1]] = c[:, :, 3] / 255.; rel[y:y + c.shape[0], x:x + c.shape[1]] = r
    w = (alp > .5).astype(np.float32)                   # bleed colour outward so soft edges never pick up black
    fill = col.copy(); wt = w.copy()
    for _ in range(4):
        b = cv2.GaussianBlur(fill * wt[:, :, None], (0, 0), 6); bw = cv2.GaussianBlur(wt, (0, 0), 6)
        est = b / np.maximum(bw, 1e-4)[:, :, None]
        fill = np.where(wt[:, :, None] > .5, fill, est); wt = np.maximum(wt, (bw > .02).astype(np.float32))
    cv2.imwrite(str(OUT / f'{out}.jpg'), np.clip(fill, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
    aux = np.zeros((Hh, W, 3), np.uint8); aux[:, :, 2] = np.clip(alp * 255, 0, 255)
    aux[:, :, 1] = np.clip(64 + rel * 180, 0, 255) if sit else np.clip(128 + rel * 200, 0, 255)
    aux = cv2.resize(aux, (W // 2, Hh // 2), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(OUT / f'{out}-a.png'), aux, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    print(out, 'atlas', W, 'x', Hh, 'cell', cw, 'x', chh, 'ppm %.0f' % ppm)
    m = dict(img=f'{out}.jpg', aux=f'{out}-a.png', w=round(cw / ppm, 4), h=round(chh / ppm, 4), side=side)
    if sit: m.update(eye=round(height - .115, 3), relief=round(255 / 180, 4), g0=round(64 / 255, 4), nk=18, ax=[round((offs[i] + crops[i][2]) / cw, 4) for i in range(5)])
    else: m.update(eye=round(height * .935, 3))
    return m, crops


meta = {}
for name, info in PEOPLE.items():
    m, crops = pack(name, name, info.get('sheet', name), info['height'], info['side'])
    c0 = crops[0][0]; fw = int(c0.shape[1] * .34); fx = int(crops[0][2] - fw / 2); face = c0[int(c0.shape[0] * .012):int(c0.shape[0] * .012) + fw, fx:fx + fw]
    bg = np.full((fw, fw, 3), (38, 34, 30), np.float32); fa = face[:, :, 3:4].astype(np.float32) / 255
    av = cv2.resize((face[:, :, :3] * fa + bg * (1 - fa)).astype(np.uint8), (112, 112), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode('.jpg', av, [cv2.IMWRITE_JPEG_QUALITY, 82])
    m.update(label=info['label'], desc=info.get('desc', 'the person'), intro=info.get('intro', ''), tint=info['tint'], avatar='data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode())
    sit = info.get('sit')
    if sit and (SHEETS / f"sheet-{sit['sheet']}-cut.png").exists():
        sm, _ = pack(name, name + '-sit', sit['sheet'], sit['height'], sit['side'], sit=True, flip=sit.get('flip', []))
        sm.update(label=info['label'], tint=info['tint']); m['sit'] = sm
    meta[name] = m
(OUT / 'people.json').write_text(json.dumps(meta))

# meadow plants: eight cut-out clumps, four across and two down, each standing on the bottom of its cell
if (SHEETS / 'flora-cut.png').exists():
    fl = cv2.imread(str(SHEETS / 'flora-cut.png'), cv2.IMREAD_UNCHANGED)
    fa = fl[:, :, 3]; hh, ww = fa.shape; CW, CH = 512, 768
    atlas = np.zeros((CH * 2, CW * 4, 4), np.float32)
    for r in range(2):
        band = fa[r * hh // 2:(r + 1) * hh // 2]
        on = (band > 40).sum(axis=0) > 6; runs, st = [], None
        for x, v in enumerate(on):
            if v and st is None: st = x
            if not v and st is not None:
                if x - st > 80: runs.append((st, x))
                st = None
        if st is not None: runs.append((st, len(on)))
        runs = sorted(runs, key=lambda t: t[0] - t[1])[:4]; runs.sort()
        assert len(runs) == 4, runs
        for c, (x0, x1) in enumerate(runs):
            rows = np.where((band[:, x0:x1] > 40).sum(axis=1) > 3)[0]; y0, y1 = r * hh // 2 + int(rows.min()), r * hh // 2 + int(rows.max()) + 1
            crop = fl[y0:y1, x0:x1].astype(np.float32); k = min((CW - 16) / crop.shape[1], (CH - 8) / crop.shape[0])
            crop = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            al = crop[:, :, 3] / 255.; ax = int(round((al[-max(4, crop.shape[0] // 10):].sum(axis=0) * np.arange(crop.shape[1])).sum() / max(al[-max(4, crop.shape[0] // 10):].sum(), 1)))
            x = c * CW + min(max(CW // 2 - ax, 4), CW - crop.shape[1] - 4); y = (r + 1) * CH - crop.shape[0]
            atlas[y:y + crop.shape[0], x:x + crop.shape[1]] = crop
    w_ = (atlas[:, :, 3] > 120).astype(np.float32); fill = atlas[:, :, :3].copy(); wt = w_.copy()
    for _ in range(4):
        b = cv2.GaussianBlur(fill * wt[:, :, None], (0, 0), 4); bw = cv2.GaussianBlur(wt, (0, 0), 4)
        fill = np.where(wt[:, :, None] > .5, fill, b / np.maximum(bw, 1e-4)[:, :, None]); wt = np.maximum(wt, (bw > .02).astype(np.float32))
    out = np.dstack([np.clip(fill, 0, 255), np.clip(atlas[:, :, 3] * 1.25, 0, 255)]).astype(np.uint8)
    cv2.imwrite(str(OUT / 'flora.webp'), out, [cv2.IMWRITE_WEBP_QUALITY, 90])
    print('flora atlas', out.shape)
print('packed', ', '.join(meta), '->', OUT)
