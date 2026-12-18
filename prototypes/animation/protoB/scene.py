"""Prototype B scene director: per-frame motion of the book, the cover, the forearm and hand, shadows and camera,
plus the performance-track overrides that go with the action (gaze down to the book and back, chin down, lowered lids).

  python3 -m prototypes.animation.protoB.scene <rigdir> <track.json> --out-track <track-b.json>

Reads <rigdir>/annot.json (geometry measured on the base frame, rig pixels) and writes <rigdir>/scene.json (read by
RigPlayerB in the Remotion project) and the directed track. Pure numpy; deterministic.

Geometry (all Assumptions, tuned by eye on the base frame):
- The book's top face is the quad `book` (4 image points: far-left, far-right, near-right, near-left). A homography
  maps book coordinates (u across, v from far to near edge, both 0..1) to the image. Height above the book top is
  drawn straight up on screen, scaled by the local book width and `up_k` (cosine of the camera's elevation).
- The cover turns about the hinge edge (`hinge`: "left" or "right" in image space), lands on the table on the other
  side (dropping `thick`, the book thickness in book widths).
- The forearm + hand is one rigid part: rotation and a small scale (foreshortening as it lifts) about a fixed elbow
  (`elbow_follow` 0). The elbow is a disc that stays in the static frame and is also the top of the arm part, so the
  joint has no seam when the forearm turns about the disc centre. (`elbow_follow` > 0 slides the elbow; a weight map
  on the body then moves the upper arm with it.)
"""
import argparse, json, math
from pathlib import Path
import numpy as np


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    return ease((t - t0) / max(1e-6, t1 - t0))


def homography(src, dst):
    """3x3 H with dst ~ H @ src for 4 point pairs (DLT)."""
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u]); A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, _, Vt = np.linalg.svd(np.asarray(A, float)); H = Vt[-1].reshape(3, 3)
    return H / H[2, 2]


def colmajor(M):
    return [round(float(v), 7) for v in np.asarray(M, float).T.reshape(-1)]


UNIT = [(0, 0), (1, 0), (1, 1), (0, 1)]


class Book:
    def __init__(self, a):
        self.q = np.asarray(a["book"], float)                    # far-left, far-right, near-right, near-left
        self.H = homography(UNIT, self.q)
        self.hinge = a.get("hinge", "right"); self.up_k = a.get("up_k", 0.8); self.thick = a.get("thick", 0.1)
        self.light = np.asarray(a.get("light_uv", [0.35, -0.15]), float)  # shadow shift (book units) per unit height

    def img(self, u, v, z=0.0):
        p = self.H @ np.array([u, v, 1.0]); p = p[:2] / p[2]
        w = np.linalg.norm((self.H @ [1, v, 1])[:2] / (self.H @ [1, v, 1])[2] - (self.H @ [0, v, 1])[:2] / (self.H @ [0, v, 1])[2])
        return p + np.array([0.0, -z * w * self.up_k])

    def cover_pt(self, s, v, th):
        """Book-space position (u, v, z) of cover texture point (s, v) at hinge angle th (radians). Texture s = u when closed."""
        uh = 1.0 if self.hinge == "right" else 0.0
        d = abs(s - uh); sg = -1.0 if self.hinge == "right" else 1.0   # direction from hinge toward the free edge
        u = uh + sg * d * math.cos(th); z = d * math.sin(th)
        drop = self.thick * ramp(th, math.pi * 0.55, math.pi)          # lands on the table beside the book
        return u, v, z - drop

    def cover_quad(self, th):
        return [self.img(*self.cover_pt(s, v, th)) for s, v in UNIT]

    def shadow_quad(self, th):
        out = []
        for s, v in UNIT:
            u, v2, z = self.cover_pt(s, v, th); z = max(0.0, z)
            out.append(self.img(u + self.light[0] * z, v2 + self.light[1] * z, 0.0))
        return out

    def free_edge(self, v, th, inset=0.06):
        uh = 1.0 if self.hinge == "right" else 0.0
        s = (0.0 + inset) if self.hinge == "right" else (1.0 - inset)
        return self.img(*self.cover_pt(s, v, th))


class Arm:
    def __init__(self, a):
        self.e0 = np.asarray(a["elbow"], float); self.h0 = np.asarray(a["hand"], float)
        self.follow = a.get("elbow_follow", 0.3); self.smin, self.smax = a.get("arm_scale", [0.92, 1.08])

    def solve(self, H):
        """Similarity (rotation phi, scale s about the elbow, elbow moved to E) taking h0 to H exactly."""
        E = self.e0 + self.follow * (H - self.h0)
        v0 = self.h0 - self.e0; v1 = H - E
        phi = math.atan2(v1[1], v1[0]) - math.atan2(v0[1], v0[0])
        s = float(np.clip(np.linalg.norm(v1) / np.linalg.norm(v0), self.smin, self.smax))
        R = np.array([[math.cos(phi), -math.sin(phi)], [math.sin(phi), math.cos(phi)]]) * s
        if self.follow > 0: E = H - R @ v0                              # the elbow takes up whatever the scale clamp left
        # with a fixed elbow (follow 0) a clamped scale leaves the hand slightly short of the target
        M = np.eye(3); M[:2, :2] = R; M[:2, 2] = E - R @ self.e0       # src -> dst
        return M, E - self.e0, phi, s


