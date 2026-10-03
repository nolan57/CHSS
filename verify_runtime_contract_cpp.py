# -*- coding: utf-8 -*-
"""verify_runtime_contract_cpp: run C++ object-model freeze smoke, write evidence."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_runtime_contract_cpp_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_runtime_object.bat")
    r = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, cwd=CPP)
    text = (r.stdout or "") + (r.stderr or "")
    # extract JSON block
    start = text.find("{")
    end = text.rfind("}")
    parsed = None
    if start >= 0 and end > start:
        try:
            parsed = json.loads(text[start:end + 1])
        except Exception as e:  # noqa: BLE001
            parsed = {"parse_error": repr(e), "raw": text[start:end + 1]}
    ok = bool(parsed and parsed.get("PASS"))
    payload = {
        "gate": "C++ Runtime object model freeze (mirror of runtime_contract.py)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
        "build": os.path.basename(bat),
        "returncode": r.returncode,
        "cpp_report": parsed,
        "python_mirror": "runtime_contract.py",
        "PASS": ok,
        "note": "Header-only object graph; no DSP/NN. ABI freeze is a later step.",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("cpp", ok, "rc", r.returncode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
