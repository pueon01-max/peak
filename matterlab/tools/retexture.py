"""Re-texture the (smoothed) Matter Lab device so the surface reads as one clean, continuous skin:
a perimeter 'label' wrap built from the same Matter Lab input views (front photo, 360° render back / connector face),
a continuous black-glass display that wraps the rounded corners, and planar top / bottom caps.
Matter Lab's mesh is kept; only UVs + texture are rebuilt.  Kits: the device part gets the same skin, the tank keeps its own."""
import json, struct, sys, io, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_inputs as BI

A, Bh, R = .351, .286, .166          # device half width / half depth / corner radius (device GLB units, height 2)
PXU = 500                            # px per unit (1000 px = body height)
P = 4 * (A - R) + 4 * (Bh - R) + 2 * math.pi * R
WP = int(round(P * PXU)); HB = 1000; CAPY = HB + 8; HA = CAPY + 287 + 8
FW, DW = 352, 287

def body_crop(path, w, h):
    a = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32)
    m = a[..., 3] > 128; ys = np.where(m.any(1))[0]; xs = np.where(m.any(0))[0]
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)

def faces(kind):
    d = f'matterlab/inputs/{kind}_device'
    col = np.array(BI.COL[kind], np.float32)
    F = body_crop(f'{d}/front.png', FW, HB)
    # the photo's display wrap (dark strip at the right) is drawn by the continuous glass panel instead
    c0 = int(FW * .70)
    ref = np.median(F[:, int(FW * .45):int(FW * .66), :3], 1)                    # per-row body colour
    ramp = np.linspace(1, .93, FW - c0)[None, :, None]
    F[:, c0:, :3] = ref[:, None, :] * ramp
    k = 9; F[:, c0 - k:c0 + k, :3] = cv2.GaussianBlur(F[:, c0 - 2 * k:c0 + 2 * k, :3], (0, 0), 4)[:, k:3 * k]
    Bk = body_crop(f'{d}/back.png', FW, HB)
    Lf = BI.recolor(cv2.resize(BI.rgba('matterlab/cut/gif_tankface.png'), (DW, HB), interpolation=cv2.INTER_AREA), tuple(col))
    # connector face: keep its black panel clean (render reflections were recoloured as thin body-colour lines)
    lum = Lf[..., :3].mean(2); dark = (lum < 60).astype(np.uint8)
    n, lb, st, _ = cv2.connectedComponentsWithStats(dark); big = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
    cnts, _ = cv2.findContours((lb == big).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pm = np.zeros_like(dark); cv2.drawContours(pm, cnts, -1, 1, -1); pm = cv2.erode(pm, np.ones((5, 5), np.uint8))
    sat = Lf[..., :3].max(2) - Lf[..., :3].min(2)
    fix = (pm > 0) & (sat > 25) & (lum > 60) & (lum < 225)
    Lf[..., :3][fix] = (12, 13, 15)
    T = body_crop(f'{d}/top.png', FW, DW); Bo = body_crop(f'{d}/bottom.png', FW, DW)
    return F, Bk, Lf, T, Bo, col

def perim(s):
    """perimeter parameter -> point (x, z) and outward normal; s=0 at the connector (left) face centre, running toward the front"""
    s = s % P; segs = []
    fl = Bh - R; fa = 2 * (A - R); fb = 2 * (Bh - R); arc = math.pi * R / 2
    # piecewise: left half, corner LF, front, corner FR, right, corner RB, back, corner BL, left half
    L = [fl, arc, fa, arc, fb, arc, fa, arc, fl]
    i = 0
    while i < len(L) - 1 and s > L[i]: s -= L[i]; i += 1
    if i == 0: return (-A, s, -1, 0)
    if i == 1: t = s / R; c = (-(A - R), Bh - R); ang = math.pi - t; return (c[0] + R * math.cos(ang), c[1] + R * math.sin(ang), math.cos(ang), math.sin(ang))
    if i == 2: return (-(A - R) + s, Bh, 0, 1)
    if i == 3: t = s / R; c = (A - R, Bh - R); ang = math.pi / 2 - t; return (c[0] + R * math.cos(ang), c[1] + R * math.sin(ang), math.cos(ang), math.sin(ang))
    if i == 4: return (A, (Bh - R) - s, 1, 0)
    if i == 5: t = s / R; c = (A - R, -(Bh - R)); ang = -t; return (c[0] + R * math.cos(ang), c[1] + R * math.sin(ang), math.cos(ang), math.sin(ang))
    if i == 6: return ((A - R) - s, -Bh, 0, -1)
    if i == 7: t = s / R; c = (-(A - R), -(Bh - R)); ang = -math.pi / 2 - t; return (c[0] + R * math.cos(ang), c[1] + R * math.sin(ang), math.cos(ang), math.sin(ang))
    return (-A, -(Bh - R) + s, -1, 0)

def s_of(x, z):
    """nearest perimeter parameter for points (vectorised by brute force on a fine table)"""
    return np.interp(0, [0], [0])
S_TAB = np.linspace(0, P, 6000, endpoint=False); XZ_TAB = np.array([perim(s)[:2] for s in S_TAB])
def s_near(x, z):
    out = np.empty(len(x))
    for i0 in range(0, len(x), 4000):
        d = (x[i0:i0 + 4000, None] - XZ_TAB[None, :, 0]) ** 2 + (z[i0:i0 + 4000, None] - XZ_TAB[None, :, 1]) ** 2
        out[i0:i0 + 4000] = S_TAB[d.argmin(1)]
    return out

PANEL_X = .165; PANEL_Y = (.775, -.775)  # glass panel: from x=.165 on the front, round the display side, to x=.165 on the back
def wrap_texture(F, Bk, Lf, col):
    W = np.zeros((HB, WP, 3), np.float32); pan = np.zeros(WP, bool)
    for i in range(WP):
        x, z, nx, nz = perim((i + .5) / WP * P)
        w = np.array([max(nz, 0), max(nx, 0), max(-nz, 0), max(-nx, 0)], float) ** 3; w /= w.sum()
        c = np.zeros((HB, 3), np.float32)
        if w[0] > 0: c += w[0] * F[:, min(FW - 1, int((x + A) / (2 * A) * FW)), :3]
        if w[1] > 0: c += w[1] * (col * (.9 + .06 * nz))[None, :]
        if w[2] > 0: c += w[2] * Bk[:, min(FW - 1, int((A - x) / (2 * A) * FW)), :3]
        if w[3] > 0: c += w[3] * Lf[:, min(DW - 1, int((z + Bh) / (2 * Bh) * DW)), :3]
        W[:, i] = c
        pan[i] = (nx > 0 and x >= PANEL_X) or (nx > .98)
    # black glass panel, rounded ends, soft vertical sheen
    cols = np.where(pan)[0]; p0, p1 = cols.min(), cols.max()
    y0 = int((1 - PANEL_Y[0]) / 2 * HB); y1 = int((1 - PANEL_Y[1]) / 2 * HB)
    m = Image.new('L', (WP, HB), 0); rr = int(.16 * PXU)
    ImageDraw.Draw(m).rounded_rectangle([p0, y0, p1, y1], rr, fill=255); m = np.asarray(m.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)[..., None] / 255
    glass = np.zeros_like(W); g = np.linspace(0, 1, p1 - p0 + 1)
    sheen = 10 + 26 * np.exp(-((g - .32) / .08) ** 2) + 10 * np.exp(-((g - .78) / .05) ** 2)
    glass[:, p0:p1 + 1] = np.stack([sheen * .9, sheen * .95, sheen * 1.1], 1)[None]
    W = W * (1 - m) + glass * m
    return np.clip(W, 0, 255), (p0, p1, y0, y1)

def atlas(kind):
    F, Bk, Lf, T, Bo, col = faces(kind)
    W, pan = wrap_texture(F, Bk, Lf, col)
    At = np.zeros((HA, WP, 3), np.float32); At[:HB] = W
    bg = col * .9; At[HB:] = bg
    def put(img, x0):
        a = img[..., 3:] / 255; At[CAPY:CAPY + DW, x0:x0 + FW] = img[..., :3] * a + At[CAPY:CAPY + DW, x0:x0 + FW] * (1 - a)
    put(T, 0); put(Bo, 360)
    return Image.fromarray(np.clip(At, 0, 255).astype(np.uint8)), pan

# ---------- glTF io ----------
def load(p):
    b = open(p, 'rb').read(); jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl]); o = 20 + jl; bl = struct.unpack('<I', b[o:o + 4])[0]; return j, b[o + 8:o + 8 + bl]
