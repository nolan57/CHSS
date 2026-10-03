# -*- coding: utf-8 -*-
"""Upload B5 GPU L2 RTF assets and run the bench on the AutoDL box."""
import os
import sys
import time

import paramiko

BASE = r"D:\Docs\SS\DSS_project"
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])
REMOTE = "/root/b5_gpu"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=300):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()


o, e = run(f"mkdir -p {REMOTE}")
print("mkdir", o, e)

sftp = ssh.open_sftp()
files = [
    "b5_gpu_rtf_bench.py",
    os.path.join("cpp", "ai_enc.onnx"),
    os.path.join("cpp", "ai_vel.onnx"),
    os.path.join("cpp", "ai_gate_in.bin"),
    os.path.join("cpp", "ai_gate_ref.bin"),
    os.path.join("cpp", "ai_gate_meta.json"),
]
for f in files:
    local = os.path.join(BASE, f)
    remote = f"{REMOTE}/" + os.path.basename(f)
    sftp.put(local, remote)
    print("put", remote, os.path.getsize(local))
sftp.close()

print("=== install onnxruntime-gpu ===")
o, e = run(
    "/root/miniconda3/bin/pip install -q 'onnxruntime-gpu==1.30.0' 2>&1 | tail -15",
    t=600)
print(o)
if e:
    print("ERR", e[:400])

o, e = run(
    "/root/miniconda3/bin/python -c "
    "'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())'",
    t=60)
print("ORT", o, e)

print("=== bench cuda ===")
o, e = run(
    f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 "
    f"b5_gpu_rtf_bench.py --dir {REMOTE} --provider cuda "
    f"--out b5_gpu_rtf_out.json 2>&1",
    t=600)
print(o)
if e:
    print("ERR", e[:800])

o, e = run(f"cat {REMOTE}/b5_gpu_rtf_out.json 2>/dev/null || echo MISSING")
print("=== RESULT ===")
print(o)

sftp = ssh.open_sftp()
try:
    sftp.get(f"{REMOTE}/b5_gpu_rtf_out.json",
             os.path.join(BASE, "b5_gpu_rtf_out.json"))
    print("got b5_gpu_rtf_out.json")
except IOError as ex:
    print("MISS", ex)
sftp.close()
ssh.close()
