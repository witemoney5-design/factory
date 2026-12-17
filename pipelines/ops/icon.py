"""App icon drawn by code (no image assets): a lantern glow on a dark rounded square with an "F".

svg() returns the SVG text; png(size) returns PNG bytes from a tiny stdlib PNG encoder (zlib + struct).
"""
from __future__ import annotations

import functools, math, struct, zlib

BG_TOP, BG_BOTTOM = (16, 20, 28), (28, 36, 52)
GLOW = (245, 185, 66)      # lantern amber
ACCENT = (74, 222, 160)    # green accent
INK = (16, 20, 28)


def svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#10141c"/><stop offset="1" stop-color="#1c2434"/></linearGradient>
 <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffd27a"/><stop offset="0.55" stop-color="#f5b942"/><stop offset="1" stop-color="#f5b942" stop-opacity="0"/></radialGradient>
</defs>
<rect width="512" height="512" rx="112" fill="url(#bg)"/>
<circle cx="256" cy="268" r="200" fill="url(#glow)" opacity="0.55"/>
<circle cx="256" cy="268" r="128" fill="#f5b942"/>
<rect x="206" y="196" width="36" height="148" fill="#10141c"/>
<rect x="206" y="196" width="104" height="34" fill="#10141c"/>
<rect x="206" y="256" width="80" height="30" fill="#10141c"/>
<rect x="156" y="400" width="200" height="16" rx="8" fill="#4adea0"/>
</svg>"""


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _clamp(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _pixel(x: float, y: float, mask: bool = True) -> tuple[int, int, int, int]:
    """Colour at (x, y) in a 512-unit square; mask=False draws full-bleed (no rounded corners)."""
    # rounded-square mask (radius 112), anti-aliased over ~1 unit
    r = 112.0
    dx = max(r - x, 0, x - (512 - r))
    dy = max(r - y, 0, y - (512 - r))
    d = math.hypot(dx, dy) - r if dx > 0 and dy > 0 else -min(x, y, 512 - x, 512 - y)
    alpha = _clamp(0.5 - d) if mask else 1.0
    if alpha == 0:
        return (0, 0, 0, 0)
    c = _mix(BG_TOP, BG_BOTTOM, y / 512)
    dist = math.hypot(x - 256, y - 268)
    if dist < 200:  # soft glow
        c = _mix(c, GLOW, 0.55 * (1 - dist / 200) ** 2)
    disc = _clamp(128.5 - dist)
    if disc > 0:
        c = _mix(c, GLOW, disc)
        in_f = (206 <= x < 242 and 196 <= y < 344) or (206 <= x < 310 and 196 <= y < 230) or (206 <= x < 286 and 256 <= y < 286)
        if in_f:
            c = INK
    if 156 <= x < 356 and 400 <= y < 416:
        c = ACCENT
    return (*c, int(round(255 * alpha)))


def _png_bytes(w: int, h: int, rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


@functools.lru_cache(maxsize=8)
def png(size: int = 192, opaque: bool = False) -> bytes:
    """RGBA PNG. opaque=True fills the corners (Apple touch icons must not be transparent)."""
    size = max(16, min(1024, int(size)))
    s = 512.0 / size
    rows = []
    for j in range(size):
        row = bytearray()
        for i in range(size):
            row += bytes(_pixel((i + 0.5) * s, (j + 0.5) * s, mask=not opaque))  # iOS rounds opaque icons itself
        rows.append(bytes(row))
    return _png_bytes(size, size, rows)


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "icon.png"
    open(out, "wb").write(png(int(sys.argv[2]) if len(sys.argv) > 2 else 512))
    print(out)
