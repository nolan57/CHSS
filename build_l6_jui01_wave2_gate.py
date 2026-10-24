# -*- coding: utf-8 -*-
"""L6-JUI-01 WAVE 2 — stimulus construction + machine gate + listening-sheet
package (single 24-trial session: 9 units x 2 byte-identical presentations
+ 6 reused base catches).

Executes DR docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-
10-06.md Amendment section 16 (JUI unit-set wave 2, 2026-10-24), registered
BEFORE this builder ran (repo head 3616f32).  The base session package and
the base builder/scorer are byte-untouched (s16: separate wave-2 files).

Registered by Amendment s16:
  - Unit set wave 2 (s16.1): the 9 newly certified/renderable yue units
    唏 hei / 唯 wai / 回 wui / 拋 paau / 侶 leoi / 做 zou / 優 jau / 兆 siu /
    再 zoi — characters exactly per jui_testset_frozen_v1.json (verified
    present for all 9; nothing ambiguous).  8 units render from PCF-1 v2
    components (sha16 61a2cc3b5a2fbb58, FE-W1R-01 append); 再 zoi renders
    its OWN certified static target (nucleus ɔ:i contains uncertified ɔ →
    FE-W1R-01 s4 static-fallback rule) from selected member
    ext1r.jui_再_zoi_cand_00 via the Amendment-1 carrier projection.
    太 taai stays CERTIFICATION_FAILED and excluded.
  - Render F0 (s16.2): 385.0 Hz every unit (natF0 matching NOT applicable —
    no paired natural cuts; jui_identity_measurements_raw.json carries
    F1/F2/F3 formants only; FE-W1R-01 s3 registered limitation reused).
  - Distractor map (s16.3): same registered rule as DR s5 (pair differs in
    onset AND vowel, non-mutual, maximal summed certified vowel distance,
    lexicographic tie-break) derived here by branch-and-bound enumeration
    and ASSERTED equal to the registered frozen map.
  - Presentations (s16.4): 2 byte-identical renders per unit; STRICT
    unit-level rule; effective N = 9, no pseudoreplication.
  - Natural reference (s16.5): NOT extendable (no paired natural cuts);
    session validity = catches >= 5/6 only.
  - Catches (s16.6): the 6 BASE session catch cuts + option pairs REUSED
    (read from the base keys; provenance to manifest v2 sources).
  - Session (s16.9): 24 trials, seed 20761024, sheet g1c_l6_jui01_wave2.html,
    keys SEPARATED rq_gt_pair/l6_jui01_wave2_keys/.

Renderer FROZEN: renders go through the existing production path only
(render_audition_runtime.build_cv_trajectory + render_traj; FE-W1R-01 glide
template + onset inventory consumed as adopted; no renderer code touched).
"""
import hashlib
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

from verify_render_envelope_gate import SR as RT_SR  # noqa: E402
from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402
from render_audition_runtime import build_cv_trajectory, render_traj  # noqa: E402
from build_l6_jui01_gate import (  # noqa: E402  (base builder instruments,
    #   reused unchanged — base package itself untouched)
    sha16_bytes, read_wav, write_wav_rms, envelope_profile, selftest,
    LEAK_TOKENS, NpEncoder, TARGET_RMS, RMS_TOL_DB, F0_TOL_REL,
    CLO_MS, REL_MS, VOT_MS, VOW_MS)
from build_wave1_render_gate import (  # noqa: E402  (FE-W1R-01 gate instruments)
    load_carriers, solver_picks_span, lpc_pick, dd, STATIC_ID_WINDOW_MS,
    THIRD_MS, QUARTER_MS, VOWEL_SPAN_START_MS, VOWEL_SPAN_END_MS,
    ONSET_BODY_DOMINANCE_DB, F0_TARGET, CLOSURE_TOL_DB, D_ID_MAX,
    ENV_RATIO_FLOOR, ENV_TEFF_FIXED_MARGIN_S, BODY_REGION_MS)
from dss_kan.model import GeometryAdapter  # noqa: E402 (Amendment-1 carrier)

GT = "rq_gt_pair"
OUT_ROOT = os.path.join(GT, "l6_jui01_wave2")
KEYS_DIR = os.path.join(GT, "l6_jui01_wave2_keys")
OUT = "build_l6_jui01_wave2_gate_out.json"
DR = "docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md"
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
CSART = os.path.join(BASE, "certified_realization_set.json")
MANIFEST_V2 = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
BASE_KEYS = os.path.join(GT, "l6_jui01_keys", "l6_jui01_keys.json")

PCF1_SHA16 = "61a2cc3b5a2fbb58"      # FE-W1R-01 post-adoption carrier
SESSION = "l6_jui01_wave2"
SEED = 20261024 + 700000             # catch-redesign bump 2026-10-24 (DSS catches @385; disjoint
#   DVI-01/02 seeds)
N_UNITS = 9
N_CATCH = 6
N_CATCH_PASS = 5
DUR_TOL_SAMPLES = math.ceil(0.005 * RT_SR)

