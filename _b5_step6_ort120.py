# -*- coding: utf-8 -*-
"""Step 6: install onnxruntime-gpu for CUDA 12, re-run B5 bench."""
import os
import sys
import time
import paramiko

sys.stdout.reconfigure(line_buffering=True)
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])
REMOTE = "/root/b5_gpu"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=90):
    print(">>", c[:140], flush=True)
    _, o, e = ssh.exec_command(c, timeout=t)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    if out:
        print(out[-1600:], flush=True)
    if err:
        print("ERR", err[-400:], flush=True)
    return out, err


run("pkill -f 'pip install' || true")
log = "/root/b5_gpu/pip_ort120.log"
run(f"rm -f {log} {log}.done")
run(
    "setsid nohup bash -c '"
    "/root/miniconda3/bin/pip install --no-cache-dir "
    "-i https://pypi.tuna.tsinghua.edu.cn/simple "
    "'\''onnxruntime-gpu==1.20.1'\'' "
    f"> {log} 2>&1; echo $? > {log}.done' "
    "< /dev/null > /dev/null 2>&1 & echo LAUNCHED"
)

for i in range(40):
    time.sleep(12)
    o, _ = run(f"cat {log}.done 2>/dev/null; tail -3 {log} 2>/dev/null")
    first = o.split("\n")[0].strip() if o else ""
    if first.isdigit():
        print("pip exit", first, flush=True)
        break

run("export LD_LIBRARY_PATH=/root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cudnn/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_runtime/lib:"
    "$LD_LIBRARY_PATH; "
    "/root/miniconda3/bin/python -c "
    "'import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())'")

# find cublas 12 / cudnn paths
run("find /root/miniconda3/lib/python3.12/site-packages/nvidia -name 'libcublasLt.so*' -o -name 'libcudnn.so*' 2>/dev/null | head")

env = (
    "export LD_LIBRARY_PATH=/root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cudnn/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_runtime/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_nvrtc/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cufft/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/curand/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cusolver/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/cusparse/lib:"
    "/root/miniconda3/lib/python3.12/site-packages/nvidia/nccl/lib:"
    "$LD_LIBRARY_PATH; "
)
run(env + "/root/miniconda3/bin/python -c "
    "'import onnxruntime as ort; s=ort.InferenceSession(\"" + REMOTE + "/ai_enc.onnx\", providers=[\"CUDAExecutionProvider\",\"CPUExecutionProvider\"]); print(s.get_providers())'")

run(env + f"cd {REMOTE} && /root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py "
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
print("step6 done", flush=True)
