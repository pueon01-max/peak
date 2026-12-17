"""White-background product cutout -> RGBA PNG (tight crop). Glass-safe: close gaps, flood background from border, fill holes."""
import cv2, numpy as np, sys
def run(src, dst, thr=14, close=5):
    im = cv2.imread(src); H, W = im.shape[:2]
    d = 255 - im.min(2).astype(np.int16)              # darkness vs white
    sat = (im.max(2).astype(np.int16) - im.min(2))
    fg = ((d > thr) | (sat > 12)).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close))
    fgc = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k)
    # flood background from border on the non-foreground mask
    bg = (fgc == 0).astype(np.uint8)
    ff = np.zeros((H + 2, W + 2), np.uint8); outside = np.zeros_like(bg)
    lab_n, lab = cv2.connectedComponents(bg)
    border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    for l in border: outside[lab == l] = 1
    mask = (outside == 0).astype(np.uint8) * 255
    # keep largest components (drop specks)
    n, lb, st, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros_like(mask)
    big = st[1:, cv2.CC_STAT_AREA].max()
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > big * 0.02: keep[lb == i] = 255
    mask = cv2.GaussianBlur(keep, (3, 3), 0)
    ys, xs = np.where(mask > 128); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    rgba = np.dstack([im, mask])[y0:y1 + 1, x0:x1 + 1]
    cv2.imwrite(dst, rgba); print(dst, rgba.shape)
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], *(int(a) for a in sys.argv[3:]))
