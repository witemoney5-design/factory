"""Kokoro phonemes (misaki/espeak IPA with exact durations) -> phones, words and Rhubarb mouth shapes.

The shape rules are a port of Rhubarb Lip Sync 1.14.0 (MIT): `animationRules.cpp` (phone -> shape set,
diphthong and plosive timing), `roughAnimation.cpp` (closest-shape choice and vowel anticipation) and
`pauseAnimation.cpp` (pause shapes). Only the timing source differs: Rhubarb recognises phones from the audio,
here they come from the synthesiser's own duration prediction.
"""
import re

SHAPES = "ABCDEFGHX"
_I = {s: i for i, s in enumerate(SHAPES)}
_BASIC = dict(zip(SHAPES, "ABCDEFACA"))
_RELAX = dict(zip(SHAPES, "ABBCCBXBX"))
_EFFORT = {
    "A": "AXGBCHEDF", "B": "BGAXCHEDF", "C": "CHBGDAXEF", "D": "DCHBGAXEF", "E": "ECHBGAXDF",
    "F": "FBGAXCHED", "G": "GABCHXEDF", "H": "HCBGDAXEF", "X": "XAGBCHEDF",
}
VOWELS = {"AO", "AA", "IY", "UW", "EH", "IH", "UH", "AH", "Schwa", "AE", "EY", "AY", "OW", "AW", "OY", "ER"}

# IPA (as kokoro-js emits it) -> ARPAbet-like phone names used by Rhubarb
_MULTI = [("aɪ", "AY"), ("aʊ", "AW"), ("eɪ", "EY"), ("oʊ", "OW"), ("ɔɪ", "OY"), ("tʃ", "CH"), ("dʒ", "JH"),
          ("oː", "AO"), ("ɔː", "AO"), ("ɑː", "AA"), ("iː", "IY"), ("uː", "UW"), ("ɜː", "ER")]
_SINGLE = {
    "ə": "Schwa", "ɐ": "Schwa", "ᵻ": "Schwa", "ɪ": "IH", "i": "IY", "ɛ": "EH", "e": "EH", "æ": "AE", "ʌ": "AH",
    "ɑ": "AA", "a": "AA", "ɔ": "AO", "o": "AO", "ʊ": "UH", "u": "UW", "ɚ": "ER", "ɝ": "ER", "ɜ": "ER",
    "p": "P", "b": "B", "t": "T", "d": "D", "ɾ": "D", "k": "K", "ɡ": "G", "g": "G", "f": "F", "v": "V",
    "θ": "TH", "ð": "DH", "s": "S", "z": "Z", "ʃ": "SH", "ʒ": "ZH", "h": "HH", "m": "M", "n": "N", "ŋ": "NG",
    "l": "L", "ɹ": "R", "r": "R", "w": "W", "j": "Y", "ʔ": "T", "ç": "HH", "x": "K",
}
_STRESS = {"ˈ", "ˌ"}
_LONG = {"ː", "̩"}
_PAUSE = set(";:,.!?¡¿—…\"«»“”()") | {"$"}


def phones_from_chunk(chunk, offset_s, frame_s):
    """Kokoro chunk (tokens with frame spans) -> [{ph, t0, t1, ipa, stress, word}] in seconds.

    Stress marks give their frames to the following phone; length marks to the previous one. Spaces
    between words are split between the neighbours. Pads and punctuation become 'sil'.
    """
    toks = chunk["tokens"]
    out, word, pending_stress, i = [], 0, None, 0
    t = lambda f: round(offset_s + f * frame_s, 4)
    while i < len(toks):
        p = toks[i]["p"]
        if p in _STRESS:
            start = pending_stress[1] if pending_stress and pending_stress[0] == "space" else toks[i]["f0"]
            pending_stress = (start, 2 if p == "ˈ" else 1)
            i += 1
            continue
        if p in _LONG and out and out[-1]["ph"] != "sil":
            out[-1]["t1"] = t(toks[i]["f1"])
            i += 1
            continue
        if p == " ":
            mid = (toks[i]["f0"] + toks[i]["f1"]) / 2
            if out:
                out[-1]["t1"] = t(mid)
            word += 1
            pending_stress = ("space", mid)
            i += 1
            continue
        if p in _PAUSE or p == "." or not p.strip():
            if out and out[-1]["ph"] == "sil":
                out[-1]["t1"] = t(toks[i]["f1"])
            else:
                out.append({"ph": "sil", "t0": t(toks[i]["f0"]), "t1": t(toks[i]["f1"]), "ipa": p, "stress": 0, "word": None})
            i += 1
            continue
        ph, n = None, 1
        for ipa2, name in _MULTI:
            seq = [toks[i + k]["p"] if i + k < len(toks) else "" for k in range(len(ipa2))]
            if "".join(seq) == ipa2:
                ph, n = name, len(ipa2)
                break
        if ph is None:
            ph = _SINGLE.get(p)
        if ph is None:  # unknown symbol: keep time, neutral consonant
            ph = "N"
        f0 = toks[i]["f0"]
        stress = 0
        if pending_stress is not None:
            if pending_stress[0] == "space":
                f0 = pending_stress[1]
            else:
                f0, stress = pending_stress
        f1 = toks[i + n - 1]["f1"]
        ipa = "".join(toks[i + k]["p"] for k in range(n))
        out.append({"ph": ph, "t0": t(f0), "t1": t(f1), "ipa": ipa, "stress": stress, "word": word})
        pending_stress = None
        i += n
    return out


