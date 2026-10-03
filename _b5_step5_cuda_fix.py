# -*- coding: utf-8 -*-
"""Step 5: fix ORT CUDA deps (CUDA 13 libs or ORT CUDA-12 build), re-run bench."""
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


def run(c, t=120):
    print(">>", c[:140], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    if out:
        print(out[-1800:], flush=True)
    if err:
        print("ERR", err[-500:], flush=True)
    return out, err


def bg_pip(cmd, log):
    run(f"rm -f {log} {log}.done")
    run(
        f"setsid nohup bash -c '{cmd} > {log} 2>&1; echo $? > {log}.done' "
        f"< /dev/null > /dev/null 2>&1 & echo LAUNCHED"
    )
    for i in range(50):
        time.sleep(12)
        o, _ = run(f"cat {log}.done 2>/dev/null; tail -2 {log} 2>/dev/null")
        if ".done" in o or (o.strip() and o.strip()[0].isdigit() and "\n" in o):
            # done file exists
            if o.strip().split("\n")[0].strip().isdigit():
                print("pip exit", o.strip().split("\n")[0], flush=True)
                return True
        # also treat "Successfully installed" as done-ish if done lag
        if "Successfully installed" in o or "ERROR" in o or "error:" in o.lower():
            time.sleep(2)
            o2, _ = run(f"cat {log}.done 2>/dev/null")
            if o2.strip().isdigit():
                print("pip exit", o2.strip(), flush=True)
                return True
    return False


print("=== try CUDA 13 runtime libs ===")
ok = bg_pip(
    "/root/miniconda3/bin/pip install --no-cache-dir "
    "-i https://pypi.tuna.tsinghua.edu.cn/simple "
    "nvidia-cublas-cu13 nvidia-cudnn-cu13 nvidia-cuda-runtime-cu13 "
    "nvidia-cuda-nvrtc-cu13",
    "/root/b5_gpu/pip_c13.log",
)
o, _ = run("/root/miniconda3/bin/python -c "
           "'import onnxruntime as ort; print(ort.get_available_providers())'")
if "CUDAExecutionProvider" not in o or "Failed" in o:
    print("CUDA 13 path still broken; try ORT 1.22 (CUDA 12)", flush=True)
    bg_pip(
        "/root/miniconda3/bin/pip install --no-cache-dir "
        "-i https://pypi.tuna.tsinghua.edu.cn/simple "
        "'onnxruntime-gpu==1.22.0'",
        "/root/b5_gpu/pip_ort122.log",
    )

# LD_LIBRARY_PATH for pip nvidia libs
run("ls /root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib 2>/dev/null | head")
run("export LD_LIBRARY_PATH=/root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cudnn/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_runtime/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_nvrtc/lib:"
    "$LD_LIBRARY_PATH; "
    "/root/miniconda3/bin/python -c "
    "'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())'")

run("export LD_LIBRARY_PATH=/root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cudnn/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_runtime/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_nvrtc/lib:"
    "$LD_LIBRARY_PATH; "
    f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py "
    f"--dir {REMOTE} --provider cuda --out b5_gpu_rtf_out.json 2>&1", t=300)

run(f"cat {REMOTE}/b5_gpu_rtf_out.json")
sftp = ssh.open_sftp()
try:
    sftp.get(f"{REMOTE}/b5_gpu_rtf_out.json",
             r"D:\Docs\SS\DSS_project\b5_gpu_rtf_out.json")
    print("got result", flush=True)
except Exception as ex:
    print("MISS", ex, flush=True)
sftp.close()
ssh.close()
print("step5 done", flush=True)
