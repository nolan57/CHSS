# -*- coding: utf-8 -*-
"""upload_r2v3_full: upload the C0 (R2-v3) dependency set to the box,
run a --smoke pre-flight there, and only then launch the full 60-epoch
run. Polls until the training writes its holdout line (or errors).

Deps (lean — the C0 train script imports nothing else):
  dA9_r2v3_train.py, dA9_r2v1_train.py (arch class),
  data_pipeline/dA9_vowel_geo_lib.npz, data_pipeline/dA9_multisinger/
  voweltrack_v1/*.npz
"""
import os
import sys
import time

import paramiko

BASE = r"D:\Docs\SS\DSS_project"
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("connect.bjb2.seetacloud.com", port=16346, username="root",
            password=os.environ.get("SS_BOX_PW", "6KYbgLGC/fMq"),
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=300):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode().strip(), e.read().decode().strip()


sftp = ssh.open_sftp()
run("pkill -f dA9_r2v3 || true")
run("mkdir -p /root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1")
for f in ("dA9_r2v3_train.py", "dA9_r2v1_train.py"):
    sftp.put(os.path.join(BASE, f), "/root/l4v6/" + f)
    print("put", f)
sftp.put(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
         "/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz")
print("put dA9_vowel_geo_lib.npz")
vt = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
n = 0
for f in os.listdir(vt):
    if f.endswith(".npz"):
        sftp.put(os.path.join(vt, f),
                 "/root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1/"
                 + f)
        n += 1
print("put voweltrack:", n)
sftp.close()

# --- smoke pre-flight (synchronous) ---
o, e = run("cd /root/l4v6 && rm -f r2v3_smoke_out.json && "
           "/root/miniconda3/bin/python -X utf8 dA9_r2v3_train.py "
           "--smoke 2>&1 | tail -20", t=900)
print("=== SMOKE ===")
print(o)
if e:
    print("SMOKE STDERR:", e[-500:])
o, _ = run("cat /root/l4v6/r2v3_smoke_out.json 2>/dev/null || echo NO_SMOKE_JSON")
print(o)
if "NO_SMOKE_JSON" in o or '"smoke": true' not in o:
    print("SMOKE FAILED — not launching full run")
    ssh.close()
    sys.exit(1)

# --- full run ---
o, e = run("cd /root/l4v6 && rm -f r2v3_renderer_out.json && "
           "setsid nohup env L4V3_BOX=1 /root/miniconda3/bin/python "
           "-X utf8 dA9_r2v3_train.py < /dev/null "
           "> /root/l4v6/train_r2v3.log 2>&1 & echo LAUNCHED")
print("=== FULL ===", o, e)
for i in range(60):
    time.sleep(25)
    o, _ = run("tail -3 /root/l4v6/train_r2v3.log 2>/dev/null")
    last = o[-160:] if o else "..."
    print(f"[poll {i}] {last}", flush=True)
    if "holdout mel L1" in o or "Error" in o or "Traceback" in o:
        break
o, _ = run("cat /root/l4v6/r2v3_renderer_out.json 2>/dev/null || echo NOT_DONE")
print("=== RESULT ===")
print(o)
ssh.close()
