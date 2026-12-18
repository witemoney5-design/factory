"""T-069 v2: tell the two men of the handshake plate apart: British khaki (left) and German field grey (right).

SDXL drew both greatcoats the same dull olive grey (Measured: RGB about 46,51,50). Uniform pixels are the dark,
low-chroma ones that are not the blue-grey sky and snow (blue minus red < 15) and not skin (red minus blue > 30; the faces' rows, measured, are also excluded).
Left of the split line they are warmed toward khaki, right of it they lose their colour toward a grey green.
A generated image only; never applied to the archival photograph.

    python field_grey.py in.png out.png <split_x in 768-px coordinates> [face_y0 face_y1] [vmax]
"""
import sys
import cv2
import numpy as np


def field_grey(src, dst, split, faces=(250, 335), vmax=0.62):
    rgb = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    h, w = rgb.shape[:2]; k = w / 768
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    v = rgb.max(-1)
    uni = ((b - r) < 15 / 255) & ((r - b) < 30 / 255) & (v < vmax)
    uni[int(faces[0] * k):int(faces[1] * k)] = False  # both faces sit in this band: never tint skin
    m = cv2.GaussianBlur(uni.astype(np.float32), (0, 0), 1.5 * k)[..., None]
    xx = np.arange(w, dtype=np.float32)[None, :, None]
    right = np.clip((xx - split * k) / (10 * k) + 0.5, 0, 1)
    lum = (0.3 * r + 0.59 * g + 0.11 * b)[..., None]
    khaki = rgb * np.array([1.14, 1.05, 0.84], np.float32)        # olive drab / khaki
    grey = lum * np.array([0.86, 1.0, 1.0], np.float32) * 1.08    # feldgrau: cool grey green (reads grey against the blue snow)
    tgt = khaki * (1 - right) + grey * right
    out = rgb * (1 - m) + tgt * m
    cv2.imwrite(dst, cv2.cvtColor(np.clip(out * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    return float(m.mean())


if __name__ == "__main__":
    a = sys.argv[1:]
    kw = {}
    if len(a) >= 5: kw["faces"] = (int(a[3]), int(a[4]))
    if len(a) >= 6: kw["vmax"] = float(a[5])
    print(field_grey(a[0], a[1], float(a[2]), **kw))
