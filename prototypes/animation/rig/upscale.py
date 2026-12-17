"""CPU upscaler: Real-ESRGAN anime models (BSD-3-Clause, github.com/xinntao/Real-ESRGAN).

The two network definitions are re-implemented here (a few lines each) so no extra package is needed;
the weights are the official release files:
  RealESRGAN_x4plus_anime_6B.pth  (RRDBNet, 6 blocks)   sha256 f872d837...
  realesr-animevideov3.pth        (SRVGGNetCompact)      sha256 b8a83768...
Upscaling is local (finite receptive field), so a crop upscaled with a margin of >= 16 source pixels
gives the same pixels inside as the full image would: part variants can be upscaled crop by crop.
"""
import os
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

MODELS = Path(os.environ.get("RIG_MODELS", "/home/user/anim/rig/models"))


class RDB(nn.Module):
    def __init__(self, nf=64, gc=32):
        super().__init__()
        self.conv1 = nn.Conv2d(nf, gc, 3, 1, 1); self.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
        self.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1); self.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
        self.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1); self.lrelu = nn.LeakyReLU(0.2, True)

    def forward(self, x):
        x1 = self.lrelu(self.conv1(x)); x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
        x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1))); x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
        return self.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x


class RRDB(nn.Module):
    def __init__(self, nf=64, gc=32):
        super().__init__(); self.rdb1 = RDB(nf, gc); self.rdb2 = RDB(nf, gc); self.rdb3 = RDB(nf, gc)

    def forward(self, x):
        return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x


class RRDBNet(nn.Module):
    def __init__(self, nb=6, nf=64, gc=32):
        super().__init__()
        self.conv_first = nn.Conv2d(3, nf, 3, 1, 1); self.body = nn.Sequential(*[RRDB(nf, gc) for _ in range(nb)])
        self.conv_body = nn.Conv2d(nf, nf, 3, 1, 1); self.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1); self.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
        self.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1); self.conv_last = nn.Conv2d(nf, 3, 3, 1, 1); self.lrelu = nn.LeakyReLU(0.2, True)

    def forward(self, x):
        feat = self.conv_first(x); feat = feat + self.conv_body(self.body(feat))
        feat = self.lrelu(self.conv_up1(F.interpolate(feat, scale_factor=2, mode="nearest")))
        feat = self.lrelu(self.conv_up2(F.interpolate(feat, scale_factor=2, mode="nearest")))
        return self.conv_last(self.lrelu(self.conv_hr(feat)))


class SRVGGNetCompact(nn.Module):
    def __init__(self, nf=64, nconv=16, scale=4):
        super().__init__(); self.scale = scale
        body = [nn.Conv2d(3, nf, 3, 1, 1), nn.PReLU(num_parameters=nf)]
        for _ in range(nconv): body += [nn.Conv2d(nf, nf, 3, 1, 1), nn.PReLU(num_parameters=nf)]
        body += [nn.Conv2d(nf, 3 * scale * scale, 3, 1, 1)]
        self.body = nn.ModuleList(body); self.upsampler = nn.PixelShuffle(scale)

    def forward(self, x):
        out = x
        for m in self.body: out = m(out)
        return self.upsampler(out) + F.interpolate(x, scale_factor=self.scale, mode="nearest")


_net = {}


def net(kind="anime6b"):
    if kind not in _net:
        torch.set_num_threads(os.cpu_count())
        if kind == "anime6b":
            m = RRDBNet(); sd = torch.load(MODELS / "RealESRGAN_x4plus_anime_6B.pth", map_location="cpu", weights_only=True)["params_ema"]
        else:
            m = SRVGGNetCompact(); sd = torch.load(MODELS / "realesr-animevideov3.pth", map_location="cpu", weights_only=True)["params"]
        m.load_state_dict(sd); m.eval(); _net[kind] = m
    return _net[kind]


def upscale4(img, kind="anime6b", tile=384, pad=16):
    """4x upscale of an RGB PIL image, tiled (tile + pad overlap) so memory stays small."""
    m = net(kind)
    a = torch.from_numpy(np.asarray(img.convert("RGB")).astype(np.float32) / 255).permute(2, 0, 1)[None]
    _, _, H, W = a.shape
    out = torch.zeros(1, 3, H * 4, W * 4)
    with torch.inference_mode():
        for y in range(0, H, tile):
            for x in range(0, W, tile):
                y0, x0, y1, x1 = max(0, y - pad), max(0, x - pad), min(H, y + tile + pad), min(W, x + tile + pad)
                o = m(a[:, :, y0:y1, x0:x1])
                ty1, tx1 = min(H, y + tile), min(W, x + tile)
                out[:, :, y * 4:ty1 * 4, x * 4:tx1 * 4] = o[:, :, (y - y0) * 4:(ty1 - y0) * 4, (x - x0) * 4:(tx1 - x0) * 4]
    return Image.fromarray((out[0].clamp(0, 1).permute(1, 2, 0).numpy() * 255 + 0.5).astype(np.uint8))


def upscale_to(img, size, kind="anime6b"):
    """Upscale 4x with the network, then Lanczos down to `size` (w, h). Aspect must match."""
    return upscale4(img, kind).resize(size, Image.LANCZOS)


if __name__ == "__main__":
    import sys, time
    t = time.time(); im = Image.open(sys.argv[1]); s = float(sys.argv[3]) if len(sys.argv) > 3 else 4
    up = upscale4(im); up = up.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS) if s != 4 else up
    up.save(sys.argv[2]); print(f"upscaled {im.size} -> {up.size} in {time.time() - t:.1f}s")
