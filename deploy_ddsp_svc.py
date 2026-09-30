# -*- coding: utf-8 -*-
"""Deploy DDSP-SVC training: preprocess + train on the target-singer corpus."""
import os, paramiko, time, sys

HOST, PORT = "connect.bjb2.seetacloud.com", 16346
USER, PW = "root", os.environ.get("SS_BOX_PW", "")
PY = "/root/miniconda3/bin/python"
R = "/root/autodl-tmp/DDSP-SVC"

def run(ssh, cmd, timeout=1800):
    transport = ssh.get_transport()
    chan = transport.open_session()
    chan.settimeout(timeout)
    chan.exec_command(cmd)
    out = b""
    while True:
        if chan.exit_status_ready():
            out += chan.recv(65536)
            break
        if chan.recv_ready():
            out += chan.recv(65536)
        else:
            time.sleep(1)
    return out.decode("utf-8", "replace").strip()

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PW,
                timeout=30, banner_timeout=30)
    print("== connected ==")
    o = run(ssh, "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
    print("GPU:", o)
    o = run(ssh, f"ls {R}/data/train/audio | wc -l; ls {R}/data/val/audio | wc -l")
    print("data:", o)

    # install dependencies
    print("== installing deps ==")
    o = run(ssh, f"cd {R} && {PY} -m pip install -q pyworld librosa resampy "
                 f"tensorboard praat-parselmouth 2>&1 | tail -3", timeout=300)
    print("deps:", o if o else "OK")

    # preprocess
    print("== preprocessing (ContentVec + RMVPE + mel) ==")
    o = run(ssh, f"cd {R} && {PY} -X utf8 preprocess.py -c configs/reflow.yaml 2>&1 | tail -10",
            timeout=1800)
    print("preprocess:", o)

    # train (background, ~1-2h on 3080 Ti for 106 clips)
    print("== launching training ==")
    o = run(ssh, f"cd {R} && setsid nohup {PY} -X utf8 train_reflow.py "
                 f"-c configs/reflow.yaml -n ddssvc_target "
                 f"< /dev/null > /root/ddssvc_train.log 2>&1 & echo LAUNCHED")
    print("train:", o)

    # poll for 10 min
    for i in range(20):
        time.sleep(30)
        o = run(ssh, f"tail -3 /root/ddssvc_train.log 2>/dev/null")
        print(f"[poll {i}] {o[-200:] if o else 'starting...'}", flush=True)
        o2 = run(ssh, f"pgrep -f train_reflow >/dev/null && echo RUNNING || echo DONE")
        if o2 == "DONE":
            break

    print("== final log ==")
    o = run(ssh, f"tail -20 /root/ddssvc_train.log")
    print(o)
    ssh.close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
