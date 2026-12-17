"""Clean, orthographic Matter Lab inputs for PEAKBAR H2O (RGBA PNG -> Matter Lab uses alpha as the outline).
Proportions measured from the official 360° spec render: logo face w/h .352, display face w/h .287,
cross-section corner radius .083 H. Tank measured from the tank photo: body w/h .232 (cylindrical, depth = width)."""
import numpy as np, cv2, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
H = 1000; WF = 352; D = 287; RC = 83; PAD = 40
TANK_W = 232; TANK_H = 1070        # tank total height incl. cap + closed mouthpiece; glass body bottom = device bottom
CUT = 'matterlab/cut'
COL = {'ice': (201, 236, 111), 'clear': (234, 230, 218)}

def rgba(p): return np.asarray(Image.open(p).convert('RGBA')).astype(np.float32)
def smooth_mask(m, k=5):
    m = cv2.GaussianBlur((m > 127).astype(np.uint8) * 255, (k, k), 0)
    return m
def fit(a, w, h):      # resize RGBA array to exact w×h
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
def lab(c): return cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32)

def recolor(a, target, k=.75, erase_text=False):
    """render (cream/gold) -> target body colour; keep display panel / dark parts / LEDs"""
    rgb = np.clip(a[..., :3], 0, 255).astype(np.uint8); al = a[..., 3]
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    m = al > 127
    dark = ((L[..., 0] < 95) & m).astype(np.uint8)
    n, lb, st, _ = cv2.connectedComponentsWithStats(dark)
    panel = np.zeros_like(dark)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > m.sum() * .04: panel[lb == i] = 1
    # fill the panel's interior (LEDs, icons) and grow a hair
    cnts, _ = cv2.findContours(panel, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pf = np.zeros_like(panel); cv2.drawContours(pf, cnts, -1, 1, -1); pf = cv2.dilate(pf, np.ones((3, 3), np.uint8))
    body = m & (pf == 0) & (L[..., 0] >= 95)
    text = m & (pf == 0) & (L[..., 0] < 95)
    t = lab(target); med = np.median(L[..., 0][body])
    out = L.copy()
    out[..., 0][body] = np.clip(t[0] + (L[..., 0][body] - med) * k, 0, 255)
    out[..., 1][body] = t[1]; out[..., 2][body] = t[2]
    res = cv2.cvtColor(out.astype(np.uint8), cv2.COLOR_LAB2RGB)
    if erase_text and text.any():
        tm = cv2.dilate(text.astype(np.uint8) * 255, np.ones((5, 5), np.uint8))
        # keep only text blobs well inside the face (not the outline / seams)
        inner = cv2.erode(m.astype(np.uint8), np.ones((25, 25), np.uint8))
        tm = tm * (inner > 0) * (pf == 0)
        res = cv2.inpaint(res, tm.astype(np.uint8), 7, cv2.INPAINT_TELEA)
    return np.dstack([res.astype(np.float32), al])

def front_from_photo(photo, render_logo):
    p = rgba(photo); r = rgba(render_logo)
    p = fit(p, WF, H); mask = smooth_mask(fit(r, WF, H)[..., 3])
    rgb = p[..., :3].astype(np.uint8)
    gap = ((mask > 127) & (p[..., 3] < 128)).astype(np.uint8) * 255
    if gap.any(): rgb = cv2.inpaint(rgb, gap, 5, cv2.INPAINT_TELEA)
    return np.dstack([rgb.astype(np.float32), mask.astype(np.float32)])

def rounded(w, h, r, col, port=False, shade=True):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], r, fill=tuple(col) + (255,))
    a = np.asarray(im).astype(np.float32)
    if shade:
        u = np.linspace(-1, 1, w)[None, :, None]; v = np.linspace(-1, 1, h)[:, None, None]
        s = .86 + .16 * np.sqrt(np.clip(1 - u ** 2, 0, 1)) * np.sqrt(np.clip(1 - .5 * v ** 2, 0, 1))
        a[..., :3] = np.clip(a[..., :3] * s, 0, 255)
    if port:
        im = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(im)
        cx, cy = w // 2, h // 2; d.rounded_rectangle([cx - 44, cy - 14, cx + 44, cy + 14], 13, fill=(28, 28, 30, 255))
        a = np.asarray(im).astype(np.float32)
    return a

