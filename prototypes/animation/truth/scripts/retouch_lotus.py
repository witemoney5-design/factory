"""T-069 v2: retouch Lotus's trench pick to canon (lotus-production identity: green iris, hidden eye never shows).

The generated iris came out pale (saturation ~0.15, green share 0.0 in the identity gate's eye box, whose coloured
pixels were the pink eyelid lines), and a white highlight under her fringe can read as a second eye. This:
  1. re-saturates the iris pixels (green hues only, inside an ellipse at the measured iris) to the canon portrait's green;
  2. paints out the white highlight under the fringe (OpenCV inpaint from the surrounding skin).
Coordinates are measured on the 768x1344 generation; other sizes are scaled (k = width / 768).

    python retouch_lotus.py in.png out.png [in2.png out2.png ...]
"""
import sys
import cv2
import numpy as np

IRIS = (368, 391, 33, 37)     # centre x, y, radius x, y (768 px frame)
GLINT = (483, 452, 22, 16)    # white highlight under the fringe


def retouch(src, dst):
    bgr = cv2.imread(src); h, w = bgr.shape[:2]; k = w / 768
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy, rx, ry = [v * k for v in IRIS]
    e = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    soft = np.clip((1.15 - e) / 0.3, 0, 1)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)  # H 0-180, S, V 0-255
    hue, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    iris = soft * ((hue > 50) & (hue < 185) & (v > 0.18) & ~((v > 0.9) & (s < 0.12))).astype(np.float32)
    iris = cv2.GaussianBlur(iris, (0, 0), 1.2 * k)
    s2 = np.clip(0.2 + s * 1.2, 0.3, 0.45)   # canon portrait iris (Measured): hue ~128, saturation 0.27-0.42
    h2 = 0.4 * hue + 0.6 * 128.0
    v2 = v * 0.9
    hsv[..., 0] = (hue * (1 - iris) + h2 * iris) / 2
    hsv[..., 1] = (s * (1 - iris) + s2 * iris) * 255
    hsv[..., 2] = (v * (1 - iris) + v2 * iris) * 255
    out = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    gx, gy, grx, gry = [v * k for v in GLINT]
    g = (((xx - gx) / grx) ** 2 + ((yy - gy) / gry) ** 2 < 1) & (out.mean(-1) > 225)
    m = cv2.dilate(g.astype(np.uint8) * 255, np.ones((5, 5), np.uint8), iterations=max(1, int(k)))
    out = cv2.inpaint(out, m, 6 * k, cv2.INPAINT_TELEA)
    cv2.imwrite(dst, out)
    return int(iris.sum()), int((m > 0).sum())


if __name__ == "__main__":
    a = sys.argv[1:]
    for s_, d_ in zip(a[::2], a[1::2]):
        print(d_, retouch(s_, d_))
