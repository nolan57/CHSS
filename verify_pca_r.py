# -*- coding: utf-8 -*-
"""verify_pca_r: PCA-R gates — Runtime contract + Python reference skeleton.

Implements checklist RUNTIME-00..06 (first batch) + CONT continuity sample
+ schema matrix. C++ not started.

Run:  python -X utf8 verify_pca_r.py
Writes pca_r_out.json
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import (
    SCHEMA_MATRIX,
    AudioBuffer,
    DSSRuntime,
    NullRenderer,
    PhonemeInstance,
    RuntimeContext,
    Timeline,
    continuity_gates,
)
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "pca_r_out.json")
PILOT = ["a", "i", "u"]


def main() -> int:
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    pkg = json.load(open(PCF1, encoding="utf-8"))
    comps = {v: component_from_pcf1(pkg["components"][v],
                                    identity_contract=P13IdentityContract())
             for v in PILOT}
    exe = {v: ExecutablePhoneme(comps[v]) for v in PILOT}

    # RUNTIME-00 object creation
    try:
        rt = DSSRuntime()
        ctx = RuntimeContext(sample_rate=44100, target_language="zh",
                             speaker_id="s11", renderer_id="kl44", random_seed=7)
        rt.initialize(ctx)
        check("RUNTIME-00_object_creation", True,
              f"schema={SCHEMA_MATRIX}")
    except Exception as e:
        check("RUNTIME-00_object_creation", False, repr(e))
        _write(checks, False)
        return 1

    # RUNTIME-01 Component → Instance
    try:
        plan = []
        t = 0.0
        for v in PILOT:
            plan.append({
                "kind": "phoneme",
                "instance_id": f"inst_{v}",
                "component_id": comps[v].component_id,
                "phoneme": v,
                "start_ms": t,
                "duration_ms": 150.0,
                "execution": {"f0": 385.0},
            })
            t += 150.0
        rt.load_plan(plan)
        rt.prepare()
        check("RUNTIME-01_component_to_instance",
              len(rt.instances) == 3 and all(
                  isinstance(rt.instances[k], PhonemeInstance) for k in rt.instances),
              f"n={len(rt.instances)}")
    except Exception as e:
        check("RUNTIME-01_component_to_instance", False, repr(e))
        _write(checks, False)
        return 1

    # RUNTIME-02 Instance → State (via executable initialize)
    try:
        ctx385 = ExecutionContext(f0=385.0, duration_ms=150.0)
        st = exe["a"].initialize(ctx385)
        check("RUNTIME-02_instance_to_state",
              st.component_id == comps["a"].component_id and abs(st.f0 - 385.0) < 1e-6,
              st.component_id)
    except Exception as e:
        check("RUNTIME-02_instance_to_state", False, repr(e))

    # RUNTIME-03 State → Trajectory
    try:
        traj = exe["a"].plan(150.0, ctx385)
        check("RUNTIME-03_state_to_trajectory",
              len(traj.frames) >= 3 and traj.kind == "steady",
              f"n_frames={len(traj.frames)}")
    except Exception as e:
        check("RUNTIME-03_state_to_trajectory", False, repr(e))

    # RUNTIME-04 Trajectory → Renderer (null renderer first)
    try:
        rt.set_renderer(NullRenderer())
        buf = rt.render(150.0, trajectory=traj)
        check("RUNTIME-04_trajectory_to_renderer",
              buf.data.size > 0 and buf.sample_rate == 44100,
              f"n={buf.data.size}")
    except Exception as e:
        check("RUNTIME-04_trajectory_to_renderer", False, repr(e))

    # RUNTIME-05 Renderer → continuous AudioBuffer
    try:
        traj2 = exe["i"].plan(150.0, ctx385)
        rt.render(150.0, trajectory=traj2)
        dur = rt.buffer.duration_s()
        check("RUNTIME-05_continuous_audiobuffer",
              dur > 0.2 and rt.buffer.data.dtype == np.float32,
              f"dur={dur:.3f}s sha={rt.buffer.sha16()}")
    except Exception as e:
        check("RUNTIME-05_continuous_audiobuffer", False, repr(e))

    # RUNTIME-06 /a/ → /i/ transition
    try:
        t_ab = exe["a"].transition(exe["i"], st, ExecutionContext(
            f0=385.0, duration_ms=120.0), duration_ms=120.0)
        cg = continuity_gates(t_ab)
        check("RUNTIME-06_a_to_i_transition",
              t_ab.kind == "transition" and cg.get("CONT-06_articulation_continuity"),
              json.dumps(cg))
    except Exception as e:
        check("RUNTIME-06_a_to_i_transition", False, repr(e))

    # CONT sample on steady traj
    try:
        cg2 = continuity_gates(traj)
        check("CONT_sample_steady",
              all(cg2.values()), json.dumps(cg2))
    except Exception as e:
        check("CONT_sample_steady", False, repr(e))

    # forbidden patterns
    check("FORBID_phoneme_to_wav",
          not hasattr(exe["a"], "to_wav") and not hasattr(exe["a"], "render"),
          "ExecutablePhoneme has no render/to_wav")

    # snapshot / restore
    try:
        snap = rt.snapshot()
        rt.step(25.0)
        t1 = rt.state.current_time_ms
        rt.restore(snap)
        check("RUNTIME_snapshot_restore",
              abs(rt.state.current_time_ms - snap["state"]["current_time_ms"]) < 1e-6
              and t1 > snap["state"]["current_time_ms"],
              f"t1={t1}")
    except Exception as e:
        check("RUNTIME_snapshot_restore", False, repr(e))

    # linguistic skeleton objects exist
    check("OBJ_syllable_word_sentence_note",
          all(hasattr(sys.modules["dss_runtime"], n)
              for n in ("Syllable", "Word", "Sentence", "SingingNote", "Timeline",
                        "SpeakerProfile", "AudioBuffer", "Certification")))

    # schema matrix committed
    check("SCHEMA_compatibility_matrix",
          SCHEMA_MATRIX.get("runtime_schema") == 1
          and SCHEMA_MATRIX.get("component_schema") == 1,
          json.dumps(SCHEMA_MATRIX))

    passed = all(c["ok"] for c in checks)
    _write(checks, passed, extra={"schema_matrix": SCHEMA_MATRIX})
    print(f"pca_r {'PASS' if passed else 'FAIL'} "
          f"{sum(c['ok'] for c in checks)}/{len(checks)}")
    return 0 if passed else 1


def _write(checks, passed, extra=None):
    payload = {
        "gate": "PCA-R Runtime Object Model + Python Reference",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "track": "PCA-R",
        "principle": "Runtime Model First → Python Reference → C++ later",
        "status": {
            "R0_contract": "FROZEN (this gate)",
            "R1_python_objects": "IMPLEMENTED_SKELETON",
            "R2_executable_phoneme": "ALIGNED_PCA3",
            "R3_continuous_transition": "SAMPLE_PASS",
            "R4_linguistic": "SKELETON",
            "R5_singing": "SKELETON",
            "C++": "NOT_STARTED",
        },
        "checks": checks,
        "PASS": bool(passed),
        "n_pass": sum(1 for c in checks if c["ok"]),
        "n_total": len(checks),
    }
    if extra:
        payload.update(extra)
    json.dump(payload, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    raise SystemExit(main())
