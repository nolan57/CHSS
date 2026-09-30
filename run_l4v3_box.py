# -*- coding: utf-8 -*-
"""Upload L4-v3 assets to the box and launch GPU training."""
import os
import time
import paramiko

HOST, PORT = "connect.bjb2.seetacloud.com", 16346
USER, PW = "root", os.environ["SS_BOX_PW"]
PY = "/root/miniconda3/bin/python"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW, timeout=30,
            banner_timeout=40, look_for_keys=False, allow_agent=False)


def run(cmd, timeout=120):
    _, o, e = ssh.exec_command(cmd, timeout=timeout)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out, err


print(run("mkdir -p /root/l4v3")[0])
sftp = ssh.open_sftp()
t0 = time.time()
sftp.put("l4v3_renders.tgz", "/root/l4v3/renders.tgz")
print(f"tgz uploaded {time.time()-t0:.0f}s")
sftp.put("dA9_l4v3_train.py", "/root/l4v3/dA9_l4v3_train.py")
sftp.close()
print(run("cd /root/l4v3 && tar xzf renders.tgz && ls renders | wc -l")[0])
# launch training in background
run("cd /root/l4v3 && setsid nohup env L4V3_BOX=1 "
    f"{PY} -X utf8 dA9_l4v3_train.py "
    "< /dev/null > /root/l4v3/train.log 2>&1 & echo LAUNCHED")
for i in range(10):
    time.sleep(20)
    o, _ = run("tail -4 /root/l4v3/train.log 2>/dev/null")
    print(f"[poll {i}] {o[-160:] if o else 'starting...'}", flush=True)
    if "device" in o:
        break
ssh.close()
