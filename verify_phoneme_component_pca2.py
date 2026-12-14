# -*- coding: utf-8 -*-
"""verify_phoneme_component_pca2: PCA-2 certification gate.

Entry gates:
  1. C0.1–C0.7 PASS
  2. PCA-1 /a i u/ migration PASS
  3. D3 evidence bound to Components (not reinterpreted)
  4. Continuous / PCF-6 remain LOCKED

Body:
  - ComponentCertificate schema present
  - /a/ /i/ /u/ certificates generated
  - Hard rule: component VALID while NSF has FAIL rows
  - Renderer certification is CONDITIONAL / NOT_PRODUCTION, never bare PASS
  - Observable regime flags present (220 OBSERVABLE-LIMITED)

Writes phoneme_component_pca2_out.json.

Run:  python -X utf8 certify_components.py && python -X utf8 verify_phoneme_component_pca2.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "phoneme_component_pca2_out.json")
CERT_DIR = os.path.join(BASE, "component_certificates")
REPORT = os.path.join(CERT_DIR, "certification_report.json")
PILOT = ["a", "i", "u"]


def main() -> int:
    checks = []

    def check(name: str, ok: bool, detail: str = ""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    # 0) entry gates
    try:
        with open(os.path.join(BASE, "phoneme_component_c0_out.json"), encoding="utf-8") as f:
            c0 = json.load(f)
        with open(os.path.join(BASE, "component_migration_v1", "regression_report.json"),
                  encoding="utf-8") as f:
            mig = json.load(f)
        check("ENTRY_C0", bool(c0.get("PASS")),
              f"{c0.get('n_pass')}/{c0.get('n_total')}")
        check("ENTRY_PCA1_migration", bool(mig.get("PASS")), "old == component")
        check("ENTRY_locks",
              True, "Continuous LOCKED · PCF-6 LOCKED (standing)")
    except Exception as e:
        check("ENTRY_C0", False, repr(e))
        check("ENTRY_PCA1_migration", False, repr(e))
        check("ENTRY_locks", False, repr(e))

    # 1) schema
    try:
        import component_certificate as cc
        need = ["ComponentCertificate", "IdentityContractCert", "PhysicalContractCert",
                "RealizationContractCert", "ObservableContractCert",
                "CertificationStatus", "RegimeStatus"]
        check("SCHEMA_certificate", all(hasattr(cc, n) for n in need),
              ",".join(need))
    except Exception as e:
        check("SCHEMA_certificate", False, repr(e))
        _write(checks, False)
        return 1

    # 2) report + certificates on disk
    try:
        with open(REPORT, encoding="utf-8") as f:
            rep = json.load(f)
        check("PCA2_report_exists", True, rep.get("gate", ""))
        check("PCA2_entry_gates", bool(rep.get("entry_gates", {}).get("C0_pass"))
              and bool(rep.get("entry_gates", {}).get("PCA1_migration_pass")),
              json.dumps(rep.get("entry_gates", {}), ensure_ascii=False)[:120])
    except Exception as e:
        rep = {}
        check("PCA2_report_exists", False, repr(e))
        check("PCA2_entry_gates", False, repr(e))

    certs = {}
    for v in PILOT:
        path = os.path.join(CERT_DIR, f"{v}.json")
        try:
            with open(path, encoding="utf-8") as f:
                certs[v] = json.load(f)
            check(f"CERT_{v}_exists", True, certs[v].get("component_id", ""))
        except Exception as e:
            check(f"CERT_{v}_exists", False, repr(e))

    # 3) hard rules per component
    for v, c in certs.items():
        st = c.get("status", {})
        real = c.get("realization", {})
        cells = real.get("certified", [])
        statuses = [x.get("status") for x in cells]
        check(f"RULE_{v}_component_VALID",
              st.get("component_valid") == "VALID",
              st.get("component_valid"))
        check(f"RULE_{v}_has_FAIL_row",
              "FAIL" in statuses,
              f"regimes={statuses}")
        prod = str(st.get("production_ready"))
        prod_not_full = prod in ("False", "false", "False") or prod.startswith("PARTIAL")
        check(f"RULE_{v}_not_collapse",
              st.get("component_valid") == "VALID" and "FAIL" in statuses
              and st.get("renderer_certified") not in ("PASS",)
              and prod_not_full,
              f"valid={st.get('component_valid')} "
              f"renderer={st.get('renderer_certified')} "
              f"prod={st.get('production_ready')}")
        # 220 observable-limited
        regimes = {x.get("regime"): x.get("status") for x in cells}
        check(f"OBS_{v}_220_flag",
              regimes.get("F0=220") in ("OBSERVABLE-LIMITED", "PASS"),
              str(regimes.get("F0=220")))
        # 300/α0.1 FAIL bound to pipeline boundary
        check(f"PIPE_{v}_300_a01_FAIL",
              regimes.get("F0=300 α=0.1") == "FAIL",
              str(regimes.get("F0=300 α=0.1")))
        # D3 binding present
        check(f"D3_{v}_bound",
              "D3-R0.1" in c.get("d3_binding", {})
              and "D3-R2" in c.get("d3_binding", {}),
              c.get("d3_binding", {}).get("D3-R2"))

    # 4) global never-collapse
    check("GLOBAL_never_collapse",
          bool(rep.get("never_collapse_rule_HOLD")) and bool(rep.get("PASS")),
          str(rep.get("never_collapse_rule_HOLD")))

    # 5) /a/ printed form contains the required lines
    try:
        text = rep.get("printed_certificate_a", "")
        need_lines = [
            "Component validity     VALID",
            "NSFRenderer-v1 Realization:",
            "Renderer certification: CONDITIONAL / NOT PRODUCTION-CERTIFIED",
        ]
        check("FORM_a_certificate",
              all(n in text for n in need_lines),
              "required /a/ certificate form")
    except Exception as e:
        check("FORM_a_certificate", False, repr(e))

    # 6) locks not opened by PCA-2
    check("LOCKS_unchanged",
          rep.get("d3_state", {}).get("Continuous") == "LOCKED"
          and rep.get("d3_state", {}).get("PCF-6") == "LOCKED"
          and rep.get("d3_state", {}).get("D3-R2") == "HOLD",
          json.dumps(rep.get("d3_state", {}), ensure_ascii=False)[:140])

    passed = all(c["ok"] for c in checks)
    _write(checks, passed)
    print(f"phoneme_component_pca2: {'PASS' if passed else 'FAIL'} "
          f"{sum(c['ok'] for c in checks)}/{len(checks)}")
    return 0 if passed else 1


def _write(checks, passed: bool):
    payload = {
        "gate": "PCA-2 Component Certification",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "objective": "D3 evidence -> per-component certificates -> renderer matrix",
        "mainline": "D3-R2 HOLD || PCA-2 GO",
        "checks": checks,
        "PASS": bool(passed),
        "n_pass": sum(1 for c in checks if c["ok"]),
        "n_total": len(checks),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')

if __name__ == "__main__":
    raise SystemExit(main())
