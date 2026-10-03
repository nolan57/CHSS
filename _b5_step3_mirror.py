# -*- coding: utf-8 -*-
"""Step 3: kill stuck pip, install onnxruntime-gpu via aliyun mirror, run bench."""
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


def run(c, t=420):
    print(">>", c[:140], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    print(out[-2500:] if out else "(empty)", flush=True)
    if err:
        print("ERR", err[-600:], flush=True)
    return out, err


run("pkill -f 'pip install' || true; sleep 1; ps aux | grep pip | grep -v grep || true")
run("/root/miniconda3/bin/pip install -q --no-cache-dir "
    "-i https://mirrors.aliyun.com/pypi/simple/ "
    "'onnxruntime-gpu==1.30.0' 2>&1 | tail -25", t=420)
run("/root/miniconda3/bin/python -c "
    "'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())'")
run(f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py "
    f"--dir {REMOTE} --provider cuda --out b5_gpu_rtf_out.json 2>&1", t=300)
run(f"cat {REMOTE}/b5_gpu_rtf_out.json")
ssh.close()
print("step3 done", flush=True)
