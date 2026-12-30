"""Three extra product photos per ebook (tablet, tablet+phone, tablet on a desk), built from the real cover."""
import csv, io, os, sys, urllib.request, numpy as np
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFilter
OUT = 900; N = 2000
def grad(a, b, ang=0.0):
    y, x = np.mgrid[0:N, 0:N] / N; t = np.clip(y * (1 - ang) + x * ang, 0, 1)[..., None]
    im = np.array(a) * (1 - t) + np.array(b) * t
    im += np.random.default_rng(1).normal(0, 1.2, im.shape[:2])[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype('uint8'))
def rr(size, r, fill): 
    m = Image.new('L', size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0]-1, size[1]-1), r, fill=fill); return m
def device(cover, h, bez, rad, phone=False):
    ar = cover.width / cover.height; sh = h - 2 * bez; sw = round(sh * ar)
    if phone: sw = round(sh * .485)
    w = sw + 2 * bez; body = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    body.paste((150, 152, 156, 255), (0, 0), rr((w, h), rad, 255))
    e = max(3, h // 420); body.paste((18, 18, 20, 255), (e, e), rr((w - 2*e, h - 2*e), rad - e, 255))
    if phone:
        scr = Image.new('RGB', (sw, sh), (246, 243, 236)); c = cover.resize((round(sw * .8), round(sw * .8 / ar)), Image.LANCZOS)
        cx, cy = (sw - c.width) // 2, round(sh * .47 - c.height / 2)
        s = Image.new('L', scr.size, 0); ImageDraw.Draw(s).rectangle((cx, cy + 12, cx + c.width, cy + c.height + 16), fill=110)
        scr.paste((60, 50, 40), (0, 0), s.filter(ImageFilter.GaussianBlur(16))); scr.paste(c, (cx, cy))
        d = ImageDraw.Draw(scr); y = round(sh * .93); d.rounded_rectangle((sw * .36, y, sw * .64, y + 8), 4, fill=(120, 115, 108))
    else: scr = cover.resize((sw, sh), Image.LANCZOS)
    m = rr((sw, sh), max(4, rad - bez), 255); body.paste(scr, (bez, bez), m)
    g = Image.new('L', (sw, sh), 0); ImageDraw.Draw(g).polygon([(sw * .55, 0), (sw, 0), (sw, sh * .62)], fill=16)
    body.paste((255, 255, 255, 255), (bez, bez), Image.composite(g.filter(ImageFilter.GaussianBlur(30)), Image.new('L', (sw, sh), 0), m))
    return body
def drop(bg, d, xy, blur, off, op):
    a = d.getchannel('A').point(lambda v: v * op // 255); s = Image.new('L', bg.size, 0); s.paste(a, (xy[0] + off[0], xy[1] + off[1]))
    bg.paste((20, 14, 8), (0, 0), s.filter(ImageFilter.GaussianBlur(blur)))
def put(bg, d, xy):
    drop(bg, d, xy, 60, (26, 60), 120); drop(bg, d, xy, 12, (6, 12), 110); bg.paste(d, xy, d)
def coeffs(src, dst):
    A = []; 
    for (x, y), (u, v) in zip(dst, src): A += [[x, y, 1, 0, 0, 0, -u*x, -u*y], [0, 0, 0, x, y, 1, -v*x, -v*y]]
    return np.linalg.solve(np.array(A, float), np.array(src, float).reshape(8))
def desk():
    y, x = np.mgrid[0:N, 0:N]; r = np.random.default_rng(4); n = np.zeros((N, N))
    for f, a in ((9, 7), (31, 5), (90, 3)):
        w = np.interp(np.arange(N), np.linspace(0, N, f * 4), r.normal(0, 1, f * 4)); n += a * w[np.clip((y + 26 * np.sin(x / 520 + f)).astype(int), 0, N - 1)]
    b = np.array([176, 132, 92])[None, None] + n[..., None] * np.array([1, .85, .7]); b *= (1.06 - .22 * (x + y) / (2 * N))[..., None]
    for yy in (N // 3, 2 * N // 3): b[yy - 3:yy + 3] *= .72
    return Image.fromarray(np.clip(b, 0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))
CR = DK = None
def three(cover):
    global CR, DK
    if CR is None: CR, DK = grad((247, 243, 235), (222, 213, 198)), desk()
    a = CR.copy(); d = device(cover, 1640, 58, 92); put(a, d, ((N - d.width) // 2, (N - d.height) // 2 - 20))
    px = np.array(cover.resize((8, 8)).convert('RGB'), float).reshape(-1, 3).mean(0); hi = np.clip(px * .55 + 118, 0, 255); b = grad(hi, hi * .72, .35)
    d = device(cover, 1500, 54, 86); put(b, d, (270, 200)); p = device(cover, 1130, 30, 104, True); put(b, p, (1180, 650))
    c = DK.copy(); d = device(cover, 1560, 56, 88); w, h = d.size; dst = [(560, 250), (1500, 390), (1290, 1770), (250, 1540)]
    q = d.transform((N, N), Image.PERSPECTIVE, coeffs([(0, 0), (w, 0), (w, h), (0, h)], dst), Image.BICUBIC); put(c, q, (0, 0))
    return [i.resize((OUT, OUT), Image.LANCZOS) for i in (a, b, c)]
def job(r):
    out = [f'feeds/img/{r["id"]}-{i}.jpg' for i in (1, 2, 3)]
    if all(map(os.path.exists, out)): return r['id'], 'ok'
    for t in range(4):
        try:
            u = r['image_link'].replace('https://books.dollarclassics.com/', 'file://' + os.getcwd() + '/')
            c = Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=60).read())).convert('RGB'); break
        except Exception as e: err = repr(e)
    else: return r['id'], err
    if c.width >= c.height or c.width < 500: return r['id'], 'shape %dx%d' % c.size
    for im, o in zip(three(c), out): im.save(o, 'JPEG', quality=74, optimize=True, progressive=True)
    return r['id'], 'ok'
if __name__ == '__main__':
    F = 'feeds/google-merchant-top.tsv'; os.makedirs('feeds/img', exist_ok=True)
    rows = list(csv.DictReader(open(F, encoding='utf8'), delimiter='\t', quoting=csv.QUOTE_NONE)); todo = [r for r in rows if not r['additional_image_link']]
    if len(sys.argv) > 1: todo = todo[4:4 + int(sys.argv[1])]
    with ProcessPoolExecutor() as ex: res = dict(ex.map(job, todo, chunksize=4))
    bad = {k: v for k, v in res.items() if v != 'ok'}; print(len(res), 'done', len(bad), 'bad', list(bad.items())[:8])
    if len(sys.argv) > 1: sys.exit()
    for r in rows:
        if res.get(r['id']) == 'ok': r['additional_image_link'] = ','.join(f'https://books.dollarclassics.com/feeds/img/{r["id"]}-{i}.jpg' for i in (1, 2, 3))
    cols = list(rows[0])
    with open(F, 'w', encoding='utf8') as f:
        f.write('\t'.join(cols) + '\n'); f.writelines('\t'.join(r[c] or '' for c in cols) + '\n' for r in rows)