def canvas(parts, W, Hh):
    """parts: list of (array, x, y) pasted onto a transparent W×Hh canvas"""
    c = Image.new('RGBA', (W, Hh), (0, 0, 0, 0))
    for arr, x, y in parts:
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGBA'); c.alpha_composite(im, (int(x), int(y)))
    return c

def save(c, path):
    w, h = c.size; out = Image.new('RGBA', (w + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0)); out.alpha_composite(c, (PAD, PAD)); out.save(path)

def build_device(kind, out):
    os.makedirs(out, exist_ok=True); col = COL[kind]
    F = front_from_photo(f'{CUT}/{kind}_device.png', f'{CUT}/gif_logo.png')
    S = recolor(fit(rgba(f'{CUT}/gif_disp.png'), D, H), col); S[..., 3] = smooth_mask(S[..., 3])
    B = recolor(fit(rgba(f'{CUT}/gif_back.png'), WF, H), col, erase_text=(kind == 'ice')); B[..., 3] = smooth_mask(B[..., 3])
    T = rounded(WF, D, RC, col)
    Bo = rounded(WF, D, RC, [int(c * .92) for c in col], port=True)
    save(canvas([(F, 0, 0)], WF, H), f'{out}/front.png'); save(canvas([(S, 0, 0)], D, H), f'{out}/side.png')
    save(canvas([(B, 0, 0)], WF, H), f'{out}/back.png'); save(canvas([(T, 0, 0)], WF, D), f'{out}/top.png'); save(canvas([(Bo, 0, 0)], WF, D), f'{out}/bottom.png')
    return F, S, B, T, Bo

