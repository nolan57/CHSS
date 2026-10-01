# -*- coding: utf-8 -*-
"""Upload multi-singer pairs to the box and train L4-v6 (GPU)."""
import os
import time
import paramiko

HOST, PORT = "connect.bjb2.seetacloud.com", 16346
USER, PW = "root", os.environ["SS_BOX_PW"]
PY = "/root/miniconda3/bin/python"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW, timeout=25,
            banner_timeout=40, look_for_keys=False, allow_agent=False)


def run(cmd, t=600):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode().strip()


print("GPU:", run("nvidia-smi --query-gpu=name --format=csv,noheader"))
print(run("mkdir -p /root/l4v6"))
sftp = ssh.open_sftp()
t0 = time.time()
sftp.put("l4v6_pairs.tgz", "/root/l4v6/pairs.tgz")
sftp.put("dA9_l4v5_train.py", "/root/l4v6/dA9_l4v6_train.py")
print(f"uploaded {time.time()-t0:.0f}s")
sftp.close()
print(run("cd /root/l4v6 && tar xzf pairs.tgz && ls renders | wc -l "
          "&& ls clips | wc -l && ls zcache | wc -l"))
sed = ("sed -i "
       "'s|/root/l4v3/renders_v2|/root/l4v6/renders|g; "
       "s|/root/l4v3/clips|/root/l4v6/clips|g; "
       "s|/root/l4v3/zcache|/root/l4v6/zcache|g; "
       "s|l4_completion_v5.pt|l4_completion_v6.pt|g; "
       "s|l4_completion_v5_out.json|l4_completion_v6_out.json|g' "
       "/root/l4v6/dA9_l4v6_train.py")
print(run(sed))
print(run("grep -n 'REN =\\|CLIPS =\\|ZC =\\|OUT =' "
          "/root/l4v6/dA9_l4v6_train.py | head -5"))
print(run("cd /root/l4v6 && setsid nohup env L4V3_BOX=1 "
          f"{PY} -X utf8 dA9_l4v6_train.py "
          "< /dev/null > /root/l4v6/train.log 2>&1 & echo LAUNCHED"))
for i in range(40):
    time.sleep(25)
    o = run("tail -2 /root/l4v6/train.log 2>/dev/null")
    print(f"[poll {i}] {o[-110:] if o else '...'}", flush=True)
    if "holdout L1" in o or "Error" in o:
        break
ssh.close()
