# -*- coding: utf-8 -*-
"""Zero-GPU probe: conditioning contract + phoneme inventory (Stage-2 prep)."""
import glob, json, os, re

C = r"D:\Docs\SS\DSS_project"
ANN = os.path.join(C, "data_pipeline", "data02_out", "ann")

m6 = open(os.path.join(C, "m6_flowmatch.py"), encoding="utf-8").read()
print("m6_flowmatch.py bytes:", len(m6))

# 1) where do Z_DIM / CONTROL_DIM come from, and is there any phn token?
for tok in ("Z_DIM", "CONTROL_DIM"):
    hit = re.search(rf"{tok}\s*=\s*(\d+)", m6)
    print(tok, "=", hit.group(1) if hit else "?")
print("phn token in m6_flowmatch:", "phn" in m6)

# 2) cond assembly in encoder_features (the Stage-2 seam)
m = re.search(r"torch\.cat\(\[([^\]]*)\][^)]*\)", m6[m6.find("def encoder_features"):])
print("cond concat:", m.group(1).strip() if m else "?")

# 3) phoneme inventory coverage over the real corpus (CPU, no render)
files = sorted(glob.glob(os.path.join(ANN, "*.json")))
print("ann files:", len(files))
inv, nanno = set(), 0
for fp in files:
    try:
        d = json.load(open(fp, encoding="utf-8"))
    except Exception:
        continue
    nanno += 1
    for p in d.get("phn", []) or []:
        if p not in ("SP", "AP", ""):
            inv.add(p)
print("parsed ann:", nanno, "| distinct non-pause phonemes:", len(inv))
print("sample:", sorted(inv)[:60])

FIN = ["a","o","e","i","u","v","ai","ei","ui","ao","ou","iu","ie","ve","er",
       "an","en","in","un","vn","ang","eng","ing","ong","iong","ue","ia","ua",
       "uo","uai","uan","uang","ian","iao","iang"]
have = inv & set(FIN)
print("finals covered:", len(have), "/", len(FIN), "| missing:", sorted(set(FIN) - inv))