# ---- registered unit table (DR s16.1) --------------------------------------
# uid -> (character, jyutping, tone, onset registry id, nucleus,
#         pcf1 component key or None (zoi: certified-set member), glide)
UNITS_W2 = {
    "jui_唏_hei":  ("唏", "hei1",  "1", "h",  "ei",   "ei",  ("e", "i")),
    "jui_唯_wai":  ("唯", "wai2",  "2", "w",  "ɐi",   "ai",  None),
    "jui_回_wui":  ("回", "wui4",  "4", "w",  "u:i",  "ui",  ("u", "i")),
    "jui_拋_paau": ("拋", "paau1", "1", "p",  "a:u",  "aau", ("a", "u")),
    "jui_侶_leoi": ("侶", "leoi5", "5", "l",  "ɵy",   "eoi", None),
    "jui_做_zou":  ("做", "zou6",  "6", "ts", "ou",   "ou",  ("o", "u")),
    "jui_優_jau":  ("優", "jau1",  "1", "j",  "ɐu",   "au",  None),
    "jui_兆_siu":  ("兆", "siu6",  "6", "s",  "i:u",  "iu",  ("i", "u")),
    "jui_再_zoi":  ("再", "zoi3",  "3", "ts", "ɔ:i",  None,  None),
}
UNIT_ORDER = list(UNITS_W2.keys())
ZOI_MEMBER = "ext1r.jui_再_zoi_cand_00"
STATIC_REASON = ("nucleus component not certified (no registered geometry); "
                 "static fallback per FE-W1R-01 s4 / DR s16.1 — synthesizing "
                 "an endpoint would be prohibited re-derivation")

# registered frozen distractor map (DR s16.3) — asserted against derivation
REGISTERED_MAP = {
    "hei1": "paau1", "wai2": "zou6", "wui4": "hei1", "paau1": "zou6",
    "leoi5": "paau1", "zou6": "hei1", "jau1": "hei1", "siu6": "zou6",
    "zoi3": "wui4",
}
REGISTERED_MAP_TOTAL = 8.0345

LEAK_STRIP = SESSION
TONE_NOTE = "flat — tone contour not modeled in current executable units"
N_LEFT_NC = 9   # exact 9/9 counterbalance over the 18 non-catch trials


class NpEncoder(json.JSONEncoder):  # re-exported for clarity
    pass


def derive_distractor_map():
    """Registered derivation (DR s5 rule, s16.3): allowed = different onset
    registry id AND different nucleus; non-mutual; maximize total certified
    vowel distance (F1/F2 oct metric on identity_ref medians); lexicographic
    tie-break in registered unit order."""
    cset = json.load(open(CSART, encoding="utf-8"))
    w1 = {u["target_unit_id"]: u for u in cset["extension_wave_1"]["units"]}
    fm, ons, nuc = {}, {}, {}
    for uid in UNIT_ORDER:
        u = w1[uid]
        fm[uid] = [float(x) for x in
                   u["identity_ref"]["formants_meas_median_hz"]]
        jp = u["jyutping_default"]
        ons[uid] = UNITS_W2[uid][3]
        nuc[uid] = u["nucleus"]
        assert jp == UNITS_W2[uid][1], (uid, jp)
    def dist(a, b):
        return math.sqrt((math.log2(fm[a][0] / fm[b][0])) ** 2
                         + (math.log2(fm[a][1] / fm[b][1])) ** 2)
    N = len(UNIT_ORDER)
    pdm = [[0.0] * N for _ in range(N)]
    for a in range(N):
        for b in range(N):
            if a != b:
                pdm[a][b] = round(dist(UNIT_ORDER[a], UNIT_ORDER[b]), 4)
    allowed = [[j for j in range(N) if j != a and ons[UNIT_ORDER[j]]
                != ons[UNIT_ORDER[a]]] for a in range(N)]
    suffix_best = [0.0] * (N + 1)
    for a in range(N - 1, -1, -1):
        suffix_best[a] = suffix_best[a + 1] + max(pdm[a][j]
                                                  for j in allowed[a])
    best = [-1.0]
    opts, combo = [], [None] * N

    def dfs(i, total):
        if best[0] >= 0 and total + suffix_best[i] < best[0] - 1e-9:
            return
        if i == N:
            t = round(total, 6)
            if t > best[0] + 1e-12:
                best[0] = t
                opts.clear()
                opts.append(tuple(combo))
            elif abs(t - best[0]) < 1e-9:
                opts.append(tuple(combo))
            return
        for j in allowed[i]:
            if j < i and combo[j] == i:
                continue          # non-mutual (no 2-cycles)
            combo[i] = j
            dfs(i + 1, total + pdm[i][j])
        combo[i] = None

    dfs(0, 0.0)
    tied = sorted(opts)
    frozen = {UNIT_ORDER[i]: UNIT_ORDER[dc]
              for i, dc in enumerate(tied[0])}
    return {
        "distance_metric": "sqrt((log2 F1 ratio)^2 + (log2 F2 ratio)^2) on "
                           "the units' certified identity_ref "
                           "formants_meas_median_hz (extension_wave_1; zoi "
                           "merged ext1r section)",
        "certified_formants_f1_f2_hz": {
            uid: fm[uid][:2] for uid in UNIT_ORDER},
        "pair_vowel_distances_oct": {
            f"{UNIT_ORDER[a]}-{UNIT_ORDER[b]}": pdm[a][b]
            for a in range(N) for b in range(a + 1, N)},
        "onset_contrast_rule": "different dA9 registry id (h/w/p/l/ts/j/s; "
                               "wai-wui share w, zou-zoi share ts and are "
                               "mutually forbidden as distractors)",
        "allowed_distractors": {UNIT_ORDER[a]: [UNIT_ORDER[j]
                                                for j in allowed[a]]
                                for a in range(N)},
        "n_constraint_satisfying_maps": "enumerated via branch-and-bound DFS "
                                        "(all assignments, non-mutual)",
        "max_total_distance": best[0],
        "n_tied_max_maps": len(tied),
        "tied_maps": [{UNIT_ORDER[i]: UNIT_ORDER[dc]
                       for i, dc in enumerate(t)} for t in tied],
        "tie_break": "lexicographically smallest distractor-jyutping "
                     "sequence in registered unit order (hei, wai, wui, "
                     "paau, leoi, zou, jau, siu, zoi)",
        "frozen_map": frozen,
        "frozen_map_distances": {UNIT_ORDER[i]:
                                 pdm[i][UNIT_ORDER.index(
                                     frozen[UNIT_ORDER[i]])]
                                 for i in range(N)},
        "frozen_total_distance": best[0],
        "near_pairs_avoided_note": "near-vowel pairs excluded by the "
                                   "maximization (wai-siu 0.067, paau-jau "
                                   "0.075, siu-zoi 0.167 oct) — DR s2 "
                                   "near-vowel prohibition",
    }


