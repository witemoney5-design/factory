"""Talking Head Anime 3 on CPU, with "flow transfer" to a high-resolution canvas.

THA3 (code MIT, models CC BY 4.0, Pramook Khungurn) works on a 512x512 image; the face is only ~128 px.
Every THA3 stage is "warp the input with a predicted grid change, then blend predicted colour where a
predicted alpha says so". The networks run at 512 as trained; we upsample their grid changes, alphas
and colours and apply them to a 4x canvas (2048 px, = the portrait's native resolution). Warped line
art stays sharp; only pixels the network paints itself (closed eyelid, mouth interior, disocclusions)
come from the 512 output and are soft.

Eyebrow stage: its layer decomposition does not map cleanly to a warp, so we use a residual mask
(where the 128 px eyebrow result differs from the input, take it upsampled; elsewhere keep hi-res).

Images are THA tensors: 1x4xHxW, linear RGB + alpha, range [-1, 1].
"""
import sys, os
THA = "/home/user/anim/neural/src/tha3"
if THA not in sys.path: sys.path.insert(0, THA)
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from tha3.poser.modes.load_poser import load_poser
from tha3.poser.modes.pose_parameters import get_pose_parameters
from tha3.nn.image_processing_util import apply_color_change, apply_grid_change
from tha3.util import numpy_srgb_to_linear, numpy_linear_to_srgb

PP = get_pose_parameters()
NAMES = [PP.get_parameter_name(i) for i in range(PP.get_parameter_count())]
IDX = {n: i for i, n in enumerate(NAMES)}
N_EB, N_FACE = 12, 27



def load_rgba(path, size=None):
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32) / 255.0
    a[a[..., 3] <= 0] = 0
    a[..., :3] = numpy_srgb_to_linear(a[..., :3])
    return torch.from_numpy(a.transpose(2, 0, 1).copy()).unsqueeze(0) * 2 - 1


def to_rgba8(t):
    """THA tensor (1x4xHxW) -> HxWx4 uint8 sRGB, straight alpha."""
    x = ((t[0].float().clamp(-1, 1) + 1) / 2).permute(1, 2, 0).numpy()
    rgb = numpy_linear_to_srgb(np.clip(x[..., :3], 0, 1))
    return np.uint8(np.rint(np.concatenate([rgb, np.clip(x[..., 3:], 0, 1)], -1) * 255))


def up(t, size):
    return F.interpolate(t.float(), size=(size, size), mode="bilinear", align_corners=False)


