"""upload_c2_files: push the 5 C2-Stage-1 files to the AutoDL instance and
run the remote pre-flight (sha256 match + import test + dependency presence).

Files (all small): train_v42_c2.py, joint_graph_v42.py, tract/waveguide.py,
tract/tract_geometry.py, tract/__init__.py — the latter three were trimmed
from the 9-16 code bundle (B1 needed no online waveguide render).
"""
import hashlib
import sys
import time

import paramiko

HOST, PORT, USER, PW = "connect.bjb2.seetacloud.com", 41630, "root", \
    "Xjy/PsQOJa+/"
RDIR = "/root/autodl-tmp/DSS_project"
FILES = ["train_v42_c2.py", "joint_graph_v42.py", "tract/waveguide.py",
         "tract/tract_geometry.py", "tract/__init__.py"]


def sha(b):
    return hashlib.sha256(b).hexdigest()[:16]


def run(ssh, cmd, timeout=180):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    return out.channel.recv_exit_status(), out.read().decode(), \
        err.read().decode()


def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    for attempt in range(5):
        try:
            ssh.connect(HOST, port=PORT, username=USER, password=PW,
                        timeout=30, banner_timeout=30)
            break
        except Exception as exc:                            # noqa: BLE001
            print(f"[conn] retry {attempt+1}: {exc}", flush=True)
            time.sleep(10)
    else:
        return 1
    sftp = ssh.open_sftp()
    print("[conn] ok; disk:", run(ssh, "df -h /root/autodl-tmp | tail -1")[1]
          .strip(), flush=True)
    for f in FILES:
        local = f
        data = open(local, "rb").read()
        rp = f"{RDIR}/{f}"
        run(ssh, f"mkdir -p {RDIR}/$(dirname {f})")
        sftp.put(local, rp)
        code, out, _ = run(ssh, f"sha256sum {rp}")
        rsha = out.split()[0][:16]
        ok = rsha == sha(data)
        print(f"[{'OK ' if ok else 'BAD'}] {f}  local {sha(data)} "
              f"remote {rsha}  ({len(data)} B)", flush=True)
        if not ok:
            sftp.close(), ssh.close()
            return 1
    # ── remote pre-flight ────────────────────────────────────────────────────
    pre = [
        ("deps present",
         f"cd {RDIR} && ls -la v41b1_final.pth checkpoints/bio_latent_final.pth "
         "data_pipeline/measured_corpus_v42.npz 2>&1 | awk '{print $NF, $5}'"),
        ("band npz count",
         f"cd {RDIR} && ls data03_v41_band/*.npz 2>/dev/null | wc -l"),
        ("import chain (cpu)",
         f"cd {RDIR} && /root/miniconda3/bin/python -X utf8 -c "
         "\"import sys; sys.path.insert(0,'.'); "
         "from joint_graph_v42 import JointGraphV42; "
         "from train_v42_c2 import set_stage1, load_graph; "
         "print('imports ok')\" 2>&1 | tail -3"),
        ("graph builds on cpu",
         f"cd {RDIR} && /root/miniconda3/bin/python -X utf8 -c "
         "\"import sys; sys.path.insert(0,'.'); "
         "from joint_graph_v42 import JointGraphV42; "
         "g = JointGraphV42(); "
         "print('graph ok, m6 params', sum(p.numel() for p in "
         "g.m6.parameters()))\" 2>&1 | tail -3"),
        ("smoke trainer dry (help)",
         f"cd {RDIR} && /root/miniconda3/bin/python -X utf8 "
         "train_v42_c2.py --help >/dev/null 2>&1 && echo help-ok"),
    ]
    allok = True
    for name, cmd in pre:
        code, out, err = run(ssh, cmd, timeout=300)
        out = (out + err).strip().replace("\n", " | ")
        print(f"[pre] {name}: {out}", flush=True)
        allok &= code == 0 and "No such file" not in out and \
            "Error" not in out and "error" not in out
    sftp.close()
    ssh.close()
    print("[DONE]", "ALL OK" if allok else "CHECK FAILURES ABOVE", flush=True)
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
