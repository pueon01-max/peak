"""Re-encode GLB textures as JPEG (≤ max px) to shrink Matter Lab exports for the web."""
import json, struct, sys, io
from PIL import Image
def pack(src, dst, maxpx=2048, q=86):
    b = open(src, 'rb').read()
    jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl])
    o = 20 + jl; bl = struct.unpack('<I', b[o:o + 4])[0]; bin_ = b[o + 8:o + 8 + bl]
    views = j['bufferViews']; img_views = {im['bufferView'] for im in j.get('images', [])}
    new = bytearray(); remap = {}
    for i, v in enumerate(views):
        data = bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        if i in img_views:
            im = Image.open(io.BytesIO(data)).convert('RGB')
            if max(im.size) > maxpx: im.thumbnail((maxpx, maxpx), Image.LANCZOS)
            buf = io.BytesIO(); im.save(buf, 'JPEG', quality=q, optimize=True, progressive=False); data = buf.getvalue()
        while len(new) % 4: new.append(0)
        v['byteOffset'] = len(new); v['byteLength'] = len(data); new += data
    for im in j.get('images', []): im['mimeType'] = 'image/jpeg'
    while len(new) % 4: new.append(0)
    j['buffers'] = [{'byteLength': len(new)}]
    js = json.dumps(j, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(new)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(new), 0x004E4942) + bytes(new)
    open(dst, 'wb').write(out); print(dst, len(b), '->', len(out))
if __name__ == '__main__':
    pack(sys.argv[1], sys.argv[2])
