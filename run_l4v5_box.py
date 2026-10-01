# -*- coding: utf-8 -*-
"""Upload L4-v5 training assets to the NEW box (bjb1:10669) and launch."""
import os
import time
import paramiko

HOST, PORT = "connect.bjb1.seetacloud.com", 10669
USER, PW = "root", os.environ["SS_BOX_PW"]
PY = "/root/miniconda3/bin/python"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW, timeout=30,
            banner_timeout=40, look_for_keys=False, allow_agent=False)


def run(cmd, timeout=300):
    _, o, e = ssh.exec_command(cmd, timeout=timeout)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return (out + ("\nERR: " + err[:300] if err else ""))


print("== env ==")
print(run("nvidia-smi --query-gpu=name --format=csv,noheader; "
          f"{PY} -c 'import torch, librosa, soundfile, scipy; "
          "print(torch.__version__, torch.cuda.is_available())'"))
print(run("mkdir -p /root/l4v5 /root/l4v5/clips"))
sftp = ssh.open_sftp()
for local, remote in (("l4v5_renders.tgz", "/root/l4v5/renders.tgz"),
                      ("l4v5_wavs.tgz", "/root/l4v5/wavs.tgz"),
                      ("l4v4_zcache.tgz", "/root/l4v5/zcache.tgz"),
                      ("dA9_l4v5_train.py", "/root/l4v5/dA9_l4v5_train.py")):
    t0 = time.time()
    sftp.put(local, remote)
    print(f"uploaded {local} {time.time()-t0:.0f}s", flush=True)
sftp.close()
print(run("cd /root/l4v5 && tar xzf renders.tgz && tar xzf wavs.tgz -C clips "
          "&& tar xzf zcache.tgz && ls renders_v2 | wc -l && ls clips | wc -l "
          "&& ls zcache | wc -l"))
# adapt: the v5 script expects renders under /root/l4v5/renders_v2,
# clips under /root/l4v5/clips, zcache under /root/l4v5/zcache,
# but BOX paths in the script are /root/l4v3/* — symlink
print(run("ln -sfn /root/l4v5/renders_v2 /root/l4v3_renders_v2 2>/dev/null; "
          "mkdir -p /root/l4v3 && ln -sfn /root/l4v5/renders_v2 "
          "/root/l4v3/renders_v2 && ln -sfn /root/l4v5/clips "
          "/root/l4v3/clips_link && true"))
# simplest: run with a small wrapper that rewrites the path constants
print(run("cd /root/l4v5 && sed -i 's|/root/l4v3/renders_v2|/root/l4v5/renders_v2|; "
          "s|/root/l4v3/clips|/root/l4v5/clips|; "
          "s|/root/l4v3/zcache|/root/l4v5/zcache|; "
          "s|/root/l4v3\" if BOX|/root/l4v5\" if BOX|g' dA9_l4v5_train.py && "
          "grep -n 'REN\\|CLIPS\\|ZC =\\|OUT =' dA9_l4v5_train.py | head -6"))
print(run("cd /root/l4v5 && setsid nohup env L4V3_BOX=1 "
          f"{PY} -X utf8 dA9_l4v5_train.py "
          "< /dev/null > /root/l4v5/train.log 2>&1 & echo LAUNCHED"))
for i in range(60):
    time.sleep(30)
    o, _ = run("tail -3 /root/l4v5/train.log 2>/dev/null"), None
    o = run("tail -3 /root/l4v5/train.log 2>/dev/null")[0]
    print(f"[poll {i}] {o[-130:] if o else '...'}", flush=True)
    if "holdout L1" in o:
        break
ssh.close()
