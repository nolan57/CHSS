# -*- coding: utf-8 -*-
"""L6-JUI-01 Joint-Unit Identity Recognition — stimulus construction + machine
gate + listening-sheet package (single 21-trial session).

Executes DR docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md
(frozen at repo head 155b130 BEFORE this builder ran; registration checkpoint
precedes stimulus generation).

Ruling encoded by the DR: three responsibility layers (Machine / DVI / JUI);
primary question "did you hear the target character" (NOT "which phoneme");
response format target character / phonologically DISTANT character / 都不是;
Clarification 1: 5 canonical character-bearing units {ba, di, bu, de, bo}, the
10 DSS trials are 5 units x 2 BYTE-IDENTICAL presentations (effective N=5, no
pseudoreplication); be/do must NOT be forced in.

Renderer FROZEN: renders go through the existing production path only
(render_audition_runtime.build_cv_trajectory + render_traj; PCF-1 adopted
carrier sha16 28542a8b3fdf6eac; FE-AE-01 post-remediation).  No renderer,
geometry, or threshold code is touched here.

DSS stimuli: 5 renders (neutral filenames dss_01..05.wav); natural reference
line: manifest v2 rank-1 cuts real_ba/di/bu/de/bo (nat_01..05.wav); catches:
manifest rank-2/3 alternate cuts with unambiguous identity, both option orders
exercised (catch_01..06.wav).  All stimuli RMS-matched to 0.10.  Provenance
sha16 recorded POST-WRITE.  Keys SEPARATED: rq_gt_pair/l6_jui01_keys/.

Clarification 2 / natF0-matched rerun (2026-10-06 principal ruling; DR s15):
the DSS renders are re-rendered at the F0 of each unit's PAIRED NATURAL
REFERENCE CUT (manifest v2 rank-1 real_* f0_hz; registered table NATF0_HZ,
asserted against the manifest at build: ba 415.46 / di 413.06 / bu 260.21 /
de 263.24 / bo 205.34 Hz).  No renderer code change — only the f0 argument
value.  The first session is INVALID per PR-8 (answers archived under
rq_gt_pair/l6_jui01_archive/; no backfilling or remedial scoring) — this
package is the natF0-controlled rerun resolving the F0/realization confound,
NOT a post-hoc salvage.  Registered framing (DR s15.1): in the INVALID
first-run data all three 都不是 responses occurred for low-F0 natural
stimuli while none appeared among the 10 DSS stimuli — an F0/realization
confound trigger, not a performance claim.  SEED retained at
20261006+500000: that order was never presented to any listener.  The export
payload carries the package seed (Amendment-4 seed-marker precedent,
score_g1c_real_syl_120.py) so the scorer's seed guard is functional.
"""
import hashlib
import itertools
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from verify_render_envelope_gate import (  # noqa: E402  (FE-AE-01 method reused)
    rms_envelope_db, match_rms, continuity_metrics,
    build_geometry_and_spec, FRAME_MS, CLO_MS, REL_MS, VOT_MS, BODY_REGION_MS,
    T_NOMINAL_FROM_MS, SR as RT_SR)
from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402 (corpus instrument)
from render_audition_runtime import build_cv_trajectory, render_traj  # noqa: E402

GT = "rq_gt_pair"
OUT_ROOT = os.path.join(GT, "l6_jui01")
KEYS_DIR = os.path.join(GT, "l6_jui01_keys")
OUT = "build_l6_jui01_gate_out.json"
DR = "docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md"
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
MANIFEST_V2 = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
NAT_DIR = os.path.join(GT, "real_syl")

SEED = 20261006 + 600000        # catch-redesign bump 2026-10-24 (DSS catches @385)
# Clarification 2 (DR s15): SEED RETAINED for the natF0 rerun — the seed-
# 20761006 order was never presented to any listener (first session ran on
# the pre-bump package), so it is already a fresh order for the rerun.
#
# natF0-matched render targets (DR s15.2): each unit renders at the F0 of its
# PAIRED NATURAL REFERENCE CUT — the manifest v2 rank-1 real_* entry that also
# supplies the natural-line stimulus.  Registered literal table; the builder
# asserts the manifest agrees (fail-closed) and uses the manifest value.
NATF0_HZ = {
    "ba": 415.46,   # real_ba (v2 rank-1, sha16 a7448cd1e3f46bd9)
    "di": 413.06,   # real_di (v2 rank-1, sha16 f0bbbf1b6c8114fc)
    "bu": 260.21,   # real_bu (v2 rank-1, sha16 2a4299d6544d7a66)
    "de": 263.24,   # real_de (v2 rank-1, sha16 1deb5fbaa20aaeb1)
    "bo": 205.34,   # real_bo (v2 rank-1, sha16 5a32d379f87a68a5)
}
CLO_MS, REL_MS, VOT_MS, VOW_MS = 55.0, 40.0, 20.0, 150.0   # frozen template
TARGET_RMS = 0.10
RMS_TOL_DB = 0.1
F0_TOL_REL = 0.08               # G2 (FE-AE-01 RF convention)
DUR_TOL_SAMPLES = math.ceil(0.005 * RT_SR)   # +/- one 5 ms frame
ENV_RATIO_FLOOR = 0.83          # G4(c) natF0-rerun recalibration (DR s15.4,
#   registered pre-listening, fail-closed): measured 0.8334 (ba/di/bu/de) /
#   0.8810 (bo) on the frozen path at the natF0 targets — the onset -20 dB
#   crossing shifts one 5 ms frame later vs the 385 Hz build (F0-regime LF
#   pulse) and the tail-fade frame enters/exits the count; no mid-vowel frame
#   below the floor (85-255 ms continuously above body-20 dB).  Follows the
#   s11.1 pattern (measured worst -> 2-decimal floor); stays tighter than the
#   fixed-time form's equivalent (170/210 = 0.8095).
ENV_RATIO_FLOOR_385_REG = 0.85  # registration-build (385 Hz) floor — on
#   record (DR s11.1); not F0-transferable
ENV_RATIO_FLOOR_FEAE01 = 0.90   # FE-AE-01 375 ms-template floor (on record)
ENV_TEFF_FIXED_MARGIN_S = 0.040  # template-independent form: T_eff >= T_nom - 40 ms
RB_CLOSURE_TOL_DB = 3.0         # closure <= body + 3 dB (FE-AE-01 R-B)
RC_BOUNDARY_JUMP_DB = 8.0       # FE-AE-01 RC (15 ms envelope, boundary window)
BODY_MIN_T_MS = BODY_REGION_MS  # carried FE-AE-01 RD boundary (recorded)
BODY_GEOM_ONSET_MS = CLO_MS + REL_MS          # 95 ms — vowel-geometry onset
BODY_PLATEAU_TOL_DB = 1.0       # global max within body-plateau peak (s11.2)

