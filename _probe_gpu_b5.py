# -*- coding: utf-8 -*-
"""Probe the AutoDL GPU box for B5 L2 RTF work."""
import os
import paramiko

HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=60):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()


cmds = [
    "nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader",
    "/root/miniconda3/bin/python -c 'import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)'",
    "ls /root/l4v6 2>/dev/null | head -50",
    "/root/miniconda3/bin/python -c 'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())' 2>&1 | tail -8",
    "ls /root/autodl-tmp 2>/dev/null | head -20",
    "find /root -maxdepth 3 -name 'ai_*.onnx' -o -name 'm6_flowmatch.py' -o -name 'verify_v41b1_gates.py' 2>/dev/null | head -30",
]
for c in cmds:
    o, e = run(c)
    print("===", c[:100])
    print(o if o else "(empty)")
    if e:
        print("ERR", e[:400])
ssh.close()
