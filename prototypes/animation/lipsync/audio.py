"""Audio helpers: WAV I/O, loudness envelope, pitch track, silence and breath-gap detection (numpy only)."""
import subprocess
import wave

import numpy as np

HOP = 0.01  # analysis hop, seconds (100 Hz)


def read_wav(path):
    """Mono float32 samples in [-1, 1] and the sample rate. Stereo is averaged."""
    with wave.open(str(path), "rb") as w:
        n, ch, sw, rate = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"{path}: only 16-bit PCM is supported (got {8 * sw}-bit)")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, rate


def write_wav(path, x, rate):
    y = np.clip(np.asarray(x, dtype=np.float64), -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes((y * 32767).round().astype("<i2").tobytes())


def resample_ffmpeg(src, dst, rate=48000):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", "aresample=resampler=soxr:precision=28" if _has_soxr() else "aresample",
                    "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)


_SOXR = None


def _has_soxr():
    global _SOXR
    if _SOXR is None:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-buildconf"], capture_output=True, text=True).stdout
        _SOXR = "--enable-libsoxr" in out
    return _SOXR


def envelope(x, rate, hop=HOP, win=0.025):
    """RMS in dBFS per hop (frame k is centred at k*hop)."""
    h, n = int(rate * hop), int(rate * win)
    pad = np.pad(x, (n // 2, n))
    k = len(x) // h + 1
    idx = np.arange(k)[:, None] * h + np.arange(n)[None, :]
    rms = np.sqrt(np.mean(pad[idx] ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-9)


def pitch(x, rate, hop=HOP, fmin=80.0, fmax=450.0, win=0.04):
    """Autocorrelation F0 in Hz per hop, 0 where unvoiced (voicing threshold on the normalised peak)."""
    h, n = int(rate * hop), int(rate * win)
    k = len(x) // h + 1
    pad = np.pad(x, (n // 2, n))
    lo, hi = int(rate / fmax), int(rate / fmin)
    f0 = np.zeros(k)
    win_fn = np.hanning(n)
    for i in range(k):
        s = pad[i * h:i * h + n] * win_fn
        e = np.dot(s, s)
        if e < 1e-6:
            continue
        spec = np.fft.rfft(s, 2 * n)
        ac = np.fft.irfft(spec * np.conj(spec))[:n]
        ac /= ac[0] + 1e-12
        seg = ac[lo:hi]
        if len(seg) == 0:
            continue
        j = int(np.argmax(seg))
        if seg[j] > 0.45:
            lag = lo + j
            if 0 < j < len(seg) - 1:  # parabolic refinement
                a, b, c = seg[j - 1], seg[j], seg[j + 1]
                d = (a - c) / (2 * (a - 2 * b + c) + 1e-12)
                lag = lo + j + d
            f0[i] = rate / lag
    return f0


def speech_mask(env_db, floor_db=None, rel_db=35.0):
    """True where the frame is speech: louder than max(level - rel_db, floor)."""
    top = np.percentile(env_db, 99)
    thr = top - rel_db if floor_db is None else max(floor_db, top - rel_db)
    return env_db > thr, thr


def silences(env_db, hop=HOP, min_len=0.12, rel_db=35.0):
    """[(t0, t1)] spans with no speech, at least min_len long."""
    m, _ = speech_mask(env_db, rel_db=rel_db)
    out, start = [], None
    for i, s in enumerate(m):
        if not s and start is None:
            start = i
        elif s and start is not None:
            if (i - start) * hop >= min_len:
                out.append((start * hop, i * hop))
            start = None
    if start is not None and (len(m) - start) * hop >= min_len:
        out.append((start * hop, len(m) * hop))
    return out