def directed(a, track, frames_look, fps):
    """Gaze down to the book and back, chin down while looking down, extra blink on the look-up, expressions."""
    tr = json.loads(json.dumps(track))
    dur = tr["duration_s"]; look = lambda t: frames_look[min(len(frames_look) - 1, int(round(t * fps)))]
    gx, gy = a.get("gaze_down", [0.0, -0.85])
    keep = [g for g in tr["gaze"]]
    out = []
    t = 0.0
    while t <= dur + 1e-6:
        L = look(t)
        # original gaze (micro-saccades, look-aways) scaled down while looking at the book
        cam = [g for g in keep if g["t"] <= t]; cx, cy = (cam[-1]["x"], cam[-1]["y"]) if cam else (0.0, 0.0)
        if L > 0.01: cx, cy = cx * 0.15, cy * 0.15   # the book holds her eyes; scripted look-aways only when free
        out.append({"t": round(t, 3), "x": round(cx * (1 - L) + gx * L, 3), "y": round(cy * (1 - L) + gy * L, 3), "kind": "directed"})
        t += 1 / fps
    tr["gaze"] = out
    hk = tr["head"]; heads = []
    def head_at(t):
        i = max([j for j, k in enumerate(hk) if k["t"] <= t], default=0); k0 = hk[i]; k1 = hk[min(i + 1, len(hk) - 1)]
        u = ease((t - k0["t"]) / max(1e-3, k1["t"] - k0["t"])) if k1 is not k0 else 0
        return {c: k0[c] + (k1[c] - k0[c]) * u for c in ("yaw", "pitch", "roll")}
    t = 0.0
    while t <= dur + 1e-6:
        h = head_at(t); L = look(t)
        # slow sway keeps the face alive through long holds (visual QC measured 5 s of static face on v3/v4)
        sw = a.get("sway_deg", 1.4)
        heads.append({"t": round(t, 3), "yaw": round(h["yaw"] + a.get("yaw_down", 2.0) * L + sw * math.sin(2 * math.pi * t / 3.3), 3),
                      "pitch": round(h["pitch"] + a.get("pitch_down", 7.0) * L + 0.5 * sw * math.sin(2 * math.pi * t / 2.7 + 0.8), 3),
                      "roll": round(h["roll"] + a.get("roll_down", 1.5) * L + 0.8 * sw * math.sin(2 * math.pi * t / 4.1 + 1.3), 3)})
        t += 0.1
    tr["head"] = heads
    for bt in a.get("extra_blinks", []):
        tr["blinks"].append({"t": bt, "dur": 0.15})
    tr["blinks"] = sorted([b for b in tr["blinks"] if not any(abs(b["t"] - x) < 0.35 and b["t"] != x for x in a.get("extra_blinks", []))], key=lambda b: b["t"])
    if a.get("expression"): tr["expression"] = a["expression"]
    tr["gesture"] = [{"t": 0.0, "v": "hold", "dur": dur, "label": "hands_on_table", "base": True}] + a.get("gestures", [])
    lead = a.get("viseme_lead_s", 0.0)   # visual QC measured the mouth ~67 ms behind the voice (2 frames of cross-fade)
    if lead: tr["visemes"] = [dict(v, t=round(max(0.0, v["t"] - lead), 3)) if i else v for i, v in enumerate(tr["visemes"])]
    tr["directed_by"] = "prototypes/animation/protoB/scene.py"
    return tr


