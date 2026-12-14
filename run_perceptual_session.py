# -*- coding: utf-8 -*-
"""run_perceptual_session: build the first protocol-compliant listening
session (pressed axis) -- the executable upgrade of the blind-pack
listening method.

Upgrades over run_blind_pressed_pack.py (R12 convention):
  * all stimuli loudness-normalized (BS.1770 integrated LUFS, session-wide
    fairness trim) instead of peak-only normalization;
  * the real-singer recording (yueding/012 source) enters the rotation as
    a HIDDEN REFERENCE (unmarked, role only in the session key);
  * two intra-session duplicate items (intra-session reliability, spec 4.2);
  * per-dimension 0-100 continuous ratings (spec dimensions incl. the
    Cantonese-specific ones) instead of ad-hoc 1-5 columns;
  * session manifest records loudness/momentary/true-peak reports,
    randomization seed, reliability structure, and the unblinding rule.

Item names match verify_perceptual_gates_v1.py MATERIAL names so the
agreement analysis can join listener judgments to gate evidence directly.

Run:  python -X utf8 run_perceptual_session.py
      (writes listening_sessions/pressed_axis_p1/ ; wavs stay local-only)
"""
from __future__ import annotations

from pathlib import Path

from listening_protocol import build_session

# Re-blinded 2026-11-03: the old pressed_axis pack's code->config chain was
# surfaced to the owner (sole listener) during task handover, so the session
# is rebuilt with a fresh seed -- new codes stay unpredictable regardless of
# what was seen. Blinding requirement, spec 4.2.
SEED = 20261104
OUT = Path("listening_sessions/pressed_axis_p1")
SESSION_ID = "pressed_axis_p1"
TITLE = "压喉/气泡音轴 · 协议化会话 P1（整曲：月定 012）"

RENDERS = "yueding_012_render/blind_pressed_render"
ITEMS = [
    {"name": "render_p1_legacy", "role": "candidate",
     "wav": f"{RENDERS}/p1_legacy_baseline.wav"},
    {"name": "render_p2_tefix", "role": "candidate",
     "wav": f"{RENDERS}/p2_tefix.wav"},
    {"name": "render_p3_legacy_tail", "role": "candidate",
     "wav": f"{RENDERS}/p3_legacy_tail.wav"},
    {"name": "render_p4_tefix_tail", "role": "candidate",
     "wav": f"{RENDERS}/p4_tefix_tail.wav"},
    {"name": "reference_real", "role": "hidden_reference",
     "wav": "yueding_012_data/yueding_441_012.wav"},
    {"name": "dup_p1", "role": "duplicate", "dup_of": "render_p1_legacy",
     "wav": f"{RENDERS}/p1_legacy_baseline.wav"},
    {"name": "dup_p4", "role": "duplicate", "dup_of": "render_p4_tefix_tail",
     "wav": f"{RENDERS}/p4_tefix_tail.wav"},
]

# spec 7/8 dimensions + naturalness (LISTENER, decided by the listener
# directly, never from signal gates)
DIMS = [
    ("pressed_phonation", "喉部挤压/压喉 (0=严重 100=放松)"),
    ("breathiness", "气声/呼吸感自然度"),
    ("tail_truncation", "词尾自然度 (截尾/膨胀)"),
    ("coda_integrity", "入声字完整性 (日/不/出)"),
    ("tone_contour", "声调/音高忠实度"),
    ("coherence", "协音/拗音 (字调与旋律是否打架)"),
    ("naturalness", "整体自然度 (像真人)"),
]


def main() -> int:
    manifest = build_session(OUT, SESSION_ID, TITLE, ITEMS, DIMS,
                             seed=SEED, sr_out=44100)
    # provenance: this session supersedes the 2026-11-02 pressed_axis blind
    # pack (blind_song/pressed_axis A-D); its wavs are byte-identical to the
    # named renders used here (sha16 verified 2026-11-03), so the old pack's
    # unfilled 1-5 sheet is superseded by this protocol session.
    import json
    mp = OUT / "session_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["source_pack_equivalence"] = {
        "supersedes": "blind_song/pressed_axis (2026-11-02 pack, sheet "
                      "unfilled -> superseded, not judged)",
        "byte_identity_verified": "sha16 of pack A-D == named renders p1-p4 "
                                  "(verified 2026-11-03)",
        "reblind_reason": "old pack code->config chain surfaced during "
                          "handover; fresh seed keeps new codes blind"}
    Path(mp).write_text(json.dumps(m, ensure_ascii=False, indent=1),
                  encoding="utf-8")
    print(f"session {SESSION_ID}: {len(ITEMS)} items -> {OUT}")
    print(f"  codes: {manifest['codes']}")
    print(f"  duplicates={manifest['reliability']['intra_session_duplicates']}"
          f" hidden_refs={manifest['reliability']['hidden_references']}")
    print(f"  lufs_target={manifest['lufs_target']} "
          f"({manifest['lufs_target_status']})")
    eff = {c: r.get("effective_lufs") for c, r in
           manifest["loudness_reports"].items()}
    print(f"  effective LUFS per code: "
          f"{ {c: (round(v, 2) if v is not None else None) for c, v in eff.items()} }")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