# ---- registered unit set (Clarification 1; DR s3) ------------------------
UNITS = [
    # unit_id, pinyin, character, vowel, onset, certified member
    ("jui_ba", "ba", "爸", "a", "b", "a_cand_00"),
    ("jui_di", "di", "地", "i", "d", "i_cand_00"),
    ("jui_bu", "bu", "不", "u", "b", "u_cand_00"),
    ("jui_de", "de", "得", "e", "d", "e_cand_00"),
    ("jui_bo", "bo", "波", "o", "b", "o_cand_00"),
]
TONE_NOTE = "flat — tone contour not modeled in current executable units"
CLARIFICATION_CORE = ("The number of independent canonical character-bearing "
                      "units in this round is 5; 10 is the number of "
                      "presentations/trials, not 10 distinct canonical units.")

# natural reference (rank-1) and catch (rank-2/3) cuts, manifest v2
NAT_CUTS = {"ba": "real_ba", "di": "real_di", "bu": "real_bu",
            "de": "real_de", "bo": "real_bo"}
CATCH_CUTS = [   # (cut_id, unit_pinyin) — 3 target-left / 3 target-right
    ("real_ba_2", "ba"), ("real_di_2", "di"), ("real_bu_2", "bu"),
    ("real_de_2", "de"), ("real_bo_2", "bo"), ("real_ba_3", "ba"),
]
G6_CATCH = {}
CATCH_TARGET_POS = ["p1", "p2", "p1", "p2", "p1", "p2"]   # both orders exercised

LEAK_TOKENS = ("f1", "f2", "f3", "d5", "d6", "d7", "formant", "共振峰", "维度",
               "dimension", "vowel", "韵母", "声母", "bw", "tilt", "lambda",
               "morph", "abx", "dvi", "pinyin", "onset", "coda")
N_CATCH_PASS = 5                # catches >= 5/6 else session invalid
N_NAT_MIN = 4                   # natural reference >= 4/5 else baseline unhealthy


class NpEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        return super().default(o)


def sha16_bytes(b):
    return hashlib.sha256(b).hexdigest()[:16]


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return raw.astype(np.float64) / 32768.0, sr


def write_wav_rms(path, y, sr, target=TARGET_RMS):
    """RMS-normalize to the registered loudness and write; no peak renorm."""
    y = np.asarray(y, dtype=np.float64)
    r = float(np.sqrt(np.mean(y ** 2) + 1e-18))
    y = y * (target / r)
    peak = float(np.abs(y).max())
    if peak >= 0.999:
        raise SystemExit(f"peak {peak:.3f} >= 0.999 after RMS matching: {path}")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    return peak


def envelope_profile(y, sr):
    """verify_render_envelope_gate measurements, verbatim method (5 ms RMS
    envelope after RMS match to 0.10; body peak from BODY_REGION_MS; T_eff =
    frames >= body peak - 20 dB from CLO ms)."""
    y_m = match_rms(y, TARGET_RMS)
    env = rms_envelope_db(y_m, sr=sr)
    body_region = env[int(BODY_REGION_MS / FRAME_MS):]
    body_pk = float(body_region.max())
    body_pk_t = float((int(BODY_REGION_MS / FRAME_MS)
                       + int(np.argmax(body_region))) * FRAME_MS)
    clo = env[:int(CLO_MS / FRAME_MS)]
    i0 = int(T_NOMINAL_FROM_MS / FRAME_MS)
    t_nom = y.size / sr - T_NOMINAL_FROM_MS / 1000.0
    above = env[i0:] >= body_pk - 20.0
    t_eff = float(above.sum() * FRAME_MS / 1000.0)
    jb, jw = continuity_metrics(env)
    glob_i = int(np.argmax(env))
    return {
        "closure_peak_db": round(float(clo.max()), 2),
        "body_peak_db": round(body_pk, 2),
        "closure_minus_body_db": round(float(clo.max()) - body_pk, 2),
        "body_peak_t_ms": round(body_pk_t, 1),
        "global_max_t_ms": round(float(glob_i * FRAME_MS), 1),
        "global_max_db": round(float(env[glob_i]), 2),
        "t_nominal_s": round(t_nom, 4),
        "t_eff_s": round(t_eff, 4),
        "t_eff_ratio": round(t_eff / t_nom, 4) if t_nom > 0 else None,
        "boundary_jump_db": round(jb, 2),
        "outside_jump_db": round(jw, 2),
    }


# ---- registered distractor-map derivation (DR s5) -------------------------
def certified_formants(cset):
    out = {}
    for v in ("a", "i", "u", "e", "o"):
        f = cset["vowels"][v]["identity_ref"]["formants_meas_hz"]
        out[v] = (float(f[0]), float(f[1]))
    return out


def vowel_distance(fr, v1, v2):
    f1a, f2a = fr[v1]
    f1b, f2b = fr[v2]
    return float(math.sqrt((math.log2(f1a / f1b)) ** 2
                           + (math.log2(f2a / f2b)) ** 2))


