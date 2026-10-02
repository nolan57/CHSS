# -*- coding: utf-8 -*-
"""upload_r2v5_gpu: device-parity GPU run of the C1(b) arm on the
same box family as the original C0 cuda baseline.

Uses L4V3_BOX=1 paths under /root/l4v6. Requires the multi-singer
corpus (renders_v1 / zcache_v1 / clips_v1) already on the box from
the C0 upload; this script only pushes the new trainer + shared deps.

Run:  python -X utf8 upload_r2v5_gpu.py [--smoke-only]
"""
import json
import os
import sys
import time

import paramiko

BASE = r"D:\Docs\SS\DSS_project"
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ.get("SS_BOX_PW", "6KYbgLGC/fMq"))
SMOKE_ONLY = "--smoke-only" in sys.argv

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=300):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode().strip(), e.read().decode().strip()


print("=== BOX STATE ===")
o, _ = run("nvidia-smi -L; ls /root/l4v6/dA9_r2v3_train.py "
           "/root/l4v6/dA9_r2v1_train.py 2>/dev/null; "
           "ls /root/l4v6/renders_v1 2>/dev/null | wc -l; "
           "ls /root/l4v6/zcache_v1 2>/dev/null | wc -l; "
           "ls /root/l4v6/clips_v1 2>/dev/null | wc -l; "
           "ls /root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz 2>/dev/null; "
           "cat /root/l4v6/r2v3_renderer_out.json 2>/dev/null | head -20")
print(o)

sftp = ssh.open_sftp()
for f in ("dA9_r2v5_train.py", "dA9_r2v3_train.py", "dA9_r2v1_train.py"):
    sftp.put(os.path.join(BASE, f), "/root/l4v6/" + f)
    print("put", f)
# geo lib + voweltrack if missing
_, _ = run("mkdir -p /root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1")
try:
    sftp.stat("/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz")
    print("geo lib already on box")
except IOError:
    sftp.put(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
             "/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz")
    print("put dA9_vowel_geo_lib.npz")
vt = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
n = 0
for f in os.listdir(vt):
    if f.endswith(".npz"):
        rp = ("/root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1/"
              + f)
        try:
            sftp.stat(rp)
        except IOError:
            sftp.put(os.path.join(vt, f), rp)
            n += 1
print("put voweltrack new:", n)
sftp.close()

# --- smoke ---
o, e = run("cd /root/l4v6 && rm -f r2v5_smoke_out.json && "
           "env L4V3_BOX=1 /root/miniconda3/bin/python -X utf8 "
           "dA9_r2v5_train.py --smoke 2>&1 | tail -25", t=900)
print("=== SMOKE ===")
print(o)
if e:
    print("SMOKE STDERR:", e[-500:])
o, _ = run("cat /root/l4v6/r2v5_smoke_out.json 2>/dev/null || echo NO_SMOKE_JSON")
print(o)
if "NO_SMOKE_JSON" in o:
    print("SMOKE FAILED — not launching full run")
    ssh.close()
    sys.exit(1)

if SMOKE_ONLY:
    ssh.close()
    sys.exit(0)

# --- full GPU run ---
o, e = run("cd /root/l4v6 && rm -f r2v5_renderer_out.json && "
           "setsid nohup env L4V3_BOX=1 /root/miniconda3/bin/python "
           "-X utf8 dA9_r2v5_train.py < /dev/null "
           "> /root/l4v6/train_r2v5.log 2>&1 & echo LAUNCHED")
print("=== FULL ===", o, e)
for i in range(80):
    time.sleep(20)
    o, _ = run("tail -3 /root/l4v6/train_r2v5.log 2>/dev/null")
    last = o[-180:] if o else "..."
    print(f"[poll {i}] {last}", flush=True)
    if "holdout mel L1" in o or "Error" in o or "Traceback" in o:
        break
o, _ = run("cat /root/l4v6/r2v5_renderer_out.json 2>/dev/null || echo NOT_DONE")
print("=== RESULT ===")
print(o)

# pull evidence
sftp = ssh.open_sftp()
for remote, local in (
        ("/root/l4v6/r2v5_renderer_out.json",
         os.path.join(BASE, "r2v5_gpu_renderer_out.json")),
        ("/root/l4v6/r2v5_renderer.pt",
         os.path.join(BASE, "r2v5_gpu_renderer.pt")),
):
    try:
        sftp.get(remote, local)
        print("got", local, os.path.getsize(local))
    except IOError as ex:
        print("MISS", remote, ex)
sftp.close()
ssh.close()
