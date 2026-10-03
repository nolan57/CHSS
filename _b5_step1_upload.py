# -*- coding: utf-8 -*-
"""Step 1: connect, mkdir, upload B5 assets. Flush prints."""
import os
import sys
import paramiko

sys.stdout.reconfigure(line_buffering=True)
BASE = r"D:\Docs\SS\DSS_project"
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])
REMOTE = "/root/b5_gpu"

print("connecting...", flush=True)
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)
print("connected", flush=True)

_, o, e = ssh.exec_command(f"mkdir -p {REMOTE}", timeout=30)
print("mkdir", o.read().decode().strip(), e.read().decode().strip(), flush=True)

sftp = ssh.open_sftp()
for f in ["b5_gpu_rtf_bench.py", "cpp/ai_enc.onnx", "cpp/ai_vel.onnx",
          "cpp/ai_gate_in.bin", "cpp/ai_gate_ref.bin", "cpp/ai_gate_meta.json"]:
    local = os.path.join(BASE, f)
    remote = f"{REMOTE}/" + os.path.basename(f)
    sftp.put(local, remote)
    print("put", remote, os.path.getsize(local), flush=True)
sftp.close()
ssh.close()
print("upload done", flush=True)
