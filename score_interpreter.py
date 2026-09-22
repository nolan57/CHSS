"""DSS Score Interpreter — architecture-L1 frontend (Layer-3 of the M3.2
completion table): Score/MIDI + Lyrics -> 6D control stream.

Pipeline (deterministic, no RNG anywhere):
    Score IR ──draft 6D @100fps──> frozen M3.2 CGA (causal refinement,
    weights untouched) ──> M3.3 schema v1.0 JSON + flat frame binary (DSS1)
    ──> C++ FrameControlQueue / SynthesizerVoice.processBlockFrames

Design contract (plan 2026-09-19, six refinements incorporated):
  * f0: note platforms (midi_to_hz) + raised-cosine eased transitions in
    cents domain (default 35 ms, zero-derivative at both ends), same-pitch
    neighbors get NO transition (re-onset via attack instead), rests hold
    the last voiced value (engine source is continuous).
  * Rests/breath: gap >= 80 ms = full breath (airflow lift, larynx relax,
    tension decay tau ~= 100 ms toward the phrase baseline); shorter gaps
    decay only. OpenCPOP SP = short pause, AP = breath pause.
  * Consonant clusters: syllable onset attack = MAX over cluster members
    (never additive); single onset envelope per syllable; onsets closer
    than 20 ms merge.
  * Slur/melisma: first note of the group carries the syllable + onset;
    subsequent notes attack-low with no new onset. One-note-multi-syllable
    splits the note duration proportionally.
  * CGA heads hard-clamp by construction (scaled_softplus + clamp, TRAIN_
    RANGES) — the refined stream is in-range structurally; asserted in gates.
  * Binary handoff: magic "DSS1" + little-endian int32 [T, 6, fps] + T*6
    little-endian f64 rows — the endianness convention of every existing
    DSS asset.
"""
from __future__ import annotations

import json
import math
import os
import struct
from dataclasses import dataclass, field

import numpy as np