def _words_of(text):
    return [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text)]


def words_from_phones(text, phones):
    """Map the chunk's text words onto phoneme groups. espeak sometimes joins words ("from the" ->
    one group): such groups are split between their words in proportion to letter count."""
    words = _words_of(text)
    groups = {}
    for p in phones:
        if p["word"] is not None and p["ph"] != "sil":
            groups.setdefault(p["word"], []).append(p)
    glist = [groups[k] for k in sorted(groups)]
    if not words or not glist:
        return []
    # DP: each group covers >= 1 consecutive words; cost = (phones - expected)^2, expected ~ 0.75 * letters
    W, G = len(words), len(glist)
    exp = [max(1.0, 0.75 * len(w.replace("'", ""))) for w in words]
    INF = float("inf")
    best = [[INF] * (W + 1) for _ in range(G + 1)]
    back = [[0] * (W + 1) for _ in range(G + 1)]
    best[0][0] = 0.0
    for g in range(1, G + 1):
        for w in range(g, W - (G - g) + 1):
            for k in range(1, min(4, w - g + 2) + 1):
                if best[g - 1][w - k] == INF:
                    continue
                c = best[g - 1][w - k] + (len(glist[g - 1]) - sum(exp[w - k:w])) ** 2 + (k - 1) * 2.0
                if c < best[g][w]:
                    best[g][w], back[g][w] = c, k
    if best[G][W] == INF:  # more groups than words: fall back to even spread
        return [{"w": words[i], "t0": glist[min(i, G - 1)][0]["t0"], "t1": glist[min(i, G - 1)][-1]["t1"]} for i in range(W)]
    spans, w = [], W
    for g in range(G, 0, -1):
        k = back[g][w]
        spans.append((g - 1, w - k, w))
        w -= k
    spans.reverse()
    out = []
    for g, a, b in spans:
        ph = glist[g]
        if b - a == 1:
            out.append({"w": words[a], "t0": ph[0]["t0"], "t1": ph[-1]["t1"], "phones": [p["ipa"] for p in ph]})
            for p in ph:
                p["word_text"] = words[a]
            continue
        letters = [len(words[j]) for j in range(a, b)]
        tot, acc, idx = sum(letters), 0, 0
        for j in range(a, b):
            n = round(len(ph) * (acc + letters[j - a]) / tot) if j < b - 1 else len(ph)
            n = max(n, idx + 1)
            part = ph[idx:n]
            acc += letters[j - a]
            out.append({"w": words[j], "t0": part[0]["t0"], "t1": part[-1]["t1"], "phones": [p["ipa"] for p in part]})
            for p in part:
                p["word_text"] = words[j]
            idx = n
    return out


# --- Rhubarb animation rules (port) --------------------------------------------------------------

