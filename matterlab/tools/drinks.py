"""Matter Lab 4-cut inputs for small drink objects (generic, no brand marks): mix, orange soda, cola, wine, whisky.
Surfaces of revolution: front = side, back = mirrored front, top/bottom = circles.  Drawn at 4x, downsampled."""
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, os, math
S = 4
def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))
def glass_profile(kind):
    """returns list of (y, r) from top to bottom (units: px at 1x, height 600) for outer glass, and liquid top y, and bowl/stem info"""
    if kind == 'wine':
        bowl = [(0, 118)] + [(y, 118 + 8 * math.sin(y / 260 * math.pi) - (max(0, y - 150) / 110) ** 2 * 112) for y in range(10, 261, 10)]
        stem = [(270, 10), (300, 9), (330, 9), (360, 9), (390, 9), (420, 9), (450, 10), (470, 14)]
        foot = [(485, 60), (498, 96), (505, 100)]
        return bowl + stem + foot
    if kind == 'whisky':  # rocks glass
        return [(170, 120), (505, 112)]
    if kind == 'orange':  # highball
        return [(0, 82), (505, 76)]
    if kind == 'cola':  # tumbler
        return [(90, 104), (505, 92)]
    return [(110, 96), (505, 88)]  # mix: plain water glass
LIQ = {'mix': ((214, 240, 255), (120, 196, 255)), 'orange': ((255, 190, 80), (255, 120, 20)), 'cola': ((120, 60, 30), (45, 18, 10)),
       'wine': ((190, 30, 70), (110, 8, 36)), 'whisky': ((240, 170, 70), (186, 104, 28))}
LEVEL = {'mix': 260, 'orange': 120, 'cola': 200, 'wine': 150, 'whisky': 330}
def draw_front(kind, H=600):
    W = 300; im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    prof = glass_profile(kind); cx = W * S // 2
    ys = np.arange(0, H); rs = np.interp(ys, [p[0] for p in prof], [p[1] for p in prof], left=np.nan, right=np.nan)
    top = int(prof[0][0]); bot = int(prof[-1][0])
    lv = LEVEL[kind]; c0, c1 = LIQ[kind]
    for y in range(top, bot + 1):
        r = rs[y]
        if np.isnan(r): continue
        X0, X1 = cx - r * S, cx + r * S
        inside = kind != 'wine' or y < 262
        # glass wall
        d.rectangle([X0, y * S, X1, y * S + S - 1], fill=(232, 240, 248, 150))
        if inside and lv <= y < bot - (14 if kind != "wine" else 0) and r > 10:
            t = (y - lv) / max(1, (bot - lv)); col = lerp(c0, c1, t)
            ri = r - 7
            d.rectangle([cx - ri * S, y * S, cx + ri * S, y * S + S - 1], fill=col + (255,))
        if kind == 'wine' and 262 <= y:
            d.rectangle([X0, y * S, X1, y * S + S - 1], fill=(226, 236, 246, 230))
    # thick glass base
    if kind != 'wine':
        rb = rs[bot - 1]; d.rounded_rectangle([cx - rb * S, (bot - 16) * S, cx + rb * S, bot * S], 6 * S, fill=(214, 228, 240, 235))
    # liquid surface ellipse
    rl = rs[lv] - 7 if not np.isnan(rs[lv]) else 50
    d.ellipse([cx - rl * S, (lv - 7) * S, cx + rl * S, (lv + 7) * S], fill=lerp(c0, (255, 255, 255), .35) + (255,))
    # ice cubes / bubbles / garnish
    rnd = np.random.RandomState(3)
    if kind in ('cola', 'whisky', 'orange', 'mix'):
        cubes = {'whisky': [(0, 360, 70)], 'cola': [(-30, 230, 46), (34, 262, 42)], 'orange': [(-14, 150, 40), (16, 210, 38)], 'mix': []}[kind]
        for dx, cy, sz in cubes:
            d.rounded_rectangle([cx + (dx - sz / 2) * S, (cy - sz / 2) * S, cx + (dx + sz / 2) * S, (cy + sz / 2) * S], 9 * S, fill=(236, 246, 255, 200), outline=(255, 255, 255, 255), width=2 * S)
    if kind in ('cola', 'orange', 'mix'):
        for _ in range(26):
            y = rnd.randint(lv + 10, bot - 20); r = rs[y] - 14; x = cx + rnd.uniform(-r, r) * S; b = rnd.uniform(2, 5) * S
            d.ellipse([x - b, y * S - b, x + b, y * S + b], outline=(255, 255, 255, 220), width=S)
    if kind == 'orange':
        d.pieslice([cx + 20 * S, -40 * S, cx + 120 * S, 60 * S], 90, 270, fill=(255, 166, 40, 255)); d.pieslice([cx + 30 * S, -30 * S, cx + 110 * S, 50 * S], 90, 270, fill=(255, 214, 120, 255))
    # glass highlights
    for y in range(top, bot):
        r = rs[y]
        if np.isnan(r): continue
        d.rectangle([cx - (r - 10) * S, y * S, cx - (r - 18) * S, y * S + S - 1], fill=(255, 255, 255, 150))
        d.rectangle([cx - r * S, y * S, cx - (r - 3) * S, y * S + S - 1], fill=(150, 170, 190, 220)); d.rectangle([cx + (r - 3) * S, y * S, cx + r * S, y * S + S - 1], fill=(150, 170, 190, 220))
    im = im.resize((W, H), Image.LANCZOS)
    a = np.asarray(im).copy(); a[..., 3] = np.where(a[..., 3] > 10, 255, 0)     # solid outline for Matter Lab, colours stay
    return Image.fromarray(a)
def circle(kind, top=True, n=300):
    im = Image.new('RGBA', (n * S, n * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = n * S // 2
    prof = glass_profile(kind); R = max(p[1] for p in prof) * S
    d.ellipse([c - R, c - R, c + R, c + R], fill=(226, 236, 246, 255), outline=(150, 170, 190, 255), width=3 * S)
    if top:
        c0, c1 = LIQ[kind]; r = (R - 10 * S) if kind != 'wine' else R * .8
        d.ellipse([c - r, c - r, c + r, c + r], fill=lerp(c0, (255, 255, 255), .25) + (255,))
    im = im.resize((n, n), Image.LANCZOS)
    a = np.asarray(im).copy(); m = a[..., 3] > 10; ys, xs = np.where(m); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; a[..., 3] = np.where(a[..., 3] > 10, 255, 0)
    return Image.fromarray(a)
def pad(im, p=40):
    o = Image.new('RGBA', (im.width + 2 * p, im.height + 2 * p), (0, 0, 0, 0)); o.alpha_composite(im, (p, p)); return o
if __name__ == '__main__':
    for k in ['mix', 'orange', 'cola', 'wine', 'whisky']:
        o = f'matterlab/inputs/drink_{k}'; os.makedirs(o, exist_ok=True)
        f = draw_front(k); a = np.asarray(f); ys, xs = np.where(a[..., 3] > 0); f = f.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        pad(f).save(f'{o}/front.png'); pad(f).save(f'{o}/side.png'); pad(f.transpose(Image.FLIP_LEFT_RIGHT)).save(f'{o}/back.png')
        pad(circle(k, True)).save(f'{o}/top.png'); pad(circle(k, False)).save(f'{o}/bottom.png')
        print(k, f.size)
