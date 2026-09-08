"""Finalize AVID batch-2 done.json after partial retries."""
import json
import os
import wave

DATA_DIR = r"D:\Docs\SS\DSS_project\data_pipeline"

# Expected successful speakers from the 9-speaker target
TARGET = {"9", "20", "23", "24", "25", "26", "29", "31", "33"}

# Verify each spk file exists and is a valid WAV
results = []
for spk in sorted(TARGET, key=lambda x: int(x)):
    found = None
    for fn in os.listdir(DATA_DIR):
        # Match avid_Spk{spk}_{date}.wav pattern (case-sensitive Spk)
        if fn.startswith(f"avid_Spk{spk}_") and fn.endswith(".wav"):
            found = fn
            break
        # Also match lowercase spk19
        if fn.startswith(f"avid_spk{spk}.") and fn.endswith(".wav"):
            found = fn
            break
    if found:
        path = os.path.join(DATA_DIR, found)
        size_mb = round(os.path.getsize(path) / 1e6, 2)
        # Try to verify WAV
        try:
            with wave.open(path, "rb") as w:
                dur = w.getnframes() / w.getframerate()
                valid = True
        except Exception:
            valid = False
            dur = 0
        results.append({
            "spk": spk,
            "status": "downloaded" if valid else "corrupted",
            "mb": size_mb,
            "file": found,
            "duration_sec": round(dur, 1),
        })
    else:
        results.append({"spk": spk, "status": "missing"})

# Write final
out_path = os.path.join(DATA_DIR, "avid_batch2_final.json")
with open(out_path, "w") as f:
    json.dump(results, f, indent=2)

# Summary
ok = [r for r in results if r["status"] == "downloaded"]
bad = [r for r in results if r["status"] != "downloaded"]
print(f"AVID batch-2 final: {len(ok)}/{len(results)} successful")
print(f"  Success: {[r['spk'] for r in ok]}")
print(f"  Failed:  {[r['spk'] for r in bad]}")
print(f"Written: {out_path}")