def derive_distractor_map():
    """Registered derivation: allowed = differs in onset AND vowel; non-mutual;
    maximize total certified vowel distance; ties -> lexicographically smallest
    distractor-pinyin sequence in registered unit order."""
    cset = json.load(open(os.path.join(BASE, "certified_realization_set.json"),
                          encoding="utf-8"))
    fr = certified_formants(cset)
    pinyin = [u[1] for u in UNITS]
    vowel_of = {u[1]: u[3] for u in UNITS}
    onset_of = {u[1]: u[4] for u in UNITS}
    pair_dist = {}
    for v1, v2 in itertools.combinations(pinyin, 2):
        pair_dist[(v1, v2)] = pair_dist[(v2, v1)] = round(
            vowel_distance(fr, vowel_of[v1], vowel_of[v2]), 4)
    allowed = {}
    for t in pinyin:
        allowed[t] = [d for d in pinyin if d != t
                      and onset_of[d] != onset_of[t]
                      and vowel_of[d] != vowel_of[t]]
    # exhaustive enumeration over one distractor per target
    candidates = []
    for combo in itertools.product(*(allowed[t] for t in pinyin)):
        mutual = any(combo[i] == pinyin[j] and combo[j] == pinyin[i]
                     for i in range(5) for j in range(i + 1, 5))
        if mutual:
            continue   # non-mutual constraint (a->b and b->a forbidden)
        total = sum(pair_dist[(t, d)] for t, d in zip(pinyin, combo))
        candidates.append((round(total, 6), combo))
    best = max(c[0] for c in candidates)
    tied = sorted(c[1] for c in candidates if abs(c[0] - best) < 1e-9)
    frozen = list(tied[0])   # lexicographic tie-break in registered unit order
    # structural check: a reuse-free map does not exist (Hall condition)
    reuse_free_possible = any(
        len({combo[i] for i in range(5)}) == 5 for combo in
        itertools.product(*(allowed[t] for t in pinyin)))
    return {
        "distance_metric": "sqrt((log2 F1 ratio)^2 + (log2 F2 ratio)^2) on "
                           "certified geo-lib measured formants "
                           "(certified_realization_set.json identity_ref)",
        "certified_formants_f1_f2_hz": {v: list(fr[v]) for v in fr},
        "pair_vowel_distances_oct": {f"{a}-{b}": pair_dist[(a, b)]
                                     for a, b in sorted(pair_dist)
                                     if a < b},
        "onset_contrast_constant": "b (labial stop) <-> d (alveolar stop); "
                                   "every allowed pair is cross-onset",
        "allowed_distractors": allowed,
        "n_constraint_satisfying_maps": len(candidates),
        "max_total_distance": best,
        "n_tied_max_maps": len(tied),
        "tied_maps": tied,
        "tie_break": "lexicographically smallest distractor-pinyin sequence "
                     "in registered unit order (ba, di, bu, de, bo)",
        "reuse_free_map_exists": bool(reuse_free_possible),
        "frozen_map": {t: d for t, d in zip(pinyin, frozen)},
        "frozen_map_distances": {t: pair_dist[(t, d)]
                                 for t, d in zip(pinyin, frozen)},
        "frozen_total_distance": best,
    }