class Tha3Hires:
    def __init__(self, variant="standard_float", threads=4):
        torch.set_num_threads(threads)
        cwd = os.getcwd(); os.chdir(THA)
        try:
            self.poser = load_poser(variant, torch.device("cpu"))
            self.m = self.poser.get_modules()
        finally:
            os.chdir(cwd)
        self.dtype = self.poser.get_dtype()
        self.variant = variant
        self._dec = None

    def set_image(self, lo, hi=None):
        self.lo = lo.to(self.dtype); self.hi = hi
        self.k = None if hi is None else hi.shape[-1] // 512
        with torch.no_grad():
            self._dec = self.m["eyebrow_decomposer"](self.lo[:, :, 64:192, 192:320])

    @torch.no_grad()
    def pose(self, pose_vec, overlay=None):
        """pose_vec: 45 floats. overlay: optional (RGBA uint8 patch, x0, y0) in hi-canvas px, painted into the
        face-morphed hi canvas before the rotation warp (used for the drawn mouth).
        Returns (lo_rgba_tensor, hi_rgba_tensor or None)."""
        p = torch.tensor(pose_vec, dtype=self.dtype).view(1, -1)
        eb, face, rot = p[:, :N_EB], p[:, N_EB:N_EB + N_FACE], p[:, N_EB + N_FACE:]
        lo = self.lo
        # 1. eyebrows (128 px crop)
        comb = self.m["eyebrow_morphing_combiner"](self._dec[3], self._dec[0], eb)
        E = comb[2]
        # 2. face morpher (192 px crop), forward replicated to expose the iris/mouth grid change
        fm = self.m["face_morpher"]
        I2 = lo[:, :, 32:224, 160:352].clone(); I2[:, :, 32:160, 32:160] = E
        if hasattr(fm, "body"):  # FaceMorpher09 (separable variants)
            feat = fm.body(I2, face)[0]
        else:  # FaceMorpher08 (standard variants)
            feat = I2
            for blk in fm.downsample_blocks: feat = blk(feat)
            n = face.shape[0]; b = fm.args.bottleneck_image_size
            feat = torch.cat([feat, face.view(n, -1, 1, 1).repeat(1, 1, b, b)], dim=1)
            for blk in fm.bottleneck_blocks: feat = blk(feat)
            for blk in fm.upsample_blocks: feat = blk(feat)
        g_im = fm.iris_mouth_grid_change(feat)
        a_im, c_im = fm.iris_mouth_alpha(feat), fm.iris_mouth_color_change(feat)
        a_eye, c_eye = fm.eye_alpha(feat), fm.eye_color_change(feat)
        im1 = apply_color_change(a_im, c_im, apply_grid_change(g_im, I2))
        face_out = apply_color_change(a_eye, c_eye, im1)
        Fl = lo.clone(); Fl[:, :, 32:224, 160:352] = face_out
        # 3. rotator (256) + editor (512)
        half = F.interpolate(Fl, size=(256, 256), mode="bilinear", align_corners=False)
        r = self.m["two_algo_face_body_rotator"](half, rot)
        fw = F.interpolate(r[1], size=(512, 512), mode="bilinear", align_corners=False)
        fg = F.interpolate(r[2], size=(512, 512), mode="bilinear", align_corners=False)
        ed = self.m["editor"](Fl, fw, fg, rot)
        out_lo = ed[0]
        if self.hi is None:
            return out_lo, None
        # ---- flow transfer to the hi canvas ----
        k = self.k; hi = self.hi
        # eyebrow residual mask
        base = lo[:, :, 64:192, 192:320]
        d = (E - base).abs().amax(1, keepdim=True).float()
        msk = ((d - 0.04) / 0.12).clamp(0, 1)
        msk = F.max_pool2d(msk, 3, 1, 1); msk = F.avg_pool2d(msk, 3, 1, 1)
        S2 = hi[:, :, 32 * k:224 * k, 160 * k:352 * k].clone()
        c0 = S2[:, :, 32 * k:160 * k, 32 * k:160 * k]
        mk = up(msk, 128 * k)
        S2[:, :, 32 * k:160 * k, 32 * k:160 * k] = c0 * (1 - mk) + up(E, 128 * k) * mk
        n2 = 192 * k
        im1h = apply_color_change(up(a_im, n2), up(c_im, n2), apply_grid_change(up(g_im, n2), S2))
        face_hi = apply_color_change(up(a_eye, n2), up(c_eye, n2), im1h)
        Fh = hi.clone(); Fh[:, :, 32 * k:224 * k, 160 * k:352 * k] = face_hi
        if overlay is not None:
            patch, x0, y0 = overlay
            ph, pw = patch.shape[:2]
            a = torch.from_numpy(patch[..., 3:].astype(np.float32) / 255).permute(2, 0, 1).unsqueeze(0)
            rgb = numpy_srgb_to_linear(patch[..., :3].astype(np.float32) / 255)
            rgb = torch.from_numpy(np.ascontiguousarray(rgb)).permute(2, 0, 1).unsqueeze(0) * 2 - 1
            reg = Fh[:, 0:3, y0:y0 + ph, x0:x0 + pw]
            Fh[:, 0:3, y0:y0 + ph, x0:x0 + pw] = reg * (1 - a) + rgb * a
        N = 512 * k
        warped = apply_grid_change(up(ed[4], N), Fh)
        out_hi = apply_color_change(up(ed[1], N), up(ed[2], N), warped)
        return out_lo, out_hi


def pose_vector(d):
    v = [0.0] * len(NAMES)
    for n, x in d.items():
        v[IDX[n]] = float(x)
    return v