def run(rigdir, track_p, out_track):
    a = json.loads((Path(rigdir) / "annot.json").read_text())
    track = json.loads(Path(track_p).read_text()); fps = track["fps"]; dur = track["duration_s"]
    n = int(round(dur * fps)); book = Book(a); arm = Arm(a); B = a["beats"]
    touch_v = a.get("touch_v", 0.55)
    page_pt = lambda v, u=0.5: book.img(u, v, 0.0)
    rest = arm.h0
    frames, looks = [], []
    for f in range(n + 1):
        t = f / fps
        # --- cover angle: hand lifts it to th_hand, then it falls open on its own
        o0, o1, o2 = B["open"]
        th_max = math.radians(a.get("th_release_deg", 118))
        if t < o0: th = 0.0
        elif t < o1: th = th_max * ramp(t, o0, o1)
        else:
            u = min(1.0, (t - o1) / max(1e-3, o2 - o1)); th = th_max + (math.pi - th_max) * (u * u)   # gravity: accelerating
            if u >= 1: th = math.pi - math.radians(4) * math.sin(min(1.0, (t - o2) / 0.25) * math.pi) * math.exp(-(t - o2) * 6)  # tiny bounce
        # --- hand target
        r0, r1 = B["reach"]                                          # rest -> onto the cover
        on_cover = book.free_edge(touch_v, 0.0, inset=a.get("touch_inset", 0.22))
        H = rest + (on_cover - rest) * ramp(t, r0, r1)
        for (t0, t1) in B.get("slide", []):                          # hand brushes across the cover and back
            k = math.sin(math.pi * min(1, max(0, (t - t0) / (t1 - t0))))
            H = H + (book.img(0.5, touch_v) - on_cover) * 0.45 * k
        g0 = B["grip"]                                               # fingers move to the free edge just before lifting
        edge0 = book.free_edge(touch_v, 0.0)
        H = H + (edge0 - on_cover) * ramp(t, g0, o0)
        if t >= o0:
            H = book.free_edge(touch_v, min(th, th_max))             # rides the cover edge
            back0, back1 = B["to_page"]
            pg = page_pt(a.get("page_v", 0.5), a.get("page_u", 0.45))
            H = H + (pg - H) * ramp(t, back0, back1)
        for (t0, t1) in B.get("trace", []):                          # fingertip runs down the lines
            if t >= t0:
                v0, v1 = a.get("trace_v", [0.35, 0.7]); vv = v0 + (v1 - v0) * ramp(t, t0, t1)
                H = H + (page_pt(vv, a.get("page_u", 0.45)) - page_pt(a.get("page_v", 0.5), a.get("page_u", 0.45))) * (1 - ramp(t, t1 + 0.3, t1 + 1.2))
        lift = 0.0
        for tt in B.get("taps", []):                                 # quick finger tap (lift and drop)
            lift = max(lift, math.sin(math.pi * min(1, max(0, (t - tt + 0.09) / 0.18))) if abs(t - tt) < 0.09 else 0.0)
        H = H + np.array([0.0, -lift * a.get("tap_px", 10)])
        # idle: the resting hand breathes a little with the body
        H = H + np.array([0.0, math.sin(t * 2 * math.pi / 4.2) * a.get("hand_idle_px", 0.8)])
        M, dE, phi, s = arm.solve(H)
        # hand height above the table (for the shadow): cover lift + taps
        hz = 0.0
        if o0 <= t:
            u_, v_, z_ = book.cover_pt(0.0 if book.hinge == "right" else 1.0, touch_v, min(th, th_max)); hz = max(0.0, z_) * (1 - ramp(t, *B["to_page"]))
        hz += lift * 0.05
        Wb = np.linalg.norm(book.q[1] - book.q[0])
        sh_off = np.array(a.get("arm_shadow_px", [10.0, 6.0])) + np.array(a.get("arm_shadow_lift", [60.0, 30.0])) * hz / 0.6 * (Wb / 300)
        Ms = M.copy(); Ms[:2, 2] += sh_off
        # --- look down (book holds her attention)
        L = 0.0
        for (t0, t1) in B["look_down"]:
            L = max(L, min(ramp(t, t0, t0 + 0.35), 1 - ramp(t, t1, t1 + 0.4)))
        looks.append(L)
        zoom = 1.0 + a.get("push_in", 0.035) * ease(t / dur)
        glow = 0.0
        for (tg, amp) in a.get("flares", []):
            if t >= tg: glow = max(glow, amp * math.exp(-(t - tg) / 0.9) * ramp(t, tg, tg + 0.25))
        fr = {"arm": colmajor(np.linalg.inv(M)), "armsh": colmajor(np.linalg.inv(Ms)), "armsh_k": a.get("arm_shadow_k", 0.45),
              "elbow": [round(float(dE[0]), 2), round(float(dE[1]), 2)], "zoom": round(zoom, 5), "look": round(L, 3),
              "glow_boost": round(glow, 3), "pages": None, "cover": colmajor(np.linalg.inv(homography(UNIT, book.cover_quad(0.0)))),
              "cover_face": 1, "csh": None, "csh_k": 0.0, "hand": [round(float(H[0]), 1), round(float(H[1]), 1)], "th": round(math.degrees(th), 2)}
        if th > 1e-4:
            fr["pages"] = colmajor(np.linalg.inv(homography(UNIT, [book.img(u, v, 0.0) for u, v in UNIT])))
            fr["cover"] = colmajor(np.linalg.inv(homography(UNIT, book.cover_quad(th))))
            fr["cover_face"] = 1 if th < math.pi / 2 else -1
            fr["csh"] = colmajor(np.linalg.inv(homography(UNIT, book.shadow_quad(th))))
            fr["csh_k"] = round(a.get("cover_shadow_k", 0.4) * math.sin(th) ** 0.7, 3)
        frames.append(fr)
    scene = {"layers": a["layers"], "zoom_center": a.get("zoom_center", [540, 900]), "frames": frames}
    (Path(rigdir) / "scene.json").write_text(json.dumps(scene))
    Path(out_track).write_text(json.dumps(directed(a, track, looks, fps), indent=1))
    return scene


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("rigdir"); ap.add_argument("track"); ap.add_argument("--out-track", required=True)
    a = ap.parse_args(); s = run(a.rigdir, a.track, a.out_track)
    print(json.dumps({"frames": len(s["frames"]), "scene": str(Path(a.rigdir) / "scene.json"), "track": a.out_track}))


if __name__ == "__main__":
    main()