def node_check_sheet(html, n_trials, seed, session, answers_file):
    """node-checked JS: syntax check + behavioral harness (hard-block on
    unanswered items and on missing listener id; payload structure incl. the
    package seed).  Wave-2 form: 24 trials, session l6_jui01_wave2."""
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
const N = ''' + str(n_trials) + ''';
const SEED = process.argv[3] ? Number(process.argv[3]) : null;
const SESSION = process.argv[4];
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
    d1.downloads[0] === ''' + json.dumps(answers_file) + ''',
  payload_parses: parsed !== null,
  answers_len_ok: parsed && parsed.answers.length === N,
  answers_all_answered: parsed && parsed.answers.every(
    a => ['p1', 'p2', 'p3'].includes(a.answer)),
  indices_complete: parsed && parsed.answers.every((a, i) => a.trial_index === i),
  semantic: parsed && parsed.semantic === 'L6_JUI01_RUN',
  session: parsed && parsed.session === SESSION,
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
        r2 = subprocess.run(["node", hp, p, str(seed), session],
                            capture_output=True, text=True)
        return {"pass": r2.returncode == 0, "stage": "behavior",
                "stdout": r2.stdout[-1200:], "stderr": r2.stderr[-800:]}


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
<h1>L6-JUI-01 目标字识别听测（第二批）</h1>
<p><b>共 {len(trials)} 题</b> · seed marker {seed} · 单次会话 · 导出文件名 g1c_l6_jui01_wave2_answers.json</p>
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
    semantic: 'L6_JUI01_RUN', session: '{SESSION}', seed: {seed}
  }},null,2)],{{type:'application/json'}});
  var a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_l6_jui01_wave2_answers.json';
  a.click();
}}
</script>
</body></html>"""


def a44_from_a19(a19):
    """Amendment-1 unified-carrier projection (identical to the PCF-1
    component path): clip(GeometryAdapter.B @ a19, 5e-6, 2e-3)."""
    B44 = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    return np.clip(B44 @ np.asarray(a19, dtype=np.float64), 5.0e-6, 2.0e-3)


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    rng = np.random.default_rng(SEED)
    t0 = datetime.now(timezone.utc)

    # ---- provenance --------------------------------------------------------
    pcf1_sha = sha16_bytes(open(PCF1, "rb").read())
    if pcf1_sha != PCF1_SHA16:
        raise SystemExit(f"PCF-1 sha mismatch: {pcf1_sha} != {PCF1_SHA16}")
    reg_sha = sha16_bytes(open(REG_PATH, "rb").read())
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    cset = json.load(open(CSART, encoding="utf-8"))
    cset_sha = sha16_bytes(open(CSART, "rb").read())
    w1 = {u["target_unit_id"]: u for u in cset["extension_wave_1"]["units"]}
    pcf, a44_of = load_carriers()

    def member_a19(uid):
        u = w1[uid]
        sel_id = u["selected_member"]["candidate_id"]
        cand = next(c for c in u["candidates"]
                    if c["candidate_id"] == sel_id)
        return sel_id, np.asarray(cand["a19"], dtype=np.float64)

    # ---- distractor map (derived, asserted against registered) -------------
    dmap = derive_distractor_map()
    fmap = dmap["frozen_map"]
    fmap_jp = {UNITS_W2[k][1]: UNITS_W2[v][1] for k, v in fmap.items()}
    if fmap_jp != REGISTERED_MAP or dmap["frozen_total_distance"] \
            != REGISTERED_MAP_TOTAL:
        raise SystemExit(f"derived map {fmap_jp} / {dmap['frozen_total_distance']}"
                         f" != registered map {REGISTERED_MAP} / "
                         f"{REGISTERED_MAP_TOTAL} (DR s16.3) — aborting")
    unit_by_jp = {UNITS_W2[u][1]: u for u in UNIT_ORDER}

    # ---- DSS renders (9 distinct, byte-identical presentations) ------------
    n_template = int((CLO_MS + REL_MS + VOT_MS + VOW_MS) / 1000 * RT_SR)
    stimuli, gate_blocks = {}, {}
    prov_unit_rows = {}
    for i, uid in enumerate(UNIT_ORDER):
        ch, jp, tone, ons_id, nuc, key, glide = UNITS_W2[uid]
        name = f"w2_dss_{i + 1:02d}.wav"
        # geometry: PCF-1 component (8) or certified-set member (zoi).
        # FE-W1R-01 s4/s5: GLIDE units sweep between the two CERTIFIED
        # COMPONENT-VOWEL geometries (start = glide[0], end = glide[1]);
        # STATIC units render their OWN certified component/member for the
        # whole vowel.
        if key is not None:
            a19_live, a44_own = a44_of(key)
            sel_id, memb_a19 = member_a19(uid)
            prov_unit = {"render_source": f"PCF-1 v2 component '{key}'",
                         "pcf1_a19_match_certified_member":
                             bool(np.array_equal(np.asarray(a19_live),
                                                 memb_a19)),
                         "selected_member": sel_id}
            if glide:
                a44_v1 = a44_of(glide[0])[1]
                a44_v2 = a44_of(glide[1])[1]
            else:
                a44_v1, a44_v2 = a44_own, None
        else:
            sel_id, memb_a19 = member_a19(uid)
            a44_v1 = a44_from_a19(memb_a19)
            a44_v2 = None
            prov_unit = {"render_source":
                         f"certified_realization_set.json selected member "
                         f"{sel_id} -> Amendment-1 carrier projection "
                         f"(static fallback, FE-W1R-01 s4 / DR s16.1)",
                         "certified_set_sha16": cset_sha,
                         "selected_member": sel_id}
        spec = {**reg["onsets"][ons_id], "id": ons_id}
        traj = build_cv_trajectory(spec, a44_v1, f0=F0_TARGET,
                                   clo_ms=CLO_MS, rel_ms=REL_MS,
                                   vot_ms=VOT_MS, vow_ms=VOW_MS,
                                   a44_vowel_end=a44_v2)
        y, buf, _rstate = render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)
        path = os.path.join(OUT_ROOT, name)
        peak = write_wav_rms(path, y, RT_SR)
        raw = open(path, "rb").read()
        y_rb, sr_rb = read_wav(path)
        f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
        envp = envelope_profile(y_rb, sr_rb)
        rms = float(np.sqrt(np.mean(y_rb ** 2)))
        rms_db = 20 * math.log10(rms / TARGET_RMS)
        mode = ("glide_" + glide[0] + "->" + glide[1]) if glide \
            else "static_fallback"

        # G2 F0 (385 register, DR s16.2)
        g2 = {"f0_pyin_hz": round(f0p, 2) if f0p else None,
              "target_hz": F0_TARGET,
              "target_source": "fixed registration register 385 Hz (DR s16.2; "
                               "no paired natural cuts — natF0 matching "
                               "deferred per FE-W1R-01 s3)",
              "rel_dev": round(abs(f0p / F0_TARGET - 1.0), 4) if f0p else None,
              "tol": F0_TOL_REL,
              "pass": bool(f0p and abs(f0p / F0_TARGET - 1.0) <= F0_TOL_REL)}
        # G3 duration
        g3 = {"n_samples": int(y_rb.size), "n_template": n_template,
              "tol_samples": DUR_TOL_SAMPLES,
              "pass": bool(abs(y_rb.size - n_template) <= DUR_TOL_SAMPLES)}
        # G4 envelope (FE-W1R-01 A1-A4 applicability forms, DR s16.8)
        onset_class = spec.get("class", "stop")
        ratio_ok = (envp["t_eff_ratio"] >= ENV_RATIO_FLOOR
                    or envp["t_eff_s"] >= envp["t_nominal_s"]
                    - ENV_TEFF_FIXED_MARGIN_S)
        if onset_class == "stop":
            rb_ok = envp["closure_minus_body_db"] <= CLOSURE_TOL_DB
            dom_ok = envp["global_max_t_ms"] >= BODY_REGION_MS
        elif onset_class == "glide":
            rb_ok = envp["closure_minus_body_db"] <= ONSET_BODY_DOMINANCE_DB
            dom_ok = (envp["global_max_db"] - envp["body_peak_db"]) \
                <= ONSET_BODY_DOMINANCE_DB
        else:   # aspirate (h) / fricative (s): R-B/RD record-only (A3)
            rb_ok, dom_ok = True, True
        g4 = {**envp, "onset_class": onset_class,
              "ratio_floor_385": ENV_RATIO_FLOOR,
              "fixed_time_margin_s": ENV_TEFF_FIXED_MARGIN_S,
              "ratio_or_fixed_ok": bool(ratio_ok),
              "closure_body_check_pass": bool(rb_ok),
              "body_dominance_check_pass": bool(dom_ok),
              "applicability": ("stop: R-B 3 dB + strict RD; glide: A4 8.0 dB "
                                "bound; aspirate/fricative: record-only "
                                "(FE-W1R-01 A3/A4, DR s16.8)"),
              "pass": bool(ratio_ok and rb_ok and dom_ok)}
        # G5 level
        g5 = {"rms": round(rms, 5), "target_rms": TARGET_RMS,
              "rms_dev_db": round(rms_db, 3), "tol_db": RMS_TOL_DB,
              "peak": round(peak, 4), "peak_lt_0_999": bool(peak < 0.999),
              "pass": bool(abs(rms_db) <= RMS_TOL_DB and peak < 0.999)}
        # G-GLIDE / G-ID (certified _WaveguideFormantSolver, FE-W1R-01 A1/A2)
        auth = {v: [float(x) for x in
                    cset["vowels"][v]["identity_ref"]["formants_meas_hz"]]
                for v in ("a", "i", "u", "e", "o")}
        unit_auth = [float(x) for x in
                     w1[uid]["identity_ref"]["formants_meas_median_hz"]]
        lpc_info = {
            "first_third": lpc_pick(y_rb, sr_rb, VOWEL_SPAN_START_MS,
                                    VOWEL_SPAN_START_MS + THIRD_MS),
            "last_third": lpc_pick(y_rb, sr_rb,
                                   VOWEL_SPAN_END_MS - THIRD_MS,
                                   VOWEL_SPAN_END_MS)}
        if glide:
            v1, v2 = glide
            t1s = VOWEL_SPAN_START_MS
            t1e = VOWEL_SPAN_START_MS + THIRD_MS
            t2s = VOWEL_SPAN_END_MS - THIRD_MS
            t2e = VOWEL_SPAN_END_MS
            q1s = VOWEL_SPAN_START_MS
            q1e = VOWEL_SPAN_START_MS + QUARTER_MS
            q2s = VOWEL_SPAN_END_MS - QUARTER_MS
            q2e = VOWEL_SPAN_END_MS
            p1, _ = solver_picks_span(traj, t1s, t1e)
            p2, _ = solver_picks_span(traj, t2s, t2e)
            pq1, _ = solver_picks_span(traj, q1s, q1e)
            pq2, _ = solver_picks_span(traj, q2s, q2e)
            _, sweep = solver_picks_span(traj, VOWEL_SPAN_START_MS,
                                         VOWEL_SPAN_END_MS)
            if None in (p1, p2, pq1, pq2):
                gl_ok = False
                gglide = {"error": "solver picks unavailable"}
                gid = {"ok": False, "error": "solver picks unavailable"}
            else:
                d1_v1, d2_v1 = dd(p1, auth[v1]), dd(p2, auth[v1])
                d1_v2, d2_v2 = dd(p1, auth[v2]), dd(p2, auth[v2])
                away_ok = (d2_v1 > d1_v1) and (d2_v2 < d1_v2)
                f2_dir_auth = float(np.sign(auth[v2][1] - auth[v1][1]))
                f2_dir_pick = float(np.sign(p2[1] - p1[1]))
                dir_ok = f2_dir_pick == f2_dir_auth
                id1_ok = dd(pq1, auth[v1]) <= D_ID_MAX
                id2_ok = dd(pq2, auth[v2]) <= D_ID_MAX
                gl_ok = away_ok and dir_ok and id1_ok and id2_ok
                gglide = {
                    "instrument": "_WaveguideFormantSolver on rendered frame "
                                  "geometries (FE-W1R-01 amendments A1+A2)",
                    "endpoints": [v1, v2],
                    "glide_thirds_ms": [[round(t1s, 1), round(t1e, 1)],
                                        [round(t2s, 1), round(t2e, 1)]],
                    "third1_pick_f1f2f3": [round(x, 1) for x in p1],
                    "third3_pick_f1f2f3": [round(x, 1) for x in p2],
                    "d_id_third1_vs_V1": round(d1_v1, 4),
                    "d_id_third3_vs_V1": round(d2_v1, 4),
                    "d_id_third1_vs_V2": round(d1_v2, 4),
                    "d_id_third3_vs_V2": round(d2_v2, 4),
                    "moves_away_from_V1_toward_V2": bool(away_ok),
                    "f2_sweep_direction_auth": f2_dir_auth,
                    "f2_sweep_direction_pick": f2_dir_pick,
                    "f2_direction_ok": bool(dir_ok),
                    "gate_type": "directional (the glide evidence is the "
                                 "sweep itself)",
                    "sweep": sweep,
                    "audio_lpc_informational": lpc_info,
                    "ok": bool(gl_ok)}
                gid = {"instrument": "waveguide solver (endpoint quarters, "
                                     "A2)",
                       "d_id_quarter1_vs_V1": round(dd(pq1, auth[v1]), 4),
                       "d_id_quarter4_vs_V2": round(dd(pq2, auth[v2]), 4),
                       "bar": D_ID_MAX, "ok": bool(id1_ok and id2_ok)}
        else:
            p_body, sweep = solver_picks_span(traj, *STATIC_ID_WINDOW_MS)
            if p_body is None:
                did, id_ok = None, False
            else:
                did = dd(p_body, unit_auth)
                id_ok = did <= D_ID_MAX
            gglide = {"mode": "N/A (static_fallback)", "reason": STATIC_REASON,
                      "per_frame_sweep_recorded": sweep, "ok": True}
            gid = {"instrument": "waveguide solver (static body window)",
                   "static_window_ms": list(STATIC_ID_WINDOW_MS),
                   "pick_f1f2f3": ([round(x, 1) for x in p_body]
                                   if p_body else None),
                   "authority_f1f2f3": unit_auth,
                   "d_id": round(did, 4) if did is not None else None,
                   "bar": D_ID_MAX, "ok": bool(id_ok),
                   "audio_lpc_informational": lpc_info}
        g1 = {"unit_id": uid, "character": ch, "jyutping": jp, "tone": tone,
              "nucleus": nuc, "onset_registry_id": ons_id,
              "onset_class": onset_class,
              "render_f0_hz": F0_TARGET, **prov_unit,
              "carrier_pcf1_sha16": pcf1_sha,
              "onset_registry_sha16": reg_sha,
              "render_path": "render_audition_runtime.build_cv_trajectory + "
                             "render_traj (FE-W1R-01 glide template + onset "
                             "inventory consumed as adopted; renderer FROZEN)",
              "render_params": {"f0_hz": F0_TARGET, "clo_ms": CLO_MS,
                                "rel_ms": REL_MS, "vot_ms": VOT_MS,
                                "vow_ms": VOW_MS,
                                "glide_endpoints": list(glide) if glide
                                else None},
              "pass": True}
        g6 = {"sha16": sha16_bytes(raw), "render_f0_hz": F0_TARGET,
              "note": "sha16 recorded POST-WRITE with the render F0 "
                      "(G6-augmented form)", "pass": True}
        g = {"G1_provenance": g1, "G2_f0": g2, "G3_duration": g3,
             "G4_structure_envelope": g4, "G5_level": g5,
             "G6_sha16_postwrite": g6, "G_GLIDE": gglide, "G_ID": gid}
        g["pass_all"] = all(
            v["pass"] for v in g.values()
            if isinstance(v, dict) and "pass" in v) \
            and gglide.get("ok", False) and gid.get("ok", False)
        gate_blocks[name] = g
        stimuli[name] = {
            "kind": "dss", "unit_id": uid, "jyutping": jp, "character": ch,
            "mode": mode, "sha16": g6["sha16"], "render_f0_hz": F0_TARGET,
            "n_samples": int(y_rb.size), "sr": sr_rb,
            "f0_pyin_hz": g2["f0_pyin_hz"], "rms": g5["rms"],
            "envelope": envp, "gate_pass": g["pass_all"]}
        prov_unit_rows[uid] = prov_unit

    # ---- catches: base session catch cuts + option pairs REUSED (s16.6) ----
    manifest = json.load(open(MANIFEST_V2, encoding="utf-8"))
    cuts_by_id = {c["cut_id"]: c for c in manifest["cuts"]}
    base_keys = json.load(open(BASE_KEYS, encoding="utf-8"))
    base_catch_trials = [t for t in base_keys["trials"]
                         if t["kind"] == "catch"]
    base_catch_trials.sort(key=lambda t: t["wav"])   # catch_01..06 order
    if len(base_catch_trials) != N_CATCH:
        raise SystemExit("base keys do not carry 6 catch trials")
    CATCH_TARGET_POS = [t["target_pos"] for t in base_catch_trials]
    if CATCH_TARGET_POS != ["p1", "p2", "p1", "p2", "p1", "p2"]:
        raise SystemExit(f"unexpected base catch position pattern "
                         f"{CATCH_TARGET_POS}")
    catch_defs = []
    for j, bt in enumerate(base_catch_trials):
        src_stim = base_keys["stimuli"][bt["wav"]]
        catch_defs.append({
            "name": f"w2_catch_{j + 1:02d}.wav",
            "base_wav": bt["wav"],
            "source_cut_id": src_stim.get("source_cut_id"),
            "manifest_rank": src_stim.get("manifest_rank"),
            "unit_id": bt["unit_id"], "pinyin": bt["pinyin"],
            "target_char": bt["target_char"],
            "distractor_char": bt["distractor_char"],
            "target_pos": bt["target_pos"]})
    for cd in catch_defs:
        # Catch-Design Ruling (a) 2026-10-24: the rebuilt base catches are DSS
        # renders @385 Hz (catch_source=dss_render_385). Copy the base catch
        # WAV bytes directly (byte-identical) instead of re-reading the old
        # natural-cut manifest path.
        base_stim = base_keys["stimuli"][cd["base_wav"]]
        if base_stim.get("catch_source") == "dss_render_385":
            src_path = os.path.join(GT, "l6_jui01", cd["base_wav"])
            y, sr = read_wav(src_path)
            out_path = os.path.join(OUT_ROOT, cd["name"])
            write_wav_rms(out_path, y, sr)
            y_rb, sr_rb = read_wav(out_path)
            raw = open(out_path, "rb").read()
            sha16 = sha16_bytes(raw)
            f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
            rms = float(np.sqrt(np.mean(y_rb ** 2)))
            envp = envelope_profile(y_rb, sr_rb)
            g = {
                "G1_provenance": {
                    "kind": "catch_dss_reuse",
                    "source": "byte-identical copy of the rebuilt base catch "
                              "(DSS render @385 Hz; Catch-Design Ruling (a) "
                              "2026-10-24)",
                    "base_wav": cd["base_wav"],
                    "base_sha16": base_stim.get("sha16"),
                    "pass": True},
                "G5_level": {"rms": rms, "pass": abs(20 * math.log10(
                    rms / TARGET_RMS)) <= RMS_TOL_DB},
                "G6_sha16_postwrite": {"sha16": sha16, "pass": True}}
            g["pass_all"] = (g["G5_level"]["pass"]
                             and g["G6_sha16_postwrite"]["pass"]
                             and g["G1_provenance"]["pass"])
            gate_blocks[cd["name"]] = g
            stimuli[cd["name"]] = {
                "kind": "catch", "catch_source": "dss_render_385",
                "unit_id": cd["unit_id"], "jyutping": cd["pinyin"],
                "character": cd["target_char"],
                "sha16": sha16, "n_samples": int(y_rb.size), "sr": sr_rb,
                "f0_pyin_hz": round(f0p, 2) if f0p else None,
                "rms": rms, "envelope": envp,
                "gate_pass": g["pass_all"]}
            continue
        cut = cuts_by_id[cd["source_cut_id"]]
        src = os.path.join(BASE, cut["wav"])
        if not os.path.isabs(cut["wav"]) and not os.path.exists(src):
            src = os.path.join(BASE, GT, "real_syl",
                               os.path.basename(cut["wav"]))
        y, sr = read_wav(src)
        src_sha = sha16_bytes(open(src, "rb").read())
        if src_sha != cut["wav_sha16"]:
            raise SystemExit(f"manifest sha mismatch for "
                             f"{cd['source_cut_id']}: {src_sha} != "
                             f"{cut['wav_sha16']}")
        path = os.path.join(OUT_ROOT, cd["name"])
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
                "unit_id": cd["unit_id"], "jyutping": cd["pinyin"],
                "character": cd["target_char"],
                "source_cut_id": cd["source_cut_id"],
                "manifest": "real_syl_manifest_v2",
                "manifest_rank": cd["manifest_rank"],
                "source_wav": cut["wav"], "source_sha16": src_sha,
                "manifest_sha_match": True,
                "reuse": "BASE session catch cut + option pair REUSED "
                         "(DR s16.6 — no wave-2-unit natural cuts exist)",
                "base_wav": cd["base_wav"],
                "base_keys": BASE_KEYS,
                "modification": "scale-only RMS normalization to 0.10; no "
                                "resampling, no trimming",
                "pass": True},
            "G2_f0": {"f0_pyin_hz": round(f0p, 2) if f0p else None,
                      "manifest_f0_hz": cut["f0_hz"], "gated": False,
                      "note": "natural cut carries its own register "
                              "(recorded, not gated)"},
            "G3_duration": {"n_samples": int(y_rb.size),
                            "dur_s": round(y_rb.size / sr_rb, 4),
                            "manifest_cut_dur_s": cut["cut_dur_s"],
                            "gated": False,
                            "note": "natural cut duration recorded, not "
                                    "gated"},
            "G4_structure_envelope": {**envp, "gated": False,
                                      "note": "envelope profile recorded for "
                                              "the natural cut (no render "
                                              "template applies)"},
            "G5_level": {"rms": round(rms, 5), "target_rms": TARGET_RMS,
                         "rms_dev_db": round(rms_db, 3), "tol_db": RMS_TOL_DB,
                         "peak": round(peak, 4),
                         "pass": bool(abs(rms_db) <= RMS_TOL_DB
                                      and peak < 0.999)},
            "G6_sha16_postwrite": {"sha16": sha16_bytes(raw), "pass": True},
        }
        g["pass_all"] = (g["G5_level"]["pass"]
                         and g["G6_sha16_postwrite"]["pass"]
                         and g["G1_provenance"]["pass"])
        gate_blocks[cd["name"]] = g
        stimuli[cd["name"]] = {
            "kind": "catch", "unit_id": cd["unit_id"],
            "jyutping": cd["pinyin"], "character": cd["target_char"],
            "source_cut_id": cd["source_cut_id"],
            "manifest_rank": cd["manifest_rank"],
            "source_sha16": src_sha, "sha16": g["G6_sha16_postwrite"]["sha16"],
            "n_samples": int(y_rb.size), "sr": sr_rb,
            "f0_pyin_hz": g["G2_f0"]["f0_pyin_hz"], "rms": g["G5_level"]["rms"],
            "envelope": envp, "gate_pass": g["pass_all"]}

    # ---- level matched across ALL stimuli ----------------------------------
    rms_devs = [20 * math.log10(v["rms"] / TARGET_RMS)
                for v in stimuli.values()]
    level_matched = all(abs(d) <= RMS_TOL_DB for d in rms_devs)

    # ---- session assembly (24 trials) --------------------------------------
    dss_names = [f"w2_dss_{i + 1:02d}.wav" for i in range(N_UNITS)] * 2
    catch_names = [cd["name"] for cd in catch_defs]
    noncatch_pool = dss_names
    for _attempt in range(1000):
        perm = rng.permutation(24)
        cand = noncatch_pool + catch_names
        rows = []
        for k in perm:
            w = cand[k]
            st = stimuli[w]
            if st["kind"] == "dss":
                d_target = fmap[st["unit_id"]]
                dchar = UNITS_W2[d_target][0]
                rows.append({
                    "kind": "dss", "unit_id": st["unit_id"],
                    "jyutping": st["jyutping"],
                    "target_char": st["character"],
                    "distractor_char": dchar, "wav": w,
                    "target_pos": None, "option_p1_char": None,
                    "option_p2_char": None})
            else:
                cd = next(c for c in catch_defs if c["name"] == w)
                rows.append({
                    "kind": "catch", "unit_id": cd["unit_id"],
                    "jyutping": cd["pinyin"],
                    "target_char": cd["target_char"],
                    "distractor_char": cd["distractor_char"], "wav": w,
                    "target_pos": None, "option_p1_char": None,
                    "option_p2_char": None})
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

    pos_seq = ["p1"] * N_LEFT_NC + ["p2"] * (18 - N_LEFT_NC)
    rng.shuffle(pos_seq)
    k_nc = 0
    for r in rows:
        if r["kind"] == "catch":
            cd = next(c for c in catch_defs if c["name"] == r["wav"])
            r["target_pos"] = cd["target_pos"]
        else:
            r["target_pos"] = pos_seq[k_nc]
            k_nc += 1
        r["option_p1_char"] = r["target_char"] if r["target_pos"] == "p1" \
            else r["distractor_char"]
        r["option_p2_char"] = r["distractor_char"] if r["target_pos"] == "p1" \
            else r["target_char"]

    pres_seen = {}
    for r in rows:
        if r["kind"] == "dss":
            pres_seen[r["wav"]] = pres_seen.get(r["wav"], 0) + 1
            r["presentation_index"] = pres_seen[r["wav"]]
            r["byte_identical_presentation"] = True
        else:
            r["presentation_index"] = 1
    for i, r in enumerate(rows):
        r["trial_id"] = f"l6_jui01_w2_t{i + 1:02d}"
        r["trial_index"] = i
        r["option_chars"] = {"p1": r["option_p1_char"],
                             "p2": r["option_p2_char"], "p3": "都不是"}
        r["answer_key_char"] = r["target_char"]
        r["provenance"] = {k: stimuli[r["wav"]][k] for k in
                           ("sha16", "render_f0_hz", "f0_pyin_hz", "rms",
                            "kind", "source_cut_id", "manifest_rank", "mode")
                           if k in stimuli[r["wav"]]}
        if r["kind"] == "dss":
            r["provenance"]["envelope_t_eff_ratio"] = \
                stimuli[r["wav"]]["envelope"]["t_eff_ratio"]

    n_tl = sum(1 for r in rows if r["target_pos"] == "p1")
    n_tl_catch = sum(1 for r in rows
                     if r["kind"] == "catch" and r["target_pos"] == "p1")

    # ---- sheet + leak check + node check -----------------------------------
    html = sheet_html(rows, SEED)
    with open(os.path.join(OUT_ROOT, "g1c_l6_jui01_wave2.html"), "w",
              encoding="utf-8") as f:
        f.write(html)
    low = html.lower().replace("l6_jui01", "").replace("w2", "")
    leaks = sorted({tok for tok in LEAK_TOKENS if tok in low})
    nodecheck = node_check_sheet(html, len(rows), SEED, SESSION,
                                 "g1c_l6_jui01_wave2_answers.json")
    selftest_res = selftest(rows)

    # ---- keys (SEPARATED directory) ----------------------------------------
    krec = {
        "session": SESSION, "kind": "wave2_single_session",
        "governing_dr": DR, "governing_amendment": "DR s16 (wave 2, "
        "2026-10-24) — registered BEFORE this builder ran",
        "registered_at_head": "3616f32",
        "seed": SEED,
        "wave2_unit_set": {
            "n_units": N_UNITS,
            "characters_source": "jui_testset_frozen_v1.json (v1.2) — "
                                 "verified present for all 9; no ambiguity",
            "certification": "PCF-1 v2 sha16 61a2cc3b5a2fbb58 (FE-W1R-01 "
                             "append, 8 components) + 再 zoi certified by "
                             "targeted re-derivation at 3616f32 (ext1r "
                             "merged section); 太 taai CERTIFICATION_FAILED "
                             "— excluded",
            "units": [
                {"target_unit_id": uid, "language": "yue-Hant-HK",
                 "character": UNITS_W2[uid][0],
                 "phonological_form": UNITS_W2[uid][1],
                 "tone": UNITS_W2[uid][2], "tone_note": TONE_NOTE,
                 "nucleus": UNITS_W2[uid][4],
                 "render_source": ("PCF-1 v2 component '"
                                   + UNITS_W2[uid][5] + "'"
                                   if UNITS_W2[uid][5] else
                                   "certified member " + ZOI_MEMBER
                                   + " (static fallback)"),
                 "mode": ("glide_" + UNITS_W2[uid][6][0] + "->"
                          + UNITS_W2[uid][6][1]) if UNITS_W2[uid][6]
                 else "static_fallback",
                 "render_f0_hz": F0_TARGET,
                 "f0_registered_choice": "385.0 Hz — DR s16.2: the "
                                         "'median sung-token F0' intent is "
                                         "not executable (measurements "
                                         "carry F1/F2/F3 only; sung_freq "
                                         "is a corpus count) and no paired "
                                         "natural cuts exist; the FE-W1R-01 "
                                         "s3 registered 385 register applies",
                 }
                for uid in UNIT_ORDER],
        },
        "presentations": {
            "per_unit": 2, "byte_identical": True,
            "strict_rule": "a unit is recognized iff BOTH presentations "
                           "were answered with the target character",
            "effective_n": N_UNITS, "no_pseudoreplication": True},
        "natural_reference_line": {
            "present": False,
            "registered_limitation": "no paired natural cuts for wave-2 "
                                     "units (DR s16.5); session validity = "
                                     "catches >= 5/6 only; the base 5-unit "
                                     "natural line remains the registered "
                                     "natural ceiling reference for the "
                                     "BASE units, not re-run"},
        "catches": {
            "n": N_CATCH, "registered_choice": "BASE session catch cuts + "
            "option pairs REUSED (DR s16.6 — no wave-2-unit natural cuts)",
            "defs": catch_defs},
        "distractor_map": dmap,
        "listener_exclusion_rules": [
            "missing listener id -> UNATTESTED (must not be cited)",
            "incomplete answer set -> invalid (sheet hard-blocks export)",
            f"catches < {N_CATCH_PASS}/{N_CATCH} -> "
            "NO_VERDICT_SESSIONS_INVALID",
            "natural-reference guard NOT EVALUABLE in this session (no "
            "wave-2 natural line — DR s16.5)"],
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
            "catch_target_right": N_CATCH - n_tl_catch,
            "both_option_orders_exercised": n_tl_catch == 3},
        "selftest": selftest_res,
        "sheet_leaks": leaks,
        "node_check": nodecheck,
        "export_contract": {
            "semantic": "L6_JUI01_RUN", "session": SESSION,
            "answers_file": "g1c_l6_jui01_wave2_answers.json",
            "answer_values": ["p1", "p2", "p3"],
            "p3_meaning": "都不是 (Other)", "seed_field": SEED,
            "seed_field_note": "export payload carries the package seed — "
                               "scorer seed guard functional (DR s15.3 "
                               "form, wave-2 keys)"},
    }
    with open(os.path.join(KEYS_DIR, "l6_jui01_wave2_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump(krec, f, ensure_ascii=False, indent=1, cls=NpEncoder)

    # ---- evidence ----------------------------------------------------------
    gate_pass = (all(v["gate_pass"] for v in stimuli.values())
                 and level_matched and not leaks
                 and nodecheck["pass"] and selftest_res["pass"]
                 and krec["counterbalance"]["both_option_orders_exercised"])
    out = {
        "gate": "L6-JUI-01 WAVE 2 — stimulus construction + machine gate + "
                "sheet package (DR s16 amendment, registered before build; "
                "base package byte-untouched)",
        "date": t0.isoformat(),
        "governing_dr": DR,
        "governing_amendment": "s16 (JUI unit-set wave 2, 2026-10-24)",
        "repo_head_at_registration": "3616f32",
        "renderer": "FROZEN PATH REUSED — build_cv_trajectory + render_traj, "
                    "PCF-1 v2 carrier 61a2cc3b5a2fbb58 (FE-W1R-01 glide "
                    "template + onset inventory as adopted); 再 zoi renders "
                    "its certified static target via the Amendment-1 carrier "
                    "projection (DR s16.1); no renderer code touched",
        "render_f0_register_hz": F0_TARGET,
        "render_f0_note": "DR s16.2 — median sung-token F0 not executable "
                          "(measurements are F1/F2/F3 only); natF0 matching "
                          "deferred (FE-W1R-01 s3)",
        "n_units": N_UNITS, "n_dss_trials": 2 * N_UNITS,
        "n_catch_trials": N_CATCH, "n_trials": len(rows),
        "distractor_map_frozen_jyutping": fmap_jp,
        "distractor_map_distances": dmap["frozen_map_distances"],
        "distractor_map_total_distance": dmap["frozen_total_distance"],
        "catches_registered_choice": "base session catches REUSED (DR s16.6)",
        "provenance_units": prov_unit_rows,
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
