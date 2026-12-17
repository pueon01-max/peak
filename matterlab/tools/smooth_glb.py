"""Snap a Matter Lab GLB onto its ideal (measured) solid so the sides are flat and the edges evenly rounded.
Keeps Matter Lab's mesh, UVs and baked texture; only vertex positions move (to the nearest point of the ideal
rounded-box surface), then normals are recomputed. Shapes are in the GLB's own units (height = 2)."""
import json, struct, sys, io
import numpy as np
from PIL import Image

def load(p):
    b = open(p, 'rb').read(); jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl])
    o = 20 + jl; bl = struct.unpack('<I', b[o:o + 4])[0]; return j, bytearray(b[o + 8:o + 8 + bl])
def view(j, bin_, i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a['componentType']]
    off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    arr = np.frombuffer(bytes(bin_[off:off + a['count'] * n * np.dtype(dt).itemsize]), dtype=dt).reshape(-1, n) if n > 1 else np.frombuffer(bytes(bin_[off:off + a['count'] * np.dtype(dt).itemsize]), dtype=dt)
    return arr.copy(), off

def sd_rrect(x, z, cx, a, b, r):
    """signed distance to a rounded rectangle centred (cx, 0), half sizes a, b, corner radius r"""
    qx = np.abs(x - cx) - (a - r); qz = np.abs(z) - (b - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - r
def sd_part(p, part):
    """rounded extrusion: cross-section rounded rect, y in [y0, y1], horizontal edges filleted by f"""
    cx, a, b, r, y0, y1, f = part
    d2 = sd_rrect(p[:, 0], p[:, 2], cx, a, b, r)
    ym = (y0 + y1) / 2; hy = (y1 - y0) / 2; dy = np.abs(p[:, 1] - ym) - hy
    wx = d2 + f; wy = dy + f
    return np.hypot(np.maximum(wx, 0), np.maximum(wy, 0)) + np.minimum(np.maximum(wx, wy), 0) - f
def sdf(p, parts): return np.min(np.stack([sd_part(p, q) for q in parts]), 0)

def snap(P, parts, mask, iters=4):
    Q = P.copy(); e = 1e-4
    for _ in range(iters):
        x = Q[mask]; d = sdf(x, parts)
        g = np.stack([(sdf(x + np.array([e, 0, 0]), parts) - sdf(x - np.array([e, 0, 0]), parts)),
                      (sdf(x + np.array([0, e, 0]), parts) - sdf(x - np.array([0, e, 0]), parts)),
                      (sdf(x + np.array([0, 0, e]), parts) - sdf(x - np.array([0, 0, e]), parts))], 1) / (2 * e)
        g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        Q[mask] = x - d[:, None] * g
    return Q

def normals(P, I):
    key = np.round(P, 5); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    tri = I.reshape(-1, 3); fn = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
    acc = np.zeros((inv.max() + 1, 3))
    for k in range(3): np.add.at(acc, inv[tri[:, k]], fn)
    N = acc[inv]; return (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)).astype(np.float32)

def run(src, dst, parts, keep_above=None, maxmove=.09, maxpx=2048, q=86):
    j, bin_ = load(src); prim = j['meshes'][0]['primitives'][0]
    P, po = view(j, bin_, prim['attributes']['POSITION']); I, _ = view(j, bin_, prim['indices'])
    P = P.astype(np.float64)
    d = sdf(P, parts)
    mask = np.abs(d) < maxmove
    if keep_above is not None: mask &= P[:, 1] < keep_above
    Q = snap(P, parts, mask)
    moved = np.linalg.norm(Q - P, axis=1)
    print(src, 'verts', len(P), 'snapped', mask.sum(), 'mean move %.4f max %.4f' % (moved[mask].mean(), moved[mask].max()), 'residual %.5f' % np.abs(sdf(Q[mask], parts)).max())
    N = normals(Q, I.astype(np.int64))
    # write back positions / normals
    pa = j['accessors'][prim['attributes']['POSITION']]; pa['min'] = Q.min(0).tolist(); pa['max'] = Q.max(0).tolist()
    bin_[po:po + Q.size * 4] = Q.astype(np.float32).tobytes()
    _, no = view(j, bin_, prim['attributes']['NORMAL']); bin_[no:no + N.size * 4] = N.tobytes()
    # repack with JPEG textures
    views = j['bufferViews']; imgv = {im['bufferView'] for im in j.get('images', [])}; new = bytearray()
    for i, v in enumerate(views):
        data = bytes(bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        if i in imgv:
            im = Image.open(io.BytesIO(data)).convert('RGB')
            if max(im.size) > maxpx: im.thumbnail((maxpx, maxpx), Image.LANCZOS)
            buf = io.BytesIO(); im.save(buf, 'JPEG', quality=q, optimize=True); data = buf.getvalue()
        while len(new) % 4: new.append(0)
        v['byteOffset'] = len(new); v['byteLength'] = len(data); new += data
    for im in j.get('images', []): im['mimeType'] = 'image/jpeg'
    for n in j['nodes']: n.pop('matrix', None)       # Matter Lab exports a 1.15 node scale; keep every model at its measured size
    while len(new) % 4: new.append(0)
    j['buffers'] = [{'byteLength': len(new)}]
    js = json.dumps(j, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(new)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(new), 0x004E4942) + bytes(new)
    open(dst, 'wb').write(out); print(' ->', dst, len(out))

# measured shapes (GLB units: height 2). px→unit: device 2/1000, tank & kit 2/1261
U = 2 / 1261
DEVICE = [(0.0, .352, .287, .166, -1.0, 1.0, .05)]
TANK_BODY = (-.333 + 197 * U, 118.5 * U, 118.5 * U, 85 * U, -1.0, 1 - 2 * 241 / 1261, .03)
def kit_parts(geom_json):
    import json; g = json.load(open(geom_json)); Uk = 2 / g['TH']; cx = g['Wk'] / 2
    tank = ((g['bx0'] + g['bx1']) / 2 - cx) * Uk; dev = (g['dev_x0'] + g['WF'] / 2 - cx) * Uk
    return [(tank, g['bw'] / 2 * Uk, g['bw'] / 2 * Uk, .36 * g['bw'] * Uk, -1.0, 1 - 2 * g['cap'] / g['TH'], .03),
            (dev, g['WF'] / 2 * Uk, g['D'] / 2 * Uk, g['RC'] * Uk, -1.0, 1 - 2 * g['up'] / g['TH'], .05 * 1000 / g['TH'])]
KIT = kit_parts('matterlab/inputs/ice_kit/geom.json')
if __name__ == '__main__':
    W = 'matterlab/out/'; O = sys.argv[1] if len(sys.argv) > 1 else 'matterlab/out/smooth/'
    for n in ['ice_device', 'clear_device']: run(W + n + '.glb', O + n + '.glb', DEVICE)
    run(W + 'tank.glb', O + 'tank.glb', [TANK_BODY], keep_above=TANK_BODY[5] - .004)
    for n in ['ice_kit', 'clear_kit']: run(W + n + '.glb', O + n + '.glb', KIT, keep_above=KIT[0][5] - .004)
