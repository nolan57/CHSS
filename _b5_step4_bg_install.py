# -*- coding: utf-8 -*-
"""Step 4: background pip install onnxruntime-gpu, poll, then run bench."""
import os
import sys
import time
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


def run(c, t=60):
    print(">>", c[:140], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    if out:
        print(out[-2000:], flush=True)
    if err:
        print("ERR", err[-400:], flush=True)
    return out, err


run("pkill -f 'pip install' || true")
run("rm -f /root/b5_gpu/pip.log /root/b5_gpu/pip.done /root/b5_gpu/pip.fail")
run(
    "setsid nohup bash -c '"
    "/root/miniconda3/bin/pip install --no-cache-dir "
    "-i https://mirrors.aliyun.com/pypi/simple/ "
    "-i https://pypi.tuna.tsinghua.edu.cn/simple "
    "onnxruntime-gpu==1.30.0 "
    "> /root/b5_gpu/pip.log 2>&1; "
    "echo $? > /root/b5_gpu/pip.done' "
    "< /dev/null > /dev/null 2>&1 & echo LAUNCHED"
)

for i in range(40):
    time.sleep(15)
    o, _ = run("cat /root/b5_gpu/pip.done 2>/dev/null; tail -3 /root/b5_gpu/pip.log 2>/dev/null; "
               "/root/miniconda3/bin/python -c "
               "'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())' 2>&1 | tail -2")
    if "CUDAExecutionProvider" in o:
        print("CUDA EP ready", flush=True)
        break
    if os.path.exists("/root/b5_gpu/pip.done") or "pip.done" in o:
        # check exit
        if "0" in o.split("\n")[0][:3] and "CUDA" in o:
            break
    print(f"[poll {i}]", flush=True)

run(f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py "
    f"--dir {REMOTE} --provider cuda --out b5_gpu_rtf_out.json 2>&1", t=300)
run(f"cat {REMOTE}/b5_gpu_rtf_out.json 2>/dev/null || echo MISSING")

sftp = ssh.open_sftp()
try:
    sftp.get(f"{REMOTE}/b5_gpu_rtf_out.json",
             r"D:\Docs\SS\DSS_project\b5_gpu_rtf_out.json")
    print("got b5_gpu_rtf_out.json", flush=True)
except Exception as ex:
    print("MISS", ex, flush=True)
    try:
        sftp.get(f"{REMOTE}/pip.log", r"D:\Docs\SS\DSS_project\b5_pip.log")
        print("got pip.log", flush=True)
    except Exception as ex2:
        print("no pip.log", ex2, flush=True)
sftp.close()
ssh.close()
print("step4 done", flush=True)
