# -*- coding: utf-8 -*-
"""Deploy Stage-2 D5 training to the AutoDL GPU box: upload the 7 MB bundle,
preflight, train (30 epochs, CUDA), run the D5 holdout gate, download the
verdict. Password from the conversation — reset after the session."""
import os
import sys
import time

import paramiko

HOST, PORT = "connect.bjb2.seetacloud.com", 23196
USER, PW = "root", os.environ.get("SS_BOX_PW", "")
REMOTE = "/root/autodl-tmp/stg2_run"
BUNDLE = [
    ("data_pipeline/data03_stg2_real_geo_merged/stg2_corpus_merged.npz",
     "stg2_corpus_merged.npz"),
    ("stg2_d5_holdout.json", "stg2_d5_holdout.json"),
    ("train_stg2_core.py", "train_stg2_core.py"),
    ("gate_stg2_holdout.py", "gate_stg2_holdout.py"),
]
PY = "/root/miniconda3/bin/python"


def run(ssh, cmd, timeout=600):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    o = out.read().decode("utf-8", "replace")
    e = err.read().decode("utf-8", "replace")
    rc = out.channel.recv_exit_status()
    return rc, o, e


def main():
    if not PW:
        print("SS_BOX_PW not set")
        return 1
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PW,
                timeout=30, banner_timeout=30)
    print("== connected ==")

    rc, o, e = run(ssh, "nvidia-smi --query-gpu=name,memory.total "
                        "--format=csv,noheader")
    print("GPU:", o.strip() or e.strip())
    rc, o, e = run(ssh, f"{PY} -c 'import torch; print(torch.__version__, "
                        f"torch.cuda.is_available())'")
    print("torch:", o.strip() or e.strip())

    run(ssh, f"mkdir -p {REMOTE}")
    sftp = ssh.open_sftp()
    for local, remote_name in BUNDLE:
        sftp.put(local, f"{REMOTE}/{remote_name}")
        print("put", remote_name)
    sftp.close()

    rc, o, e = run(ssh, f"cd {REMOTE} && {PY} -X utf8 -c \""
                        f"import numpy as np; z=np.load('stg2_corpus_merged.npz'); "
                        f"print({{'utts': int(z['singer'].shape[0]), "
                        f"'singers': int(z['singer'].max())+1, "
                        f"'qg_mass': float(z['qg'].sum())}})\"")
    print("preflight:", o.strip() or e.strip())

    print("== launching training (30 epochs, CUDA) ==")
    run(ssh, f"cd {REMOTE} && setsid nohup {PY} -X utf8 "
             f"train_stg2_core.py --corpus stg2_corpus_merged.npz "
             f"--holdout-file stg2_d5_holdout.json --epochs 30 --bs 32 "
             f"--device cuda --outdir {REMOTE} "
             f"< /dev/null > train_run.log 2>&1 &")

    for i in range(120):                      # poll up to 60 min
        time.sleep(30)
        rc, o, e = run(ssh, f"cd {REMOTE} && (pgrep -f train_stg2_core "
                            f"> /dev/null && echo RUNNING) || echo DONE")
        state = o.strip().splitlines()[-1] if o.strip() else "?"
        tail = run(ssh, f"tail -2 {REMOTE}/train_run.log")[1].strip()
        print(f"[poll {i}] {state} | {tail.splitlines()[-1] if tail else ''}",
              flush=True)
        if state == "DONE":
            break

    print("== train log tail ==")
    print(run(ssh, f"tail -6 {REMOTE}/train_run.log")[1])

    print("== D5 gate ==")
    rc, o, e = run(ssh, f"cd {REMOTE} && {PY} -X utf8 "
                        f"gate_stg2_holdout.py --corpus stg2_corpus_merged.npz "
                        f"--ckpt {REMOTE}/stg2_core.pt "
                        f"--holdout-file stg2_d5_holdout.json "
                        f"--out {REMOTE}", timeout=600)
    print(o or e)

    sftp = ssh.open_sftp()
    for f in ("gate_holdout.json", "stg2_core.pt"):
        try:
            sftp.get(f"{REMOTE}/{f}", f)
            print("got", f, os.path.getsize(f), "bytes")
        except Exception as exc:             # noqa: BLE001
            print("download fail", f, exc)
    sftp.close()
    ssh.close()
    print("== DEPLOYMENT COMPLETE ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())
