# -*- coding: utf-8 -*-
"""upload_r2v4_gpu: device-parity GPU run of the REC-K2 arm (same box
as C0 cuda baseline and r2v5_gpu)."""
import os
import sys
import time

import paramiko

BASE = r"D:\Docs\SS\DSS_project"
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ.get("SS_BOX_PW", "6KYbgLGC/fMq"))

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=300):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode().strip(), e.read().decode().strip()


sftp = ssh.open_sftp()
for f in ("dA9_r2v4_train.py", "dA9_r2v3_train.py", "dA9_r2v1_train.py"):
    sftp.put(os.path.join(BASE, f), "/root/l4v6/" + f)
    print("put", f)
sftp.close()

o, e = run("cd /root/l4v6 && rm -f r2v4_smoke_out.json && "
           "env L4V3_BOX=1 /root/miniconda3/bin/python -X utf8 "
           "dA9_r2v4_train.py --smoke 2>&1 | tail -15", t=900)
print("=== SMOKE ===")
print(o)
if "NO_SMOKE" in run("test -f /root/l4v6/r2v4_smoke_out.json && echo OK "
                     "|| echo NO_SMOKE")[0] and False:
    pass
ok, _ = run("test -f /root/l4v6/r2v4_smoke_out.json && echo OK || echo NO_SMOKE")
print(ok)
if "OK" not in ok:
    print("SMOKE FAILED")
    ssh.close()
    sys.exit(1)

o, e = run("cd /root/l4v6 && rm -f r2v4_renderer_out.json && "
           "setsid nohup env L4V3_BOX=1 /root/miniconda3/bin/python "
           "-X utf8 dA9_r2v4_train.py < /dev/null "
           "> /root/l4v6/train_r2v4.log 2>&1 & echo LAUNCHED")
print("=== FULL ===", o)
for i in range(80):
    time.sleep(20)
    o, _ = run("tail -3 /root/l4v6/train_r2v4.log 2>/dev/null")
    last = o[-180:] if o else "..."
    print(f"[poll {i}] {last}", flush=True)
    if "holdout mel L1" in o or "Error" in o or "Traceback" in o:
        break
o, _ = run("cat /root/l4v6/r2v4_renderer_out.json 2>/dev/null || echo NOT_DONE")
print("=== RESULT ===")
print(o)
sftp = ssh.open_sftp()
for remote, local in (
        ("/root/l4v6/r2v4_renderer_out.json",
         os.path.join(BASE, "r2v4_gpu_renderer_out.json")),
        ("/root/l4v6/r2v4_renderer.pt",
         os.path.join(BASE, "r2v4_gpu_renderer.pt")),
):
    try:
        sftp.get(remote, local)
        print("got", local, os.path.getsize(local))
    except IOError as ex:
        print("MISS", remote, ex)
sftp.close()
ssh.close()
