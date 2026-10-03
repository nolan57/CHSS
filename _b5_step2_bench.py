# -*- coding: utf-8 -*-
"""Step 2: install onnxruntime-gpu and run B5 GPU RTF bench."""
import os
import sys
import paramiko

sys.stdout.reconfigure(line_buffering=True)
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])
REMOTE = "/root/b5_gpu"

print("connecting...", flush=True)
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=600):
    print(">>", c[:120], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    if out:
        print(out[-2000:], flush=True)
    if err:
        print("ERR", err[-800:], flush=True)
    return out, err


run("/root/miniconda3/bin/pip install -q 'onnxruntime-gpu==1.30.0' 2>&1 | tail -20",
    t=900)
run("/root/miniconda3/bin/python -c 'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())'", t=60)
run(f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py "
    f"--dir {REMOTE} --provider cuda --out b5_gpu_rtf_out.json 2>&1", t=600)
run(f"cat {REMOTE}/b5_gpu_rtf_out.json", t=30)
ssh.close()
print("step2 done", flush=True)
