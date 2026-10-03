# -*- coding: utf-8 -*-
"""Step 7: upload LF shell script, install ORT 1.20.0 CUDA12, run bench."""
import os
import sys
import time
import paramiko

sys.stdout.reconfigure(line_buffering=True)
HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])
REMOTE = "/root/b5_gpu"
BASE = r"D:\Docs\SS\DSS_project"

sh_path = os.path.join(BASE, "_b5_run_cuda12.sh")
# ensure LF
with open(sh_path, "rb") as f:
    data = f.read().replace(b"\r\n", b"\n")
with open(sh_path, "wb") as f:
    f.write(data)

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
        print(out[-2200:], flush=True)
    if err:
        print("ERR", err[-500:], flush=True)
    return out, err


sftp = ssh.open_sftp()
sftp.put(sh_path, f"{REMOTE}/b5_run_cuda12.sh")
sftp.close()
run(f"chmod +x {REMOTE}/b5_run_cuda12.sh")

log = f"{REMOTE}/run_cuda12.log"
run(f"rm -f {log} {log}.done")
run(
    f"setsid nohup bash {REMOTE}/b5_run_cuda12.sh > {log} 2>&1; "
    f"echo $? > {log}.done & echo LAUNCHED"
)
# the above backgrounds wrongly; do it properly
run(f"rm -f {log} {log}.done")
run(
    f"setsid nohup bash -c 'bash {REMOTE}/b5_run_cuda12.sh > {log} 2>&1; echo $? > {log}.done' "
    f"< /dev/null > /dev/null 2>&1 & echo LAUNCHED2"
)

for i in range(50):
    time.sleep(12)
    o, _ = run(f"cat {log}.done 2>/dev/null; tail -4 {log} 2>/dev/null")
    first = o.split("\n")[0].strip() if o else ""
    if first.isdigit():
        print("script exit", first, flush=True)
        break

run(f"cat {REMOTE}/b5_gpu_rtf_out.json 2>/dev/null || echo MISSING")
sftp = ssh.open_sftp()
try:
    sftp.get(f"{REMOTE}/b5_gpu_rtf_out.json",
             r"D:\Docs\SS\DSS_project\b5_gpu_rtf_out.json")
    print("got result", flush=True)
except Exception as ex:
    print("MISS", ex, flush=True)
    try:
        sftp.get(log, r"D:\Docs\SS\DSS_project\b5_run_cuda12.log")
        print("got log", flush=True)
    except Exception as ex2:
        print("no log", ex2, flush=True)
sftp.close()
ssh.close()
print("step7 done", flush=True)
