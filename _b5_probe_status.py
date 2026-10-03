# -*- coding: utf-8 -*-
"""Quick status probe of the GPU box."""
import os
import sys
import paramiko

sys.stdout.reconfigure(line_buffering=True)
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=45):
    print(">>", c[:100], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    print(out[-1500:] if out else "(empty)", flush=True)
    if err:
        print("ERR", err[-400:], flush=True)


run("nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader")
run("ps aux | grep -E 'pip|python' | grep -v grep | head -15")
run("ls /root/b5_gpu")
run("/root/miniconda3/bin/python -c 'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())' 2>&1")
run("/root/miniconda3/bin/python -c 'import torch; print(torch.__version__, torch.cuda.is_available())'")
run("head -40 /root/autodl-tmp/DSS_project/m6_flowmatch.py")
run("head -50 /root/autodl-tmp/DSS_project/train_m6_flow.py")
ssh.close()
print("probe done", flush=True)
