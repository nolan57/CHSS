"""AutoDL upload + remote-extraction driver (M6.0-B successor: V4.1-B1).

Uploads the two V4.1-B1 bundles to an AutoDL instance over SFTP (password
auth), verifies SHA-256 remotely, extracts, and runs the runbook §4
pre-flight — all in one command.

SECURITY: credentials are read from ENVIRONMENT VARIABLES only. Never put
them in this file or any tracked file. Reset the instance password in the
AutoDL console after the upload completes.

Usage (Git Bash / PowerShell):
  export AUTODL_HOST=connect.westb.seetacloud.com   # from the SSH instruction
  export AUTODL_PORT=12345
  export AUTODL_PASS='xxxxxxxx'
  python upload_autodl.py                # upload + verify + extract + pre-flight
  python upload_autodl.py --upload-only  # skip extraction/pre-flight
  python upload_autodl.py --extract-only # extraction + pre-flight only

Notes:
  - Resume: if a bundle upload is interrupted, re-running the same command
    resumes from the remote byte offset (SFTP append) instead of restarting.
  - Remote target: /root/autodl-tmp/ (AutoDL data disk — 50/100 GB; the
    system-disk image does NOT capture it, by design).
  - Disk need on the instance: ~55 GB (bundles) + ~52 GB extracted = keep
    the tarballs until extraction + remote sha256 both pass, then delete
    them remotely to free space.
"""
import hashlib
import os
import sys
import time

import paramiko

LOCAL = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(LOCAL)
FILES = [
    (os.path.join(PARENT, "v41b1_bundle_code.tar.gz"),
     "v41b1_bundle_code.tar.gz"),
    (os.path.join(PARENT, "v41b1_bundle_data.tar.gz"),
     "v41b1_bundle_data.tar.gz"),
    (os.path.join(PARENT, "v41b1_bundles.sha256"),
     "v41b1_bundles.sha256"),
]
REMOTE_DIR = os.environ.get("AUTODL_REMOTE", "/root/autodl-tmp")
# non-interactive ssh shells do not source the conda profile — full path needed
REMOTE_PY = os.environ.get("AUTODL_PY", "python")
PREFLIGHT = ("cd /root/autodl-tmp/DSS_project && " + os.environ.get("AUTODL_PY", "python")
             + """ - <<'PYEOF'
import glob, hashlib, os
npz = glob.glob("data_pipeline/data03_v41_band/**/*.npz", recursive=True)
print(f"npz count: {len(npz)}")
assert len(npz) >= 41600, f"npz count too low: {len(npz)}"
for mode, ndir, vdir in (("opencpop", "data_pipeline/data02_out/real",
                          "data_pipeline/data03_v40_out/opencpop/dss"),
                         ("opensinger", "data_pipeline/data02_out_opensinger/real",
                          "data_pipeline/data03_v40_out/opensinger/dss")):
    real = set(os.path.basename(p)[:-4] for p in glob.glob(f"{ndir}/*.wav"))
    dss = set(os.path.basename(p)[:-4] for p in glob.glob(f"{vdir}/*.wav"))
    npzs = set(os.path.basename(p)[:-4] for p in
               glob.glob(f"data_pipeline/data03_v41_band/{mode}/band/*.npz"))
    print(f"{mode}: real={len(real)} dss={len(dss)} npz={len(npzs)}")
    assert dss == npzs, f"DSS/NPZ UID MISMATCH {mode}"
    assert dss <= real, f"dss not subset of real {mode}"
h = hashlib.sha256(open("checkpoints/bio_latent_final.pth", "rb").read()).hexdigest()[:16]
print(f"Zbio ckpt sha256_16: {h}")
assert h == "7fbbc64d3ae38b54", "FROZEN ZBIO MISMATCH"
print("REMOTE PRE-FLIGHT OK")
PYEOF""")


