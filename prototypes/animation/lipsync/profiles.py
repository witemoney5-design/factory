"""Genre performance profiles (owner brief, 2026-12-17). Values are design judgments (Assumption) tuned by
watching the debug preview; they change amplitudes, timing and choices, not only labels.

horror    whispered, nervous, cautious, controlled tension
mystery   curious, investigative, thoughtful pauses
emotional soft, compassionate, subtle
comedy    playful, expressive, comedic timing
fantasy   wonder and excitement
"""

BASE = {
    # mouth
    "open_scale": 1.0,          # multiplies viseme amt (whisper-like delivery keeps the mouth smaller)
    # blinks (per 10 s; the director always stays inside 2..6)
    "blink_rate": 3.5, "blink_dur": (0.11, 0.16), "double_blink_p": 0.0, "blink_at_boundary_p": 0.7,
    "blink_min_gap": 0.9, "emphasis_guard_s": 0.3,
    # brows
    "brow_raise_amt": 0.45, "brow_furrow_amt": 0.4, "brow_raise_hold": 0.35, "brow_question_amt": 0.55,
    # emphasis
    "emph_threshold": 0.55, "emph_per_phrase": 2,
    # head (degrees)
    "nod_deg": 2.2, "nod_return_s": 0.28, "tilt_deg": 3.5, "sway_deg": 1.0, "sway_period": (1.6, 2.8),
    "ominous_chin_down_deg": 0.0, "lookaway_yaw_deg": 4.0,
    # gaze
    "saccade_every": (0.9, 1.8), "saccade_amp": 0.04, "lookaway_amt": 0.55, "think_lookaway_p": 0.6,
    "pause_lookaway_min": 0.5,
    # breathing
    "breath_amt": 0.6, "breath_in_s": (0.3, 0.55), "breath_min_gap": 0.22,
    # expressions: mood -> canon expression (canon/lotus.json)
    "mood_map": {"warm": "calm", "knowing": "knowing", "ominous": "concerned", "fear": "afraid",
                 "curious": "curious", "sad": "sad", "funny": "amused", "wonder": "awed", "resolve": "determined"},
    "default_mood": "warm",
    "expr_lead_s": 0.25,
}

PROFILES = {
    "horror": {
        "open_scale": 0.8, "blink_rate": 4.0, "blink_dur": (0.10, 0.14), "blink_at_boundary_p": 0.8,
        "brow_raise_amt": 0.3, "brow_furrow_amt": 0.55, "brow_raise_hold": 0.25, "brow_question_amt": 0.4,
        "emph_threshold": 0.6, "emph_per_phrase": 1,
        "nod_deg": 1.5, "nod_return_s": 0.35, "tilt_deg": 2.5, "sway_deg": 0.6, "sway_period": (2.2, 3.4),
        "ominous_chin_down_deg": 3.0, "lookaway_yaw_deg": 5.0,
        "saccade_every": (0.6, 1.3), "saccade_amp": 0.05, "lookaway_amt": 0.6,
        "breath_amt": 0.45, "breath_in_s": (0.25, 0.4),
        "default_mood": "warm",
    },
    "mystery": {
        "open_scale": 0.95, "blink_rate": 3.0, "blink_dur": (0.12, 0.17),
        "brow_raise_amt": 0.5, "brow_furrow_amt": 0.35, "brow_question_amt": 0.65, "brow_raise_hold": 0.45,
        "emph_threshold": 0.55, "emph_per_phrase": 2, "nod_deg": 1.8, "tilt_deg": 4.5,
        "saccade_every": (1.1, 2.0), "lookaway_amt": 0.6, "think_lookaway_p": 0.9, "pause_lookaway_min": 0.35,
        "breath_amt": 0.55, "default_mood": "curious",
    },
    "emotional": {
        "open_scale": 0.85, "blink_rate": 3.2, "blink_dur": (0.16, 0.24),
        "brow_raise_amt": 0.3, "brow_furrow_amt": 0.25, "brow_question_amt": 0.35, "brow_raise_hold": 0.6,
        "emph_threshold": 0.65, "emph_per_phrase": 1, "nod_deg": 1.2, "nod_return_s": 0.45, "tilt_deg": 3.0,
        "sway_deg": 0.8, "sway_period": (2.6, 3.8), "saccade_every": (1.4, 2.6), "saccade_amp": 0.03,
        "lookaway_amt": 0.4, "breath_amt": 0.8, "breath_in_s": (0.4, 0.7), "default_mood": "warm",
        "mood_map": dict(BASE["mood_map"], ominous="sad", knowing="calm"),
    },
    "comedy": {
        "open_scale": 1.1, "blink_rate": 5.0, "blink_dur": (0.08, 0.12), "double_blink_p": 0.25,
        "brow_raise_amt": 0.75, "brow_furrow_amt": 0.3, "brow_question_amt": 0.8, "brow_raise_hold": 0.3,
        "emph_threshold": 0.45, "emph_per_phrase": 3, "nod_deg": 3.2, "nod_return_s": 0.2, "tilt_deg": 5.5,
        "sway_deg": 1.6, "sway_period": (1.0, 1.8), "saccade_every": (0.8, 1.5), "lookaway_amt": 0.5,
        "breath_amt": 0.6, "default_mood": "funny",
        "mood_map": dict(BASE["mood_map"], warm="amused", ominous="concerned"),
    },
    "fantasy": {
        "open_scale": 1.05, "blink_rate": 2.6, "blink_at_boundary_p": 0.5, "blink_dur": (0.12, 0.16),
        "brow_raise_amt": 0.65, "brow_furrow_amt": 0.3, "brow_question_amt": 0.6, "brow_raise_hold": 0.5,
        "emph_threshold": 0.5, "emph_per_phrase": 2, "nod_deg": 2.4, "tilt_deg": 4.0, "sway_deg": 1.2,
        "saccade_every": (1.2, 2.2), "lookaway_amt": 0.5, "breath_amt": 0.75, "breath_in_s": (0.35, 0.6),
        "default_mood": "wonder",
    },
}
ALIASES = {"comedy-adventure": "comedy", "dark-fantasy": "fantasy"}


def profile(genre):
    g = ALIASES.get(genre, genre)
    if g not in PROFILES:
        raise KeyError(f"unknown genre {genre}; one of {sorted(PROFILES)}")
    p = dict(BASE)
    p.update(PROFILES[g])
    p["genre"] = g
    return p