def acc(j, bin_, i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a['componentType']]; off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    r = np.frombuffer(bin_, dtype=dt, count=a['count'] * n, offset=off); return (r.reshape(-1, n) if n > 1 else r).copy()
def image_bytes(j, bin_, k):
    v = j['bufferViews'][j['images'][k]['bufferView']]; return bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]

def device_uv(P3, I, to_local=lambda p: p):
    """returns new (vertex index map, uv, triangles) for a device-shaped surface"""
    L = to_local(P3)
    tri = I.reshape(-1, 3)
    fn = np.cross(L[tri[:, 1]] - L[tri[:, 0]], L[tri[:, 2]] - L[tri[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    region = np.where(fn[:, 1] > .6, 1, np.where(fn[:, 1] < -.6, 2, 0))
    s = s_near(L[:, 0], L[:, 2])
    u_side = s / P; v_side = (1 - L[:, 1]) / 2 * HB / HA
    keys = {}; verts = []; uvs = []; newtri = np.zeros_like(tri)
    for t in range(len(tri)):
        rg = region[t]; ids = tri[t]
        if rg == 0:
            us = u_side[ids].copy(); shift = (us.max() - us.min()) > .5
            moved = (us < .5) & shift
            if shift: us = np.where(moved, us + 1, us)
        for c in range(3):
            vi = ids[c]
            if rg == 0: uv = (us[c], v_side[vi]); key = (vi, 0, bool(moved[c]))
            else:
                x, z = L[vi, 0], L[vi, 2]
                px = (x + A) / (2 * A) * FW + (0 if rg == 1 else 360)
                py = CAPY + ((z + Bh) / (2 * Bh) if rg == 1 else (Bh - z) / (2 * Bh)) * DW
                uv = (px / WP, py / HA); key = (vi, rg, False)
            if key not in keys: keys[key] = len(verts); verts.append(vi); uvs.append(uv)
            newtri[t, c] = keys[key]
    return np.array(verts), np.array(uvs, np.float32), newtri

def write_glb(dst, prims, images, materials):
    """prims: list of dict(pos, nrm, uv, idx, material); images: list of PIL; materials: list of material dicts (texture index given)"""
    bin_ = bytearray(); bvs = []; accs = []
    def add(arr, target=None, typ='VEC3', comp=5126, minmax=False):
        while len(bin_) % 4: bin_.append(0)
        off = len(bin_); data = arr.tobytes(); bin_.extend(data)
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(data)}
        if target: bv['target'] = target
        bvs.append(bv); a = {'bufferView': len(bvs) - 1, 'componentType': comp, 'count': len(arr), 'type': typ}
        if minmax: a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        accs.append(a); return len(accs) - 1
    mesh = {'primitives': []}
    for p in prims:
        mesh['primitives'].append({'attributes': {'POSITION': add(p['pos'].astype(np.float32), 34962, minmax=True), 'NORMAL': add(p['nrm'].astype(np.float32), 34962), 'TEXCOORD_0': add(p['uv'].astype(np.float32), 34962, 'VEC2')},
                                   'indices': add(p['idx'].astype(np.uint32).ravel(), 34963, 'SCALAR', 5125), 'material': p['material']})
    imgs = []
    for im in images:
        buf = io.BytesIO(); im.convert('RGB').save(buf, 'JPEG', quality=88, optimize=True); data = buf.getvalue()
        while len(bin_) % 4: bin_.append(0)
        bvs.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data)}); bin_.extend(data); imgs.append({'bufferView': len(bvs) - 1, 'mimeType': 'image/jpeg'})
    while len(bin_) % 4: bin_.append(0)
    j = {'asset': {'version': '2.0', 'generator': 'Matter Lab + peak retexture'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': 'front', 'mesh': 0}], 'meshes': [mesh],
         'accessors': accs, 'bufferViews': bvs, 'buffers': [{'byteLength': len(bin_)}], 'images': imgs,
         'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 33071}], 'textures': [{'sampler': 0, 'source': i} for i in range(len(imgs))], 'materials': materials,
         'extensionsUsed': sorted({e for m in materials for e in m.get('extensions', {})})}
    js = json.dumps(j, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)
    open(dst, 'wb').write(out); print(' ->', dst, len(out))

def mat_from(src_mat, tex):
    m = json.loads(json.dumps(src_mat)); m['pbrMetallicRoughness']['baseColorTexture'] = {'index': tex}
    if 'emissiveTexture' in m: m['emissiveTexture'] = {'index': tex}
    return m

def device(kind, src, dst):
    j, bin_ = load(src); pr = j['meshes'][0]['primitives'][0]
    P3 = acc(j, bin_, pr['attributes']['POSITION']).astype(np.float64); N = acc(j, bin_, pr['attributes']['NORMAL']); I = acc(j, bin_, pr['indices']).astype(np.int64)
    img, pan = atlas(kind); img.save(f'matterlab/out/smooth/{kind}_atlas.jpg', quality=88)
    vi, uv, tri = device_uv(P3, I)
    write_glb(dst, [dict(pos=P3[vi], nrm=N[vi], uv=uv, idx=tri, material=0)], [img], [mat_from(j['materials'][0], 0)])
    return pan

_g = json.load(open('matterlab/inputs/ice_kit/geom.json'))
U = 2 / _g['TH']; KDX = (_g['dev_x0'] + _g['WF'] / 2 - _g['Wk'] / 2) * U; KTOP = 1 - 2 * _g['up'] / _g['TH']; KS = 1 / ((KTOP + 1) / 2)   # kit device part: centre x, top y, scale to device units
def kit(kind, src, dst):
    j, bin_ = load(src); pr = j['meshes'][0]['primitives'][0]
    P3 = acc(j, bin_, pr['attributes']['POSITION']).astype(np.float64); N = acc(j, bin_, pr['attributes']['NORMAL']); UV0 = acc(j, bin_, pr['attributes']['TEXCOORD_0']); I = acc(j, bin_, pr['indices']).astype(np.int64)
    tri = I.reshape(-1, 3); cen = P3[tri].mean(1)
    seam = KDX - _g['WF'] / 2 * U
    dev = (cen[:, 0] > seam + .004) & (cen[:, 1] < KTOP + .002)
    ymid = (KTOP - 1) / 2
    to_local = lambda p: np.stack([(p[:, 0] - KDX) * KS, (p[:, 1] - ymid) * KS, p[:, 2] * KS], 1)
    img, _ = atlas(kind)
    vi, uv, ntri = device_uv(P3, tri[dev].ravel(), to_local)
    # tank part keeps the Matter Lab texture
    tt = tri[~dev]; used = np.unique(tt); remap = -np.ones(len(P3), np.int64); remap[used] = np.arange(len(used))
    old = Image.open(io.BytesIO(image_bytes(j, bin_, 0))).convert('RGB')
    if max(old.size) > 2048: old.thumbnail((2048, 2048), Image.LANCZOS)
    write_glb(dst, [dict(pos=P3[vi], nrm=N[vi], uv=uv, idx=ntri, material=0), dict(pos=P3[used], nrm=N[used], uv=UV0[used], idx=remap[tt], material=1)],
              [img, old], [mat_from(j['materials'][0], 0), mat_from(j['materials'][0], 1)])

if __name__ == '__main__':
    S = 'matterlab/out/smooth/'; O = sys.argv[1] if len(sys.argv) > 1 else 'models/'
    import os; os.makedirs(O, exist_ok=True)
    for k in ['ice', 'clear']:
        pan = device(k, S + f'{k}_device.glb', O + f'{k}_device.glb'); print(k, 'panel px', pan, 'P', P, 'WP', WP)
        kit(k, S + f'{k}_kit.glb', O + f'{k}_kit.glb')