def _shape_sets(ph, dur_cs, prev_cs):
    """Rhubarb getShapeSets: list of (start_cs_rel, end_cs_rel, set)."""
    single = lambda s: [(0, dur_cs, s)]
    def diph(a, b):
        f = int(dur_cs * 0.6)
        return [(0, f, a), (f, dur_cs, b)]
    def plosive(a, b):
        occ = min(max(prev_cs // 2, 4), 12)
        return [(-occ, 0, a), (0, dur_cs, b)]
    ANY, OPEN = "ABCDEFGHX", "BCDEFGH"
    r = {
        "AO": lambda: single("E"), "AA": lambda: single("D"), "IY": lambda: single("B"), "UW": lambda: single("F"),
        "EH": lambda: single("C"), "IH": lambda: single("B"), "UH": lambda: single("F"),
        "AH": lambda: single("C" if dur_cs < 20 else "D"), "Schwa": lambda: single("BC"), "AE": lambda: single("C"),
        "EY": lambda: diph("C", "B"), "AY": lambda: diph("C", "B") if dur_cs < 20 else diph("D", "B"),
        "OW": lambda: diph("E", "F"), "AW": lambda: diph("C", "E") if dur_cs < 30 else diph("D", "E"),
        "OY": lambda: diph("E", "B"), "ER": lambda: single("BC") if dur_cs < 7 else single("E"),
        "P": lambda: plosive("A", ANY), "B": lambda: plosive("A", ANY),
        "T": lambda: plosive("BF", OPEN), "D": lambda: plosive("BF", OPEN),
        "K": lambda: plosive("BCEFH", OPEN), "G": lambda: plosive("BCEFH", OPEN),
        "CH": lambda: single("BF"), "JH": lambda: single("BF"), "F": lambda: single("G"), "V": lambda: single("G"),
        "TH": lambda: single("BF"), "DH": lambda: single("BF"), "S": lambda: single("BF"), "Z": lambda: single("BF"),
        "SH": lambda: single("BF"), "ZH": lambda: single("BF"), "HH": lambda: single(ANY), "M": lambda: single("A"),
        "N": lambda: single("BCFH"), "NG": lambda: single("BCEF"),
        "L": lambda: single("BEFH") if dur_cs < 20 else single("H"), "R": lambda: single("BEF"),
        "Y": lambda: single("BCF"), "W": lambda: single("F"),
    }
    return r[ph]()


def closest(ref, shape_set):
    for s in _EFFORT[ref]:
        if s in shape_set:
            return s
    raise ValueError(shape_set)


def _pause_shape(prev, nxt, dur_cs):
    if dur_cs < 12:
        return prev
    if dur_cs <= 35:
        cur = prev
        while True:
            r = _RELAX[cur]
            if r != nxt:
                return r
            if r == cur:
                break
            cur = r
    return "X"


def shapes_from_phones(phones, total_s):
    """Phones (seconds) -> per-centisecond shape list, following Rhubarb's rough animation + pause rules."""
    n = int(round(total_s * 100)) + 1
    rules = [None] * n  # (shape_set, phone or None)
    prev_cs = 0
    for p in phones:
        a, b = int(round(p["t0"] * 100)), int(round(p["t1"] * 100))
        if b <= a:
            continue
        if p["ph"] == "sil":
            for k in range(max(0, a), min(n, b)):
                rules[k] = ("X", None)
            prev_cs = b - a
            continue
        for r0, r1, s in _shape_sets(p["ph"], b - a, prev_cs):
            for k in range(max(0, a + r0), min(n, a + r1)):
                rules[k] = (s, p["ph"])
        prev_cs = b - a
    for k in range(n):
        if rules[k] is None:
            rules[k] = ("X", None)
    # segments of identical rules
    segs, k = [], 0
    while k < n:
        j = k
        while j < n and rules[j] == rules[k]:
            j += 1
        segs.append([k, j, rules[k][0], rules[k][1]])
        k = j
    anim = ["X"] * n
    ref, last_ant = "X", -1
    for i, (a, b, sset, ph) in enumerate(segs):
        s = closest(ref, sset)
        for k in range(a, b):
            anim[k] = s
        ant = ph in VOWELS and len(sset) == 1
        if ant:
            ref2 = s
            for j in range(i - 1, -1, -1):
                ra, rb, rset, _ = segs[j]
                if ra == last_ant or a - ra > 20:
                    break
                sh = closest(ref2, rset)
                for k in range(ra, rb):
                    anim[k] = sh
                if _BASIC[sh] != _BASIC[s]:
                    break
                ref2 = sh
            last_ant = a
        ref = s if ant else _RELAX[s]
    # pauses (runs of X inside speech)
    runs = to_runs(anim)
    for i, (a, b, s) in enumerate(runs):
        if s == "X" and 0 < i < len(runs) - 1:
            ps = _pause_shape(runs[i - 1][2], runs[i + 1][2], b - a)
            for k in range(a, b):
                anim[k] = ps
    return anim


def to_runs(seq):
    out, k = [], 0
    while k < len(seq):
        j = k
        while j < len(seq) and seq[j] == seq[k]:
            j += 1
        out.append((k, j, seq[k]))
        k = j
    return out