SPOUT_TOP = 161          # rows of open spout above the cap top in cut/tank_open.png (tank photo scale)
TANK_CAP = 1020          # cap top -> bottom, in device units (device body = 1000); measured on the kit photos
KIT_DEV_S = 1.0          # kit proportions straight from the official kit photo (tank cap ≈ 1.02 × device height)
def tank_views(cap_units=None):
    cap_units = int(round(cap_units or TANK_CAP))
    """open-spout tank (spout composited from the official kit photo onto the tank photo)"""
    t = rgba(f'{CUT}/tank_open.png'); h0, w0 = t.shape[:2]
    s = cap_units / (h0 - SPOUT_TOP); TH = round(h0 * s)
    t = cv2.resize(t, (round(w0 * s), TH), interpolation=cv2.INTER_AREA); t[..., 3] = smooth_mask(t[..., 3], 3)
    m = t[..., 3] > 127; xs = np.where(m[int(TH * .6)])[0]; bx0, bx1 = xs.min(), xs.max(); bw = bx1 - bx0 + 1
    cap = TH - cap_units
    front = t
    # side: glass body + the spout seen end-on (a tube band rising above the cap, centred in depth)
    side = np.zeros((TH, bw, 4), np.float32); side[cap:] = t[cap:, bx0:bx1 + 1]
    tube = int(bw * .42); band = t[:cap + 10, bx0:bx1 + 1].copy()
    # glass tube seen end-on: pale gradient with dark rims and a highlight stripe
    sp = t[:cap, :, :]; spm = sp[..., 3] > 127
    rows = np.where(spm.any(1))[0]; top_row = rows.min()
    u = np.linspace(-1, 1, tube)
    prof = 236 - 70 * np.abs(u) ** 6 + 18 * np.exp(-((u + .45) / .12) ** 2)
    rgbs = np.zeros((cap, tube, 4), np.float32)
    rgbs[..., 0] = prof[None] * .97; rgbs[..., 1] = prof[None] * .985; rgbs[..., 2] = np.clip(prof[None] * 1.02, 0, 255)
    al = Image.new('L', (tube, cap), 0); ImageDraw.Draw(al).rounded_rectangle([0, top_row, tube - 1, cap + 20], tube // 2, fill=255)
    rgbs[..., 3] = np.asarray(al)
    gx = (bw - tube) // 2; side[:cap, gx:gx + tube] = rgbs[:cap]
    back = t[:, ::-1].copy()
    # top / bottom: rounded-square body + the spout bar projected along X (tip past the left edge, hinge past the right)
    xs_all = np.where(m.any(0))[0]; ex0, ex1 = xs_all.min(), xs_all.max(); Wt = ex1 - ex0 + 1
    top = np.zeros((bw, Wt, 4), np.float32)
    body = rounded(bw, bw, int(bw * .36), (205, 208, 212)); top[:, bx0 - ex0:bx0 - ex0 + bw] = body
    bar = rounded(Wt, tube, tube // 2, (226, 230, 236)); top[(bw - tube) // 2:(bw - tube) // 2 + tube] = np.where(bar[..., 3:] > 0, bar, top[(bw - tube) // 2:(bw - tube) // 2 + tube])
    bottom = rounded(bw, bw, int(bw * .36), (24, 24, 26))
    return front[:, ex0:ex1 + 1], side, back[:, (w0 * 0 + back.shape[1] - 1 - ex1):(back.shape[1] - ex0)], top, bottom, (bx0 - ex0, bx1 - ex0), TH, cap

def build_tank(out):
    os.makedirs(out, exist_ok=True)
    f, sd, b, t, bo, (bx0, bx1), TH, cap = tank_views()
    for n, a in [('front', f), ('side', sd), ('back', b), ('top', t), ('bottom', bo)]:
        save(canvas([(a, 0, 0)], a.shape[1], a.shape[0]), f'{out}/{n}.png')

def build_kit(kind, out, dev):
    """tank docks on the device's left (connector) face, bottoms aligned, centred in depth; spout open (up-left)"""
    os.makedirs(out, exist_ok=True)
    F, S, B, T, Bo = dev
    tf, ts, tb, tt, tbo, (bx0, bx1), TH, cap = tank_views(TANK_CAP / KIT_DEV_S); bw = bx1 - bx0 + 1; Wt = tf.shape[1]
    up = TH - H                                       # device top in the kit canvas
    Wk = bx0 + bw + WF                                # spout tip may reach left of the tank body
    Wk = max(Wk, Wt)
    front = canvas([(F, bx0 + bw, up), (tf, 0, 0)], Wk, TH)
    side = canvas([(ts, (D - bw) / 2, 0), (S, 0, up)], D, TH)
    # back (seen from behind): device back on the left, mirrored tank on the right
    back = canvas([(B, Wk - (bx0 + bw + WF), up), (tb, Wk - Wt, 0)], Wk, TH)
    top = canvas([(tt, 0, (D - bw) / 2), (T, bx0 + bw, 0)], Wk, D)
    bottom = canvas([(tbo, bx0, (D - bw) / 2), (Bo, bx0 + bw, 0)], Wk, D)
    for n, c in [('front', front), ('side', side), ('back', back), ('top', top), ('bottom', bottom)]: save(c, f'{out}/{n}.png')
    # geometry for smoothing / re-texturing / the web (canvas px; Matter Lab centres the bbox and scales height to 2)
    a = np.asarray(Image.open(f'{CUT}/../cut/tank_open.png') if False else front)
    m = tf[..., 3] > 127; red = (tf[..., 0] > 180) & (tf[..., 1] < 90) & (tf[..., 2] < 90) & m
    maxrow = int(np.argmax(red.sum(1))); dark = (tf[..., :3].max(2) < 60) & m
    base = int(np.where(dark[:, bx0:bx1].mean(1) > .5)[0].min())
    ys, xs = np.where(m); tip = (int(xs[ys == ys.min()].mean()), int(ys.min()))
    import json
    json.dump({'TH': TH, 'Wk': Wk, 'up': up, 'cap': cap, 'bx0': int(bx0), 'bx1': int(bx1), 'dev_x0': int(bx0 + bw), 'WF': WF, 'D': D, 'RC': RC, 'max_row': int(maxrow), 'base_row': int(base), 'tip': [int(tip[0]), int(tip[1])], 'bw': int(bw), 'TH': int(TH), 'up': int(up), 'cap': int(cap), 'Wk': int(Wk)},
              open(f'{out}/geom.json', 'w'))

if __name__ == '__main__':
    R = sys.argv[1] if len(sys.argv) > 1 else 'matterlab/inputs'
    for k in ['ice', 'clear']:
        dev = build_device(k, f'{R}/{k}_device'); build_kit(k, f'{R}/{k}_kit', dev)
    build_tank(f'{R}/tank'); print('ok', R)