def sha256_local(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def sftp_size(sftp, path):
    try:
        return sftp.stat(path).st_size
    except FileNotFoundError:
        return -1


def upload_with_resume(sftp, local_path, remote_path):
    lsize = os.path.getsize(local_path)
    rsize = sftp_size(sftp, remote_path)
    if rsize == lsize:
        print(f"  [skip] {remote_path} already complete ({lsize/1e9:.2f} GB)")
        return
    mode = "ab" if 0 < rsize < lsize else "wb"
    start = rsize if mode == "ab" else 0
    if mode == "wb":
        print(f"  [upld] {remote_path} ({lsize/1e9:.2f} GB)")
    else:
        print(f"  [resume] {remote_path} from offset {start/1e9:.2f} GB")
    t0 = time.time()
    with open(local_path, "rb") as lf:
        lf.seek(start)
        with sftp.open(remote_path, mode) as rf:
            rf.set_pipelined(True)
            sent = start
            while True:
                chunk = lf.read(1 << 24)          # 16 MB
                if not chunk:
                    break
                rf.write(chunk)
                sent += len(chunk)
                rate = (sent - start) / max(time.time() - t0, 1) / 1e6
                print(f"\r    {sent/1e9:6.2f}/{lsize/1e9:.2f} GB  "
                      f"{rate:6.1f} MB/s", end="", flush=True)
    print()
    if sftp_size(sftp, remote_path) != lsize:
        raise IOError(f"size mismatch after upload: {remote_path}")


def run(ssh, cmd, timeout=None):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "ignore")
    err = stderr.read().decode("utf-8", "ignore")
    code = stdout.channel.recv_exit_status()
    return code, out, err


def main():
    upload = "--extract-only" not in sys.argv
    extract = "--upload-only" not in sys.argv
    host = os.environ.get("AUTODL_HOST")
    port = int(os.environ.get("AUTODL_PORT", "22"))
    pwd = os.environ.get("AUTODL_PASS")
    if not (host and pwd):
        sys.exit("set AUTODL_HOST / AUTODL_PORT / AUTODL_PASS first")

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f"[conn] {host}:{port} ...")
    ssh.connect(host, port=port, username="root", password=pwd,
                timeout=60, banner_timeout=60)
    sftp = ssh.open_sftp()

    if upload:
        code, out, _ = run(ssh, f"df -h {REMOTE_DIR} | tail -1")
        print(f"[disk] {out.strip()}")
        for local_path, remote_name in FILES:
            upload_with_resume(sftp, local_path,
                               f"{REMOTE_DIR}/{remote_name}")
        print("[verify] remote sha256sum (may take a few minutes on 54 GB)")
        code, out, err = run(ssh,
                             f"cd {REMOTE_DIR} && sha256sum "
                             f"v41b1_bundle_code.tar.gz v41b1_bundle_data.tar.gz",
                             timeout=1800)
        print(out)
        local = {os.path.basename(p): sha256_local(p)
                 for p, _ in FILES[:2]}
        for line in out.strip().splitlines():
            h, name = line.split()
            if name in local:
                assert h == local[name], f"SHA MISMATCH {name}"
        print("[verify] both bundles match local sha256")

    if extract:
        print("[extract] code bundle -> /root/autodl-tmp/DSS_project/ ...")
        code, out, err = run(ssh, f"mkdir -p {REMOTE_DIR}/DSS_project && "
                                  f"cd {REMOTE_DIR} && "
                                  f"tar -xzf v41b1_bundle_code.tar.gz "
                                  f"-C DSS_project", timeout=600)
        if code:
            sys.exit(f"code extraction failed:\n{err}")
        print("[extract] data bundle (10-25 min on cloud CPU) ...")
        code, out, err = run(ssh, f"cd {REMOTE_DIR} && "
                                  f"tar -xzf v41b1_bundle_data.tar.gz "
                                  f"-C DSS_project", timeout=7200)
        if code:
            sys.exit(f"data extraction failed:\n{err}")
        print("[extract] done")
        code, out, err = run(ssh, PREFLIGHT, timeout=1800)
        print(out)
        if err.strip():
            print("[stderr]", err[-500:])
        if code:
            sys.exit(f"pre-flight failed (code {code})")

    sftp.close()
    ssh.close()
    print("ALL DONE — instance ready for the training session (runbook §5)")


if __name__ == "__main__":
    main()