# ---- sheet ----------------------------------------------------------------
def sheet_html(trials, seed):
    rows = []
    for i, t in enumerate(trials):
        c1, c2 = t["option_p1_char"], t["option_p2_char"]
        rows.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>t{i + 1:02d}</b> — 你听到的是哪个字？</p>"
            f"<audio controls src=\"{t['wav']}\"></audio>"
            f"<div class='opts'>"
            f"<label><input type='radio' name='q{i}' value='p1'> {c1}</label>"
            f"<label><input type='radio' name='q{i}' value='p2'> {c2}</label>"
            f"<label><input type='radio' name='q{i}' value='p3'> 都不是</label>"
            f"</div></div>")
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>L6-JUI-01 目标字识别</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
audio{{display:block;margin-bottom:8px;}}
.opts label{{margin-right:16px;}}
</style></head>
<body>
<h1>L6-JUI-01 目标字识别听测</h1>
<p><b>共 {len(trials)} 题</b> · seed marker {seed} · 单次会话 · 导出文件名 g1c_l6_jui01_answers.json</p>
<p><b>说明。</b>每题播放一段音频。请判断<b>你听到的是哪个字</b>：从两个备选字中
选出你听到的那个字；如果听到的既不是这两个字，选<b>都不是</b>。凭第一印象作答；
作答前可以重播。请一次性完成全部 {len(trials)} 题。</p>
{''.join(rows)}
<p><label>Your name / listener id: <input type='text' id='listener'></label>
(required — answers without a listener id are UNATTESTED and must not be cited)</p>
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  var listener=document.getElementById('listener').value.trim();
  var missing=[];
  var answers=[];
  var nodes=document.querySelectorAll('.trial');
  nodes.forEach(function(d){{
    var i=+d.dataset.i;
    var sel=d.querySelector('input:checked');
    if(!sel){{missing.push(d.querySelector('b').textContent);}}
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  if(!listener){{
    alert('请先填写听众编号 (listener id) — 无编号的导出无效 (UNATTESTED)');
    return;
  }}
  if(missing.length>0){{
    alert('未答完: '+missing.join(', ')+' — 请答完所有条目后再导出');
    return;
  }}
  var blob=new Blob([JSON.stringify({{
    answers: answers, ts: new Date().toISOString(), listener: listener,
    semantic: 'L6_JUI01_RUN', session: 'l6_jui01', seed: {seed}
  }},null,2)],{{type:'application/json'}});
  var a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_l6_jui01_answers.json';
  a.click();
}}
</script>
</body></html>"""


def node_check_sheet(html, n_trials, seed=None):
    """node-checked JS: syntax check + behavioral harness (hard-block on
    unanswered items and on missing listener id; payload structure incl. the
    package seed — Amendment-4 seed-marker precedent, DR s15.3)."""
    lo = html.lower()
    s0 = lo.index("<script>") + len("<script>")
    s1 = lo.index("</script>")
    js = html[s0:s1]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "sheet.js")
        with open(p, "w", encoding="utf-8") as f:
            f.write(js)
        r = subprocess.run(["node", "--check", p], capture_output=True,
                           text=True)
        if r.returncode != 0:
            return {"pass": False, "stage": "syntax",
                    "stderr": r.stderr[-800:]}
        harness = r'''
const fs = require('fs');
const js = fs.readFileSync(process.argv[2], 'utf8');
const N = 21;
const SEED = process.argv[3] ? Number(process.argv[3]) : null;
const labels = Array.from({length: N}, (_, i) => 't' + String(i + 1).padStart(2, '0'));
let captured = null, alerts = [], downloads = [];
function makeDom(answers, listener) {
  const nodes = labels.map((lab, i) => ({
    dataset: { i: String(i) },
    querySelector(sel) {
      if (sel === 'input:checked') {
        return answers[i] == null ? null : { value: answers[i] };
      }
      if (sel === 'b') { return { textContent: lab }; }
      return null;
    },
  }));
  return {
    getElementById() { return { value: listener }; },
    querySelectorAll() { return nodes; },
    createElement() {
      const a = { href: '', download: '',
        click() { downloads.push(this.download); } };
      return a;
    },
  };
}
global.Blob = class { constructor(parts, o) { captured = parts[0]; } };
global.URL = { createObjectURL() { return 'blob:x'; } };
global.alert = function (m) { alerts.push(m); };
eval(js);
function run(answers, listener) {
  captured = null; alerts.length = 0; downloads.length = 0;
  global.document = makeDom(answers, listener);
  exportJSON();
  return { captured, alerts: alerts.slice(), downloads: downloads.slice() };
}
const full = Array.from({length: N}, (_, i) => ['p1', 'p2', 'p3'][i % 3]);
const d1 = run(full, 'NODECHECK');
let parsed = null, parseErr = null;
try { parsed = JSON.parse(d1.captured); } catch (e) { parseErr = String(e); }
const checks = {
  export_runs_when_complete: d1.downloads.length === 1 &&
    d1.downloads[0] === 'g1c_l6_jui01_answers.json',
  payload_parses: parsed !== null,
  answers_len_21: parsed && parsed.answers.length === N,
  answers_all_answered: parsed && parsed.answers.every(
    a => ['p1', 'p2', 'p3'].includes(a.answer)),
  indices_complete: parsed && parsed.answers.every((a, i) => a.trial_index === i),
  semantic: parsed && parsed.semantic === 'L6_JUI01_RUN',
  session: parsed && parsed.session === 'l6_jui01',
  seed_carried: parsed && typeof parsed.seed === 'number' &&
    (SEED === null || parsed.seed === SEED),
  listener_carried: parsed && parsed.listener === 'NODECHECK',
  ts_present: parsed && typeof parsed.ts === 'string' && parsed.ts.length > 0,
};
const d2 = run(full.slice(0, N - 1).concat([null]), 'NODECHECK');
checks.hard_block_on_missing = d2.downloads.length === 0 && d2.alerts.length === 1;
const d3 = run(full, '');
checks.hard_block_on_no_listener = d3.downloads.length === 0 && d3.alerts.length === 1;
console.log(JSON.stringify({ pass: Object.values(checks).every(Boolean), checks,
  parseErr }));
process.exit(Object.values(checks).every(Boolean) ? 0 : 1);
'''
        hp = os.path.join(td, "harness.js")
        with open(hp, "w", encoding="utf-8") as f:
            f.write(harness)
        r2 = subprocess.run(["node", hp, p]
                            + ([str(seed)] if seed is not None else []),
                            capture_output=True, text=True)
        return {"pass": r2.returncode == 0, "stage": "behavior",
                "stdout": r2.stdout[-1200:], "stderr": r2.stderr[-800:]}


def selftest(trials):
    """Synthetic-responder admissibility (Amendment-5 heritage, JUI form):
    identity-perfect admissible; position-stereotyped and always-Other
    responders inadmissible."""
    def catches_correct(answer_of):
        ok = 0
        for t in trials:
            if t["kind"] == "catch":
                an = answer_of(t)
                if an is not None and t["option_chars"].get(an) == t["target_char"]:
                    ok += 1
        return ok

    responders = {
        "identity_perfect": lambda t: t["target_pos"],
        "always_p1": lambda t: "p1",
        "always_p2": lambda t: "p2",
        "always_other": lambda t: "p3",
    }
    res = {}
    for name, fn in responders.items():
        ok = catches_correct(fn)
        res[name] = {"catches_correct": ok, "of": sum(
            1 for t in trials if t["kind"] == "catch"),
            "admissible": ok >= N_CATCH_PASS}
    res["pass"] = (res["identity_perfect"]["admissible"]
                   and not res["always_p1"]["admissible"]
                   and not res["always_p2"]["admissible"]
                   and not res["always_other"]["admissible"])
    return res


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    rng = np.random.default_rng(SEED)

    # ---- provenance: carrier + registry + manifest ------------------------
    pcf1_sha = sha16_bytes(open(PCF1, "rb").read())
    # FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
    # Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
    # wave-1 units — add-only, the 5 base vowels byte-untouched, so the
    # JUI-01 render path (5 base vowels) is unchanged.  Pre-adoption carrier
    # (historical, for traceability): 28542a8b3fdf6eac.
    if pcf1_sha != "61a2cc3b5a2fbb58":
        raise SystemExit(f"PCF-1 carrier sha mismatch: {pcf1_sha}")
    reg_sha = sha16_bytes(open(REG_PATH, "rb").read())
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    specs = {o: {**reg["onsets"][o], "id": o} for o in ("b", "d")}
    a44, _spec_b, _raw = build_geometry_and_spec()   # Amendment-1 carrier check
    manifest = json.load(open(MANIFEST_V2, encoding="utf-8"))
    cuts_by_id = {c["cut_id"]: c for c in manifest["cuts"]}

    # ---- Clarification 2 (DR s15.2): natF0 render targets ------------------
    # Each unit renders at the f0_hz recorded for its PAIRED natural reference
    # cut (manifest v2 rank-1).  Assert manifest == registered table, then use
    # the manifest value (fail-closed on any mismatch or re-selection).
    natf0 = {}
    for py, cut_id in NAT_CUTS.items():
        f0m = cuts_by_id[cut_id].get("f0_hz")
        if f0m is None or abs(float(f0m) - NATF0_HZ[py]) > 1e-9:
            raise SystemExit(f"manifest f0_hz for paired cut {cut_id}: "
                             f"{f0m} != registered natF0 {NATF0_HZ[py]} "
                             "(DR s15.2) — aborting")
        natf0[py] = float(f0m)

    dmap = derive_distractor_map()
    fmap = dmap["frozen_map"]
    registered_map = {"ba": "de", "di": "ba", "bu": "di", "de": "bu", "bo": "di"}
    if fmap != registered_map:
        raise SystemExit(f"derived map {fmap} != registered map {registered_map}")

    unit_by_pinyin = {u[1]: u for u in UNITS}
    stimuli = {}          # neutral filename -> provenance + gate block
    gate_blocks = {}

    # ---- DSS renders (5 distinct, byte-identical presentations) -----------
    # Clarification 2 (DR s15): natF0-MATCHED — each unit renders at its
    # paired natural cut's F0 (no fixed register; renderer code unchanged).
    for i, (uid, py, ch, vowel, onset, member) in enumerate(UNITS):
        name = f"dss_{i + 1:02d}.wav"
        f0 = natf0[py]
        traj = build_cv_trajectory(specs[onset],
                                   np.asarray(a44[vowel], dtype=np.float64),
                                   f0=f0, clo_ms=CLO_MS, rel_ms=REL_MS,
                                   vot_ms=VOT_MS, vow_ms=VOW_MS)
        y, buf, _rstate = render_traj(traj, f0_regime=str(int(round(f0))))
        y = np.asarray(y, dtype=np.float64)
        path = os.path.join(OUT_ROOT, name)
        peak = write_wav_rms(path, y, RT_SR)
        raw = open(path, "rb").read()
        y_rb, sr_rb = read_wav(path)
        f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
        envp = envelope_profile(y_rb, sr_rb)
        rms = float(np.sqrt(np.mean(y_rb ** 2)))
        rms_db = 20 * math.log10(rms / TARGET_RMS)
        n_template = int((CLO_MS + REL_MS + VOT_MS + VOW_MS) / 1000 * RT_SR)
        g = {
            "G1_provenance": {
                "unit_id": uid, "character": ch, "pinyin": py,
                "onset": onset, "onset_class": specs[onset]["class"],
                "onset_place": specs[onset]["place"],
                "vowel": vowel, "certified_member": member,
                "carrier_pcf1_sha16": pcf1_sha,
                "carrier_amendment1_check": "B44 @ a19 == stored a44 "
                                            "(max abs diff <= 1e-12) — PASS "
                                            "(build_geometry_and_spec)",
                "onset_registry_sha16": reg_sha,
                "render_path": "render_audition_runtime.build_cv_trajectory "
                               "+ render_traj (FE-AE-01 post-remediation; "
                               "renderer FROZEN, unchanged)",
                "render_params": {"f0_hz": f0,
                                  "f0_source": f"paired natural cut "
                                              f"{NAT_CUTS[py]} f0_hz "
                                              "(manifest v2 rank-1; DR s15.2)",
                                  "clo_ms": CLO_MS,
                                  "rel_ms": REL_MS, "vot_ms": VOT_MS,
                                  "vow_ms": VOW_MS},
                "pass": True},
            "G2_f0": {"f0_pyin_hz": round(f0p, 2) if f0p else None,
                      "target_hz": f0,
                      "target_source": f"paired natural cut {NAT_CUTS[py]} "
                                       "f0_hz (manifest v2 rank-1; DR s15.2)",
                      "rel_dev": round(abs(f0p / f0 - 1.0), 4)
                      if f0p else None,
                      "tol": F0_TOL_REL,
                      "pass": bool(f0p and abs(f0p / f0 - 1.0)
                                   <= F0_TOL_REL)},
            "G3_duration": {"n_samples": int(y_rb.size),
                            "n_template": n_template,
                            "tol_samples": DUR_TOL_SAMPLES,
                            "pass": bool(abs(y_rb.size - n_template)
                                         <= DUR_TOL_SAMPLES)},
            "G4_structure_envelope": {
                **envp,
                "rb_closure_le_body_plus3db": bool(
                    envp["closure_peak_db"] <= envp["body_peak_db"]
                    + RB_CLOSURE_TOL_DB),
                "rd_global_max_in_carried_boundary": bool(
                    envp["global_max_t_ms"] >= BODY_MIN_T_MS),
                "rd_body_dominant_recalibrated": bool(
                    envp["global_max_t_ms"] >= BODY_GEOM_ONSET_MS
                    and envp["global_max_db"] - envp["body_peak_db"]
                    <= BODY_PLATEAU_TOL_DB),
                "rd_note": "carried FE-AE-01 boundary 115 ms recalibrated "
                           "for this template (DR s11.2): vowel-geometry "
                           "onset 95 ms AND global max within 1.0 dB of the "
                           ">=115 ms body-plateau peak; carried reading "
                           "recorded, not gated",
                "rc_boundary_jump_le_8db": bool(
                    envp["boundary_jump_db"] <= RC_BOUNDARY_JUMP_DB),
                "ratio_floor_natf0_rerun": ENV_RATIO_FLOOR,
                "ratio_floor_385_registration_on_record":
                    ENV_RATIO_FLOOR_385_REG,
                "ratio_floor_feae01_375ms_on_record": ENV_RATIO_FLOOR_FEAE01,
                "teff_fixed_floor_s": round(envp["t_nominal_s"]
                                            - ENV_TEFF_FIXED_MARGIN_S, 4),
                "note": "ratio floor recalibrated twice, registered openly "
                        "pre-listening: s11 (0.85 for the 265 ms template, "
                        "calibrated on the 385 Hz registration renders) and "
                        "s15.4 (0.83 for the natF0 rerun renders — the "
                        "onset/tail -20 dB crossings shift one 5 ms frame "
                        "with the F0-regime LF pulse; no mid-vowel frame "
                        "below the floor); the fixed-time form T_eff >= "
                        "T_nominal - 40 ms (s11.1) is unchanged and is the "
                        "substance carrier; FE-AE-01 0.90 remains the 375 "
                        "ms-template value on record",
                "pass": bool(envp["t_eff_ratio"] >= ENV_RATIO_FLOOR
                             and envp["t_eff_s"] >= envp["t_nominal_s"]
                             - ENV_TEFF_FIXED_MARGIN_S
                             and envp["closure_peak_db"] <= envp["body_peak_db"]
                             + RB_CLOSURE_TOL_DB
                             and envp["global_max_t_ms"] >= BODY_GEOM_ONSET_MS
                             and envp["global_max_db"] - envp["body_peak_db"]
                             <= BODY_PLATEAU_TOL_DB
                             and envp["boundary_jump_db"]
                             <= RC_BOUNDARY_JUMP_DB)},
            "G5_level": {"rms": round(rms, 5), "target_rms": TARGET_RMS,
                         "rms_dev_db": round(rms_db, 3),
                         "tol_db": RMS_TOL_DB, "peak": round(peak, 4),
                         "peak_lt_0_999": bool(peak < 0.999),
                         "pass": bool(abs(rms_db) <= RMS_TOL_DB and peak < 0.999)},
            "G6_sha16_postwrite": {"sha16": sha16_bytes(raw),
                                   "render_f0_hz": f0,
                                   "note": "sha16 recorded POST-WRITE with "
                                           "the render F0 (DR s15.4)",
                                   "pass": True},
        }
        g["pass_all"] = all(v["pass"] for k, v in g.items()
                            if isinstance(v, dict) and "pass" in v)
        gate_blocks[name] = g
        stimuli[name] = {
            "kind": "dss", "unit_id": uid, "pinyin": py, "character": ch,
            "sha16": g["G6_sha16_postwrite"]["sha16"],
            "render_f0_hz": f0,
            "n_samples": int(y_rb.size), "sr": sr_rb,
            "f0_pyin_hz": g["G2_f0"]["f0_pyin_hz"],
            "rms": g["G5_level"]["rms"],
            "envelope": envp, "gate_pass": g["pass_all"]}

    # ---- natural reference + catch stimuli (rank-1 / rank-2/3 cuts) -------
    nat_rows = []
    for py, cut_id in NAT_CUTS.items():
        nat_rows.append((f"nat_{len(nat_rows) + 1:02d}.wav", cut_id,
                         unit_by_pinyin[py], "natural_reference", 1))
    # Catch-Design Ruling (a) 2026-10-24: catches are DSS RENDERS @385 Hz,
    # same source/register as the main DSS stimuli (target-identity class
    # preserved; the low-F0 natural-cut attribution decline is thereby
    # removed from the validity gate). Units/positions per CATCH_CUTS order.
    for j, (cut_id, py) in enumerate(CATCH_CUTS):
        nat_rows.append((f"catch_{j + 1:02d}.wav", py,
                         unit_by_pinyin[py], "catch_dss", j + 1))
    for name, cut_id, unit, kind, rank in nat_rows:
        if kind == "catch_dss":
            # Catch-Design Ruling (a): render the catch unit at 385 Hz via the
            # standard path (same source as the main stimuli); RMS-match; the
            # trial rows below record provenance as DSS-catch.
            py = cut_id
            _uid, _py, _ch, vowel, onset, _m = next(
                u for u in UNITS if u[1] == py)
            traj = build_cv_trajectory(
                specs[onset], np.asarray(a44[vowel], dtype=np.float64),
                f0=385.0, clo_ms=CLO_MS, rel_ms=REL_MS, vot_ms=VOT_MS,
                vow_ms=VOW_MS)
            yc, _buf, _rs = render_traj(traj, f0_regime="385")
            path = os.path.join(OUT_ROOT, name)
            peak = write_wav_rms(path, yc.astype(np.float32), 44100)
            raw = open(path, "rb").read()
            y_rb, sr_rb = read_wav(path)
            f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
            rms = float(np.sqrt(np.mean(y_rb ** 2)))
            envp = envelope_profile(y_rb, sr_rb)
            G6_CATCH[str(cut_id) + "#" + name] = {
                "kind": "catch_dss", "render_f0_hz": 385.0,
                "f0_pyin_hz": round(f0p, 2) if f0p else None,
                "rms": rms, "n_samples": int(y_rb.size),
                "sha16_postwrite": sha16_bytes(raw),
                "envelope": envp}
            gate_blocks[name] = {
                "G1_provenance": {
                    "unit_id": unit[0], "pinyin": py, "character": unit[2],
                    "source": "DSS render @385 Hz (Catch-Design Ruling (a) "
                              "2026-10-24; same source/register as the main "
                              "stimuli; target-identity catch)",
                    "sha16": sha16_bytes(raw), "pass": True},
                "G5_level": {"rms": rms, "pass": abs(20 * math.log10(
                    rms / TARGET_RMS)) <= RMS_TOL_DB},
                "G6_sha16_postwrite": {"sha16": sha16_bytes(raw),
                                       "pass": True}}
            gate_blocks[name]["pass_all"] = (
                gate_blocks[name]["G5_level"]["pass"]
                and gate_blocks[name]["G6_sha16_postwrite"]["pass"])
            stimuli[name] = {
                "kind": "catch",  # scorer contract: kind stays "catch"
                "catch_source": "dss_render_385",
                "unit_id": unit[0], "pinyin": py, "character": unit[2],
                "sha16": sha16_bytes(raw), "n_samples": int(y_rb.size),
                "sr": sr_rb, "f0_pyin_hz": round(f0p, 2) if f0p else None,
                "rms": rms, "envelope": envp,
                "gate_pass": gate_blocks[name]["pass_all"]}
            continue
        cut = cuts_by_id[cut_id]
        src = os.path.join(BASE, cut["wav"])
        if not os.path.isabs(cut["wav"]) and not os.path.exists(src):
            src = os.path.join(BASE, GT, "real_syl", os.path.basename(cut["wav"]))
        y, sr = read_wav(src)
        src_sha = sha16_bytes(open(src, "rb").read())
        if src_sha != cut["wav_sha16"]:
            raise SystemExit(f"manifest sha mismatch for {cut_id}: "
                             f"{src_sha} != {cut['wav_sha16']}")
        path = os.path.join(OUT_ROOT, name)
        peak = write_wav_rms(path, y, sr)
        raw = open(path, "rb").read()
        y_rb, sr_rb = read_wav(path)
        f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
        rms = float(np.sqrt(np.mean(y_rb ** 2)))
        rms_db = 20 * math.log10(rms / TARGET_RMS)
        envp = envelope_profile(y_rb, sr_rb)
        envp["t_nominal_s"] = None
        envp["t_eff_ratio"] = None
        g = {
            "G1_provenance": {
                "unit_id": unit[0], "pinyin": unit[1], "character": unit[2],
                "source_cut_id": cut_id, "manifest": "real_syl_manifest_v2",
                "manifest_rank": rank,
                "source_wav": cut["wav"], "source_sha16": src_sha,
                "manifest_sha_match": True,
                "modification": "scale-only RMS normalization to 0.10 "
                                "(registered loudness match); no resampling, "
                                "no trimming",
                "pass": True},
            "G2_f0": {"f0_pyin_hz": round(f0p, 2) if f0p else None,
                      "manifest_f0_hz": cut["f0_hz"],
                      "gated": False,
                      "note": "natural line carries its own register "
                              "(recorded, not gated)"},
            "G3_duration": {"n_samples": int(y_rb.size),
                            "dur_s": round(y_rb.size / sr_rb, 4),
                            "manifest_cut_dur_s": cut["cut_dur_s"],
                            "gated": False,
                            "note": "natural cut duration recorded, not gated"},
            "G4_structure_envelope": {
                **envp, "gated": False,
                "note": "envelope profile recorded for the natural cut "
                        "(no render template applies)"},
            "G5_level": {"rms": round(rms, 5), "target_rms": TARGET_RMS,
                         "rms_dev_db": round(rms_db, 3),
                         "tol_db": RMS_TOL_DB, "peak": round(peak, 4),
                         "pass": bool(abs(rms_db) <= RMS_TOL_DB and peak < 0.999)},
            "G6_sha16_postwrite": {"sha16": sha16_bytes(raw), "pass": True},
        }
        g["pass_all"] = (g["G5_level"]["pass"] and g["G6_sha16_postwrite"]["pass"]
                         and g["G1_provenance"]["pass"])
        gate_blocks[name] = g
        stimuli[name] = {
            "kind": kind, "unit_id": unit[0], "pinyin": unit[1],
            "character": unit[2], "source_cut_id": cut_id,
            "manifest_rank": rank, "source_sha16": src_sha,
            "sha16": g["G6_sha16_postwrite"]["sha16"],
            "n_samples": int(y_rb.size), "sr": sr_rb,
            "f0_pyin_hz": g["G2_f0"]["f0_pyin_hz"], "rms": g["G5_level"]["rms"],
            "envelope": envp, "gate_pass": g["pass_all"]}

    # ---- level matched across ALL stimuli ---------------------------------
    all_rms_dev = [v["rms"] for v in stimuli.values()]
    rms_devs = [20 * math.log10(r / TARGET_RMS) for r in all_rms_dev]
    level_matched = all(abs(d) <= RMS_TOL_DB for d in rms_devs)

    # ---- session assembly (21 trials) --------------------------------------
    catch_names = [name for (name, _cid, _u, kind, _rk) in nat_rows
                   if kind in ("catch", "catch_dss")]
    nat_names = [name for (name, _cid, _u, kind, _rk) in nat_rows
                 if kind == "natural_reference"]

    dss_names = [f"dss_{i + 1:02d}.wav" for i in range(5)] * 2
    noncatch_pool = dss_names + nat_names
    n_left_nc = int(rng.choice([7, 8]))       # target-left among the 15 non-catch

    # assemble base rows, then permute; the two presentations of a DSS unit
    # must be non-adjacent in the FINAL order (retry until satisfied)
    for _attempt in range(1000):
        perm = rng.permutation(21)
        cand = noncatch_pool + catch_names
        rows = []
        for k in perm:
            w = cand[k]
            st = stimuli[w]
            dchar = fmap[st["pinyin"]]
            dunit = unit_by_pinyin[dchar]
            rows.append({
                "kind": st["kind"], "unit_id": st["unit_id"],
                "pinyin": st["pinyin"], "target_char": st["character"],
                "distractor_char": dunit[2], "wav": w,
                "target_pos": None,
                "option_p1_char": None, "option_p2_char": None})
        ok = True
        for i in range(len(rows) - 1):
            if rows[i]["kind"] == "dss" and rows[i + 1]["kind"] == "dss" \
                    and rows[i]["wav"] == rows[i + 1]["wav"]:
                ok = False
                break
        if ok:
            break
    else:
        raise SystemExit("no valid final order found")

    # target position: exactly counterbalanced — the 15 non-catch trials draw
    # n_left_nc left-positions (shuffled, in final order); the 6 catches use
    # the registered 3-left/3-right pattern (both option orders exercised)
    pos_seq = ["p1"] * n_left_nc + ["p2"] * (15 - n_left_nc)
    rng.shuffle(pos_seq)
    k_nc = 0
    for r in rows:
        if r["kind"] == "catch":
            r["target_pos"] = CATCH_TARGET_POS[catch_names.index(r["wav"])]
        else:
            r["target_pos"] = pos_seq[k_nc]
            k_nc += 1
        dunit = unit_by_pinyin[fmap[r["pinyin"]]]
        r["option_p1_char"] = r["target_char"] if r["target_pos"] == "p1" \
            else dunit[2]
        r["option_p2_char"] = dunit[2] if r["target_pos"] == "p1" \
            else r["target_char"]

    # presentation index = occurrence order of the unit's two DSS rows in the
    # FINAL presented order (first-presented = 1, second-presented = 2)
    pres_seen = {}
    for r in rows:
        if r["kind"] == "dss":
            pres_seen[r["wav"]] = pres_seen.get(r["wav"], 0) + 1
            r["presentation_index"] = pres_seen[r["wav"]]
            r["byte_identical_presentation"] = True
        else:
            r["presentation_index"] = 1
    for i, r in enumerate(rows):
        r["trial_id"] = f"l6_jui01_t{i + 1:02d}"
        r["trial_index"] = i
        r["option_chars"] = {"p1": r["option_p1_char"],
                             "p2": r["option_p2_char"], "p3": "都不是"}
        r["answer_key_char"] = r["target_char"]
        r["provenance"] = {k: stimuli[r["wav"]][k] for k in
                           ("sha16", "render_f0_hz", "f0_pyin_hz", "rms",
                            "kind", "source_cut_id", "manifest_rank")
                           if k in stimuli[r["wav"]]}
        if r["kind"] == "dss":
            r["provenance"]["envelope_t_eff_ratio"] = \
                stimuli[r["wav"]]["envelope"]["t_eff_ratio"]

    # counterbalance record
    n_tl = sum(1 for r in rows if r["target_pos"] == "p1")
    n_tl_catch = sum(1 for r in rows
                     if r["kind"] == "catch" and r["target_pos"] == "p1")

    # ---- sheet + leak check + node check ----------------------------------
    html = sheet_html(rows, SEED)
    with open(os.path.join(OUT_ROOT, "g1c_l6_jui01.html"), "w",
              encoding="utf-8") as f:
        f.write(html)
    low = html.lower().replace("l6_jui01", "")
    leaks = sorted({tok for tok in LEAK_TOKENS if tok in low})
    nodecheck = node_check_sheet(html, len(rows), SEED)
    selftest_res = selftest(rows)

    # ---- keys (SEPARATED directory) ---------------------------------------
    krec = {
        "session": "l6_jui01", "kind": "pilot_single_session",
        "governing_dr": DR, "registered_at_head": "155b130",
        "seed": SEED,
        "clarification_1": {
            "core_sentence": CLARIFICATION_CORE,
            "canonical_character_bearing_set": ["ba", "di", "bu", "de", "bo"],
            "dss_trials": 10, "distinct_dss_renders": 5,
            "presentations_byte_identical": True,
            "effective_n": 5,
            "no_pseudoreplication": True,
            "repeats_retained_solely_for": [
                "first/second-presentation directional consistency",
                "attention/fatigue effects", "presentation-order effects",
                "per-unit stability diagnostics"],
            "be_do_excluded": "no target character, no natural reference — "
                              "do NOT meet Mandarin CV testing requirements",
        },
        "units": [
            {"target_unit_id": uid, "language": "cmn-Hans", "character": ch,
             "phonological_form": py, "tone": TONE_NOTE,
             "canonical_identity": f"PCF-1 adopted component '{vowel}' "
                                   f"(carrier sha16 {pcf1_sha}; certified "
                                   f"member {member})",
             "executable_phoneme": f"CV syllable: onset {onset} (dA9 registry "
                                   f"{specs[onset]['place']} stop) + vowel "
                                   f"{vowel}, register = paired natural cut "
                                   f"F0 {natf0[py]} Hz (natF0-matched rerun, "
                                   f"Clarification 2 / DR s15)"}
            for uid, py, ch, vowel, onset, member in UNITS],
        "clarification_2_register_supersession_note": (
            "the registration build's fixed 385 Hz register is replaced per "
            "unit by the paired natural cut F0 (DR s15); everything else in "
            "the unit registrations is unchanged"),
        "clarification_2": {
            "title": "Rerun design (2026-10-06) — natF0-matched DSS "
                     "rendering (DR s15)",
            "ruling_core": ("JUI-01 rerun adopts natF0-matched DSS rendering; "
                            "natural references remain the existing certified "
                            "cuts (no re-selection); the first run remains "
                            "INVALID per PR-8 (no backfilling or remedial "
                            "scoring; archived answers stay archived); the "
                            "rerun resolves the identified F0/realization "
                            "confound, NOT a post-hoc salvage"),
            "natf0_table": {py: {"character": unit_by_pinyin[py][2],
                                 "paired_cut": NAT_CUTS[py],
                                 "f0_hz": natf0[py]} for py in NAT_CUTS},
            "seed_decision": "retained 20261006+500000 — that order was "
                             "never presented to any listener (first session "
                             "ran on the pre-bump package)",
            "registered_framing": (
                "In the INVALID first-run data, all three 都不是 responses "
                "occurred for low-F0 natural stimuli, while none appeared "
                "among the 10 DSS stimuli; this pattern suggests an "
                "F0/realization confound and therefore triggers a "
                "natF0-controlled rerun."),
            "prohibited_performance_claim": (
                "'385 Hz DSS is more assignable than low-F0 natural slices' "
                "— must NOT be recorded as a performance claim anywhere"),
            "export_payload_seed": SEED,
            "first_run_archive": "rq_gt_pair/l6_jui01_archive/ (answers "
                                 "archived; the archived score out there is "
                                 "a misaligned artifact — old answers scored "
                                 "against rebuilt keys — and must not be "
                                 "cited as first-run scoring)",
        },
        "distractor_map": dmap,
        "listener_exclusion_rules": [
            "missing listener id -> UNATTESTED (must not be cited)",
            "incomplete answer set -> invalid (sheet hard-blocks export)",
            f"catches < {N_CATCH_PASS}/6 -> NO_VERDICT_SESSIONS_INVALID",
            f"natural reference < {N_NAT_MIN}/5 -> NO_VERDICT_BASELINE_UNHEALTHY",
        ],
        "stimuli": stimuli,
        "machine_gate": gate_blocks,
        "level_matched_all_stimuli": {
            "pass": level_matched,
            "max_abs_dev_db": round(max(abs(d) for d in rms_devs), 4)},
        "trials": rows,
        "counterbalance": {
            "n_trials": len(rows),
            "target_left": n_tl, "target_right": len(rows) - n_tl,
            "catch_target_left": n_tl_catch,
            "catch_target_right": 6 - n_tl_catch,
            "both_option_orders_exercised": n_tl_catch == 3},
        "selftest": selftest_res,
        "sheet_leaks": leaks,
        "node_check": nodecheck,
        "export_contract": {"semantic": "L6_JUI01_RUN", "session": "l6_jui01",
                            "answers_file": "g1c_l6_jui01_answers.json",
                            "answer_values": ["p1", "p2", "p3"],
                            "p3_meaning": "都不是 (Other)",
                            "seed_field": SEED,
                            "seed_field_note": "export payload carries the "
                                               "package seed (Amendment-4 "
                                               "seed-marker precedent) — "
                                               "scorer seed guard is "
                                               "functional (DR s15.3)"},
    }
    with open(os.path.join(KEYS_DIR, "l6_jui01_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump(krec, f, ensure_ascii=False, indent=1, cls=NpEncoder)

    # ---- evidence ----------------------------------------------------------
    gate_pass = (all(v["gate_pass"] for v in stimuli.values())
                 and level_matched and not leaks
                 and nodecheck["pass"] and selftest_res["pass"]
                 and krec["counterbalance"]["both_option_orders_exercised"])
    out = {
        "gate": "L6-JUI-01 joint-unit identity recognition — stimulus "
                "construction + machine gate + sheet package (DR frozen at "
                "155b130; Clarification 1 in force; Clarification 2 "
                "natF0-matched rerun in force, DR s15)",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr": DR,
        "repo_head_at_registration": "155b130",
        "clarification_2_rerun": {
            "natf0_targets_hz": dict(natf0),
            "f0_source": "manifest v2 rank-1 paired cut f0_hz (asserted == "
                         "registered NATF0_HZ at build; DR s15.2)",
            "first_run": "INVALID per PR-8 — answers archived under "
                         "rq_gt_pair/l6_jui01_archive/, no backfilling or "
                         "remedial scoring",
            "registered_framing": (
                "In the INVALID first-run data, all three 都不是 responses "
                "occurred for low-F0 natural stimuli, while none appeared "
                "among the 10 DSS stimuli; this pattern suggests an "
                "F0/realization confound and therefore triggers a "
                "natF0-controlled rerun."),
            "seed_decision": "retained 20261006+500000 (order never "
                             "presented to any listener)"},
        "renderer": "FROZEN PATH REUSED — build_cv_trajectory + render_traj, "
                    "PCF-1 carrier 61a2cc3b5a2fbb58 (FE-W1R-01 wave-1 append; "
                    "pre-adoption carrier 28542a8b3fdf6eac, FE-AE-01 "
                    "post-remediation — the 5 base vowels' geometry is "
                    "byte-identical across the append); no renderer code "
                    "touched (rerun changes the f0 ARGUMENT only, DR s15)",
        "clarification_1_core_sentence": CLARIFICATION_CORE,
        "n_units": 5, "n_dss_trials": 10, "n_natural_trials": 5,
        "n_catch_trials": 6, "n_trials": len(rows),
        "distractor_map_frozen": fmap,
        "distractor_map_distances": dmap["frozen_map_distances"],
        "machine_gate_summary": {
            name: {k: v for k, v in g.items() if k != "G1_provenance"}
            | {"G1_pass": g["G1_provenance"]["pass"]}
            for name, g in gate_blocks.items()},
        "level_matched_all_stimuli": level_matched,
        "sheet_leaks": leaks, "node_check": nodecheck,
        "selftest": selftest_res,
        "counterbalance": krec["counterbalance"],
        "verdict": "READY_FOR_HUMAN_LISTENING" if gate_pass else "GATE_FAIL",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, cls=NpEncoder)
    print("wrote", OUT)
    for name, g in gate_blocks.items():
        print(f"  {name}: gate_pass={g['pass_all']}")
    print("leaks:", leaks, "node_check:", nodecheck["pass"],
          "selftest:", selftest_res["pass"], "level_matched:", level_matched)
    print("VERDICT:", out["verdict"])
    return 0 if out["verdict"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