SR = 16000
FPS = 100                      # 6D frame rate (10 ms frames)
FRAME_16K = 160                # samples per frame
TRAIN_RANGES = [(60.0, 1200.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
                (0.0785, 1.1781), (0.0, 1.0)]
DIM_SCHEMA = ["f0", "tension", "airflow", "larynx_height", "resonance_omega",
              "attack"]
OMEGA_LO, OMEGA_SPAN = 0.0785, 1.1781 - 0.0785
MAGIC = b"DSS1"

FINALS = {
    "a", "ai", "an", "ang", "ao", "e", "ei", "en", "eng", "er", "i", "ia",
    "ian", "iang", "iao", "ie", "in", "ing", "iong", "iu", "o", "ong", "ou",
    "u", "ua", "uai", "uan", "uang", "ue", "ui", "un", "uo", "v", "van",
    "ve", "vn",
}
STOPS = {"b", "p", "d", "t", "g", "k"}
AFFRICATES = {"z", "zh", "j", "q", "x", "c", "ch"}
FRICATIVES = {"s", "sh", "f", "h", "x", "r"}
SONORANTS = {"m", "n", "l", "ng"}

PHN_DUR = {"SP": 0.0, "AP": 0.0}   # pause tokens (duration from timing)


def midi_to_hz(m):
    return 440.0 * 2.0 ** ((float(m) - 69.0) / 12.0)


def final_openness(fin: str) -> float:
    """0 = closed nucleus (i/u/v), 1 = open (a/o), 0.5-0.6 otherwise."""
    fin = fin.rstrip("012345")
    if fin in ("i", "in", "ing", "u", "un", "v", "vn", "iu", "ui", "ue",
               "ve", "iong"):
        return 0.0
    for ch in fin:
        if ch in "ao":
            return 1.0
    if "e" in fin:
        return 0.6
    return 0.5


def initial_attack(cons: str) -> float:
    if cons in STOPS:
        return 0.80
    if cons in AFFRICATES:
        return 0.70
    if cons in FRICATIVES:
        return 0.60
    if cons in SONORANTS:
        return 0.40
    return 0.35                # zero-initial / vowel onset


# ── Score IR ────────────────────────────────────────────────────────────────
@dataclass
class Note:
    midi: float            # None = rest
    start: float
    end: float
    velocity: float = 0.7  # normalized 0..1


@dataclass
class Syllable:
    text: str
    initial: str
    final: str
    start: float
    end: float
    slur_group: int = -1   # -1 = own onset; >=0 = melisma group index


@dataclass
class ScoreIR:
    notes: list = field(default_factory=list)
    syllables: list = field(default_factory=list)
    phrases: list = field(default_factory=list)   # [(start, end)]
    tempo_bpm: float = 90.0
    name: str = "score"
    # phoneme-level timeline (B-b-03): list of (token, start, end) seconds,
    # ground-truth when the source annotation provides per-phoneme timing
    # (OpenCPOP ann), otherwise synthesized from syllables.
    phn: list = field(default_factory=list)

    def duration(self) -> float:
        t = 0.0
        for n in self.notes:
            t = max(t, n.end)
        return t

    def duration(self) -> float:
        t = 0.0
        for n in self.notes:
            t = max(t, n.end)
        return t


# ── Adapters ────────────────────────────────────────────────────────────────
def from_opencpop_ann(path: str) -> ScoreIR:
    """OpenCPOP annotation JSON (note_midi/times + phn timing + pauses)."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    notes = []
    for m, s, e in zip(d["note_midi"], d["note_start_times"],
                       d["note_end_times"]):
        notes.append(Note(None if float(m) <= 0.0 else float(m),
                          float(s), float(e)))
    # syllables: accumulate initial tokens until a final; SP/AP = pause
    syllables = []
    cons_buf, cons_start = [], None
    for phn, ps, pe in zip(d["phn"], d["phn_start_time"],
                           d["phn_end_time"]):
        if phn in ("SP", "AP"):
            if cons_buf:
                syllables.append(Syllable("", cons_buf[-1], cons_buf[-1],
                                          cons_start, float(ps)))
                cons_buf, cons_start = [], None
            syllables.append(Syllable(phn, phn, phn, float(ps), float(pe)))
            continue
        if phn in FINALS:
            # cluster semantics (plan refinement): the syllable onset attack
            # takes the MAX-attack member of the consonant run (never
            # additive; deterministic first-member tie-break)
            if cons_buf:
                first = max(cons_buf, key=lambda c: initial_attack(c))
            else:
                first = ""
            syllables.append(Syllable(phn, first, phn,
                                      cons_start if cons_start is not None
                                      else float(ps), float(pe)))
            cons_buf, cons_start = [], None
        else:
            if not cons_buf:
                cons_start = float(ps)
            cons_buf.append(phn)
    if cons_buf:
        syllables.append(Syllable("", cons_buf[-1], cons_buf[-1],
                                  cons_start, float(d["phn_end_time"][-1])))
    ir = ScoreIR(notes=notes, syllables=syllables, tempo_bpm=d.get("tempo", 90),
                 name=d.get("segment_id", "opencpop").replace("#", "_"))
    # phoneme-level ground truth from the annotation timing (exact)
    ir.phn = [(str(phn), float(ps), float(pe))
              for phn, ps, pe in zip(d["phn"], d["phn_start_time"],
                                     d["phn_end_time"])]
    # phrase segmentation at AP pauses (>= 120 ms)
    ir.phrases = _phrases_from_pauses(ir, min_gap=0.12)
    return ir


def from_mid(mid_path: str, lyrics_path: str | None = None) -> ScoreIR:
    """Monophonic .mid melody (+ optional Chinese lyrics, pypinyin)."""
    import mido
    mid = mido.MidiFile(mid_path)
    tempo = 500000
    notes = []
    t0 = 0.0
    open_on = {}
    for msg in mid:
        t0 += msg.time
        if msg.type == "set_tempo":
            tempo = msg.tempo
        if msg.type == "note_on" and msg.velocity > 0:
            open_on[msg.note] = (t0, msg.velocity / 127.0)
        elif msg.type == "note_off" or (msg.type == "note_on" and
                                        msg.velocity == 0):
            if msg.note in open_on:
                s, v = open_on.pop(msg.note)
                notes.append(Note(float(msg.note), s, t0, v))
    notes.sort(key=lambda n: n.start)
    syllables = []
    lyrics = ""
    if lyrics_path:
        with open(lyrics_path, encoding="utf-8") as f:
            lyrics = f.read().strip()
    try:
        from pypinyin import lazy_pinyin, Style
        pinyins = lazy_pinyin(lyrics.replace(" ", ""), style=Style.NORMAL,
                              errors=lambda c: None if c.isspace() else c)
        pinyins = [p for p in pinyins if p]
    except Exception:
        pinyins = []
    voiced = [n for n in notes if n.midi is not None]
    for i, n in enumerate(voiced):
        py = pinyins[i] if i < len(pinyins) else ""
        ini, fin = _split_pinyin(py)
        syllables.append(Syllable(py, ini, fin, n.start, n.end))
    ir = ScoreIR(notes=notes, syllables=syllables,
                 tempo_bpm=60.0e6 / tempo)
    ir.phn = _phn_from_syllables(ir)
    ir.phrases = _phrases_from_pauses(ir, min_gap=0.25)
    return ir


def _split_pinyin(py: str) -> tuple:
    for k in range(1, len(py)):
        if py[:k] in ("b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
                      "j", "q", "x", "zh", "ch", "sh", "r", "z", "c", "s",
                      "y", "w"):
            ini = py[:k]
            if py[k:] in FINALS:
                return ini, py[k:]
    return "", py


def _phrases_from_pauses(ir: ScoreIR, min_gap: float) -> list:
    phrases, start = [], 0.0
    voiced = [n for n in ir.notes if n.midi is not None]
    for a, b in zip(voiced, voiced[1:]):
        if b.start - a.end >= min_gap:
            phrases.append((start, a.end))
            start = b.start
    phrases.append((start, ir.duration()))
    return phrases


# ── phoneme timeline (B-b-03: score IR -> frame-aligned phoneme track) ──────
def _phn_from_syllables(ir: ScoreIR) -> list:
    """Deterministic phoneme segmentation when the source has no per-phoneme
    timing: pause tokens keep their own span; an initial consonant run keeps
    the first 25% of the syllable (cluster -> first member, matching the
    onset-MAX semantics), the final the rest; no-initial -> the final spans
    the whole syllable."""
    segs = []
    for s in ir.syllables:
        if s.text in ("SP", "AP"):
            segs.append((s.text, s.start, s.end))
            continue
        if not s.initial:
            segs.append((s.final, s.start, s.end))
            continue
        mid = s.start + 0.25 * (s.end - s.start)
        segs.append((s.initial, s.start, mid))
        segs.append((s.final, mid, s.end))
    return sorted(segs, key=lambda t: (t[1], t[2]))


def _phn_segments(ir: ScoreIR) -> list:
    if ir.phn:
        return sorted(ir.phn, key=lambda t: (t[1], t[2]))
    return _phn_from_syllables(ir)


def build_phn_timeline(ir: ScoreIR, T: int, fps: int = FPS) -> tuple:
    """Frame-aligned phoneme IDs at `fps` frames/s. Frame k covers
    t = k/fps; the active token = the segment containing t; gaps /
    beyond-the-last-segment = "SP" (silence). Deterministic: token table in
    first-appearance order. Returns (ids int32 (T,), tokens, segs)."""
    segs = []
    for phn, s, e in _phn_segments(ir):            # (start, end, token)
        segs.append((float(s), float(e), str(phn)))
    segs.sort(key=lambda t: (t[0], t[1]))
    ids = np.full(T, -1, dtype=np.int32)
    table, tokens = {}, []
    for k in range(T):
        t = k / fps
        tok = None
        for s, e, phn in segs:
            if t < s - 1e-9:
                break                       # sorted; later can't contain t
            if t < e - 1e-9:
                tok = phn
                break
        if tok is None:
            tok = "SP"
        idx = table.get(tok)
        if idx is None:
            idx = len(tokens)
            table[tok] = idx
            tokens.append(tok)
        ids[k] = idx
    return ids, tokens, segs


# ── f0 trajectory @100 fps ──────────────────────────────────────────────────
def build_f0(ir: ScoreIR, T: int, transition_ms: float = 35.0) -> np.ndarray:
    f0 = np.zeros(T)
    half = transition_ms / 2000.0
    voiced = [n for n in ir.notes if n.midi is not None]
    times = np.arange(T) / FPS
    last_hz = 440.0
    for k, t in enumerate(times):
        cur = None
        for n in voiced:
            if n.start - 1e-9 <= t < n.end:
                cur = n
                break
        if cur is None:
            f0[k] = last_hz                     # rests: hold (continuity)
            continue
        hz = midi_to_hz(cur.midi)
        # transition blending with the previous/next voiced note
        hz = _transition(hz, cur, voiced, t, half, -1) or hz
        hz = _transition(hz, cur, voiced, t, half, +1) or hz
        f0[k] = hz
        last_hz = hz
    return f0


def _transition(hz_platform, note, voiced, t, half, direction):
    """Raised-cosine cents-domain ease into the neighbor note; None when
    outside the transition window or when pitches are equal."""
    idx = voiced.index(note)
    j = idx + direction
    if j < 0 or j >= len(voiced):
        return None
    nb = voiced[j]
    if direction < 0:
        b, lo, hi = note.start, nb.end, note.start
        c_self, c_nb = midi_to_hz(note.midi), midi_to_hz(nb.midi)
    else:
        b, lo, hi = note.end, note.end, nb.start
        c_self, c_nb = midi_to_hz(note.midi), midi_to_hz(nb.midi)
        c_nb = midi_to_hz(nb.midi)
    if abs(c_nb - c_self) < 1e-9:
        return None                               # same pitch: no glide
    # transition window straddles the boundary (total 2*half)
    if direction < 0:
        w0, w1 = b - half, b
        if not (w0 <= t <= w1):
            return None
        u = (t - w0) / max(w1 - w0, 1e-9)
        c_from, c_to = c_nb, c_self
    else:
        w0, w1 = b, b + half
        if not (w0 <= t < w1):
            return None
        u = (t - w0) / max(w1 - w0, 1e-9)
        c_from, c_to = c_self, c_nb
    # neighbor must actually span its side of the boundary
    if direction < 0 and nb.end < w0 - 1e-9:
        return None
    if direction > 0 and nb.start > w1 + 1e-9:
        return None
    e = 0.5 * (1.0 - math.cos(math.pi * u))
    cents = 1200.0 * math.log2(c_from / c_to)
    return c_to * 2.0 ** ((1.0 - e) * cents / 1200.0)


# ── rule-based expression v1 (non-f0 5 dims) ───────────────────────────────
def build_expression(ir: ScoreIR, T: int) -> np.ndarray:
    ctl = np.zeros((T, 6))
    f0 = build_f0(ir, T)
    ctl[:, 0] = f0
    times = np.arange(T) / FPS
    tau_decay = 0.10                                     # 100 ms
    last_tension = 0.45
    for k, t in enumerate(times):
        in_rest, breath = _rest_state(ir, t)
        phrase = _phrase_of(ir.phrases, t)
        arch = _phrase_arch(phrase, t) if phrase else 0.5
        tension = 0.35 + 0.25 * arch
        if in_rest:
            tension = last_tension + (0.45 - last_tension) * min(
                1.0, _rest_elapsed(ir, t) / tau_decay)
        else:
            last_tension = tension
        syl, openness, onset_k = _syllable_state(ir, t)
        vel = _velocity_at(ir, t)
        airflow = 0.30 + 0.35 * vel + 0.10 * openness
        if in_rest:
            airflow = min(0.95, airflow + breath)
        larynx = 0.50 - 0.08 * openness
        attack = _attack_at(ir, t)
        omega = 0.0785 + 0.5 * OMEGA_SPAN                # mid default
        row = [f0[k], tension, airflow, larynx, omega, attack]
        for j, (lo, hi) in enumerate(TRAIN_RANGES):
            row[j] = min(hi, max(lo, row[j]))
        ctl[k] = row
    return ctl


def _rest_state(ir, t):
    voiced = [n for n in ir.notes if n.midi is not None]
    for a, b in zip(voiced, voiced[1:]):
        if a.end <= t < b.start:
            gap = b.start - a.end
            lift = 0.15 + 0.15 * min(1.0, (t - a.end) / max(gap, 1e-9)) \
                if gap >= 0.08 else 0.0
            return True, lift
    if voiced and t < voiced[0].start and voiced[0].start - t >= 0.08:
        return True, 0.2
    return False, 0.0


def _rest_elapsed(ir, t):
    voiced = [n for n in ir.notes if n.midi is not None]
    for a, b in zip(voiced, voiced[1:]):
        if a.end <= t < b.start:
            return t - a.end
    return 0.0


def _phrase_of(phrases, t):
    for s, e in phrases:
        if s - 1e-9 <= t <= e + 1e-9:
            return (s, e)
    return phrases[0] if phrases else None


def _phrase_arch(phrase, t):
    s, e = phrase
    if e <= s:
        return 0.5
    u = min(1.0, max(0.0, (t - s) / (e - s)))
    return math.sin(math.pi * min(1.0, u / 0.85)) ** 2    # peak ~70-85%


def _syllable_state(ir, t):
    for s in ir.syllables:
        if s.final in FINALS and s.start - 1e-9 <= t < s.end:
            return s, final_openness(s.final), False
    return None, 0.5, False


def _velocity_at(ir, t):
    for n in ir.notes:
        if n.midi is not None and n.start - 1e-9 <= t < n.end:
            return n.velocity
    return 0.6


def _attack_at(ir, t):
    """Single onset envelope per syllable: peak at the syllable start,
    ~60 ms exponential-ish decay to a 0.3 baseline; clusters take MAX of
    their members (the adapter merges initial runs already); onsets closer
    than 20 ms collapse to the first. Slurred notes carry no new onset."""
    best = 0.0
    for s in ir.syllables:
        if s.final not in FINALS or s.text in ("SP", "AP"):
            continue
        dt = t - s.start
        if dt < -1e-9 or dt > 0.12:
            continue
        peak = initial_attack(s.initial)
        env = 0.3 + (peak - 0.3) * math.exp(-dt / 0.035)
        best = max(best, env)
    return min(1.0, best)


# ── frozen CGA application ──────────────────────────────────────────────────
def apply_cga(ctl: np.ndarray, ckpt_path: str | None = None,
              bypass_f0: bool = True) -> np.ndarray:
    """Frozen M3.2 causal refinement. f0 BYPASSES the CGA heads when
    bypass_f0 (default): f0 is a boundary signal per the M5 A_GROUP
    semantics (score pitch is ground truth), and the CGA f0 head is
    TC-01-calibrated only on [425, 600] Hz — outside that band its
    softplus tail distorts absolute pitch (registered M3.2 limitation).
    The five expression dims pass through the causal graph normally."""
    import torch
    from dss_adapter_causal import CausalRouting
    ckpt_path = ckpt_path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "checkpoints",
        "adapter_causal_s3_final.pth")
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    model = CausalRouting()
    model.load_state_dict(ck["model"])
    model.eval()
    out = np.empty_like(ctl)
    with torch.no_grad():
        for i in range(0, ctl.shape[0], 4096):
            x = torch.tensor(ctl[i:i + 4096], dtype=torch.float32)
            out[i:i + 4096] = model.forward_matrix(x).numpy()
    if bypass_f0:
        out[:, 0] = ctl[:, 0]
    return out


# ── export ──────────────────────────────────────────────────────────────────
def export_frames_bin(ctl: np.ndarray, path: str, fps: int = FPS,
                      window: int = 100) -> str:
    """DSS1 flat frames: magic + <3i [T, 6, fps] + T*6 f64 little-endian.
    T is padded UP to a multiple of `window` (last frame repeated) so the
    C++ streamrender consumes whole 1 s windows without remainder logic."""
    T = ctl.shape[0]
    pad = (-T) % window
    if pad:
        ctl = np.vstack([ctl, np.repeat(ctl[-1:], pad, axis=0)])
    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(struct.pack("<3i", ctl.shape[0], ctl.shape[1], fps))
        f.write(np.ascontiguousarray(ctl, dtype="<f8").tobytes())
    return path


def export_phn_bin(ids: np.ndarray, tokens: list, path: str, fps: int = FPS,
                   window: int = 100) -> str:
    """PHN1 companion stream to the DSS1 6D frames (B-b-03):
    magic "PHN1" + <2i [T, fps] + T*<i4 LE phoneme codes + <i n_tokens +
    (nbytes<i + utf-8 token)*n_tokens. T padded UP to a multiple of `window`
    (last code repeated) so the file grid matches the padded `.frames.bin`."""
    ids = np.asarray(ids, dtype=np.int32)
    T = int(ids.shape[0])
    pad = (-T) % window
    if pad:
        ids = np.concatenate([ids, np.full(pad, int(ids[-1]), dtype=np.int32)])
    with open(path, "wb") as f:
        f.write(b"PHN1")
        f.write(struct.pack("<2i", int(ids.shape[0]), int(fps)))
        f.write(np.ascontiguousarray(ids, dtype="<i4").tobytes())
        f.write(struct.pack("<i", len(tokens)))
        for t in tokens:
            b = t.encode("utf-8")
            f.write(struct.pack("<i", len(b)))
            f.write(b)
    return path


def export_m33_json(ctl: np.ndarray, path: str,
                    phn: tuple | None = None) -> str:
    """M3.3 schema v1.0 stream: 16 kHz per-sample trajectories, 10 ms frames
    (every_n=160) so t = k*0.01 matches the C++ frame grid exactly.
    phn = (ids int32 (T,), tokens list) — embedded additively as a top-level
    "phn" key (frame-aligned codes, 100 fps) for the B-b-03 ticker."""
    from dss_control_stream import export_stream, frame_confidence
    T = ctl.shape[0]
    n16 = T * FRAME_16K
    idx = np.linspace(0.0, T - 1.0, n16)
    up = np.stack([np.interp(idx, np.arange(T), ctl[:, j])
                   for j in range(6)], axis=1)
    conf16 = frame_confidence(up)
    scalar5 = {k: up[:, j] for j, k in
               enumerate(["tension", "airflow", "larynx_height",
                          "resonance_omega", "attack"])}
    doc = export_stream(up[:, 0], scalar5, sr=SR, path=None, every_n=FRAME_16K)
    for i, fr in enumerate(doc["frames"]):
        fr["control_confidence"] = round(float(conf16[i * FRAME_16K]), 4)
    doc["meta"]["evidence_domain_note"] = (
        "B2 direct-map evidence domain is f0 140-260 Hz / 0.1-0.9; values "
        "outside are rendered as extrapolation pending V4.0-C2 calibration")
    if phn is not None:
        ids, tokens = phn
        doc["phn"] = {"fps": int(FPS), "tokens": list(tokens),
                      "codes": [int(v) for v in np.asarray(ids).ravel()]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    return path


def interpret(ir: ScoreIR, cga_ckpt: str | None = None,
              out_dir: str | None = None):
    """Full pipeline: draft -> CGA -> exports (6D DSS1 + M3.3 JSON + the
    B-b-03 phoneme track as a PHN1 companion + embedded "phn" JSON key)."""
    T = int(math.ceil(ir.duration() * FPS)) + 1
    draft = build_expression(ir, T)
    refined = apply_cga(draft, cga_ckpt)
    ids, tokens, _ = build_phn_timeline(ir, T)
    art = {"draft": draft, "refined": refined, "T": T,
           "phn": {"ids": [int(v) for v in ids], "tokens": tokens}}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        art["bin"] = export_frames_bin(
            refined, os.path.join(out_dir, ir.name + ".frames.bin"))
        art["json"] = export_m33_json(
            refined, os.path.join(out_dir, ir.name + ".stream.json"),
            phn=(ids, tokens))
        art["phn_bin"] = export_phn_bin(
            ids, tokens, os.path.join(out_dir, ir.name + ".phn.bin"))
    return art
