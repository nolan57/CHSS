"""AutoDL parallel chunked uploader — V4.1-B1 data bundle (54.4 GB).

Single-stream SFTP measures 0.9 MB/s to AutoDL (per-connection windowing
limit); N parallel exec-cat streams scale ~linearly (4→3.8, 12→6.6 MB/s
measured). This driver uploads the data bundle as N remote part-files with
per-part resume, then concatenates remotely and verifies SHA-256 against
the local file BEFORE extraction and pre-flight.

SECURITY: credentials from environment variables only. Never committed.
Reset the instance password after the run.

Usage:
  export AUTODL_HOST=connect.bjb2.seetacloud.com
  export AUTODL_PORT=41630
  export AUTODL_PASS='...'
  python upload_autodl_parallel.py                # upload+concat+verify+extract+preflight
  python upload_autodl_parallel.py --upload-only  # parts only (resume later)
  python upload_autodl_parallel.py --finalize     # concat+verify only (after parts complete)
"""
import hashlib
import os
import sys
import threading
import time

import paramiko

HOST = os.environ.get("AUTODL_HOST", "connect.bjb2.seetacloud.com")
PORT = int(os.environ.get("AUTODL_PORT", "41630"))
PASS = os.environ["AUTODL_PASS"]
REMOTE_DIR = os.environ.get("AUTODL_REMOTE", "/root/autodl-tmp")
REMOTE_PY = os.environ.get("AUTODL_PY", "/root/miniconda3/bin/python")
N_STREAMS = int(os.environ.get("AUTODL_STREAMS", "12"))

LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "v41b1_bundle_data.tar.gz")
# scheme fingerprint in the dir name: if boundaries ever change between runs,
# stale parts from the old scheme cannot silently corrupt the concat
PARTS_DIR = os.environ.get(
    "AUTODL_PARTS_DIR",
    f"{REMOTE_DIR}/v41b1_parts_{{scheme}}")  # {scheme} filled after lsize known
FINAL = f"{REMOTE_DIR}/v41b1_bundle_data.tar.gz"
LOCAL_SHA256 = "3dbdf5309e0dd79b8bc8ac6b18cf46cdd385257b47a4fc5876756b0db866cd26"

SENT = {}
LOCK = threading.Lock()
STOP = False


def connect(retries=5):
    for a in range(retries):
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(HOST, port=PORT, username="root", password=PASS,
                        timeout=60, banner_timeout=60)
            return ssh
        except Exception:
            if a == retries - 1:
                raise
            time.sleep(2 * (a + 1))


def run(ssh, cmd, timeout=None):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    o = out.read().decode("utf-8", "ignore")
    e = err.read().decode("utf-8", "ignore")
    return out.channel.recv_exit_status(), o, e


def part_done(ssh, path, expect):
    _, out, _ = run(ssh, f"stat -c %s '{path}' 2>/dev/null || echo -1")
    try:
        return int(out.strip())
    except ValueError:
        return -1


def local_slice_sha256(path, a, b):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(a)
        left = b - a
        for chunk in iter(lambda: f.read(min(1 << 22, left)), b""):
            h.update(chunk)
            left -= len(chunk)
    return h.hexdigest()


def main():
    upload_only = "--upload-only" in sys.argv
    finalize_only = "--finalize" in sys.argv
    repair = "--repair" in sys.argv
    lsize = os.path.getsize(LOCAL)
    n_parts = N_STREAMS
    chunk = (lsize + n_parts - 1) // n_parts
    parts_dir = PARTS_DIR.format(scheme=f"n{n_parts}_c{chunk}_l{lsize}")
    bounds = [(k * chunk, min((k + 1) * chunk, lsize)) for k in range(n_parts)]

    ssh = connect()
    run(ssh, f"mkdir -p {parts_dir}")
    run(ssh, f"rm -f {FINAL} {REMOTE_DIR}/s2test_part* "
             f"{REMOTE_DIR}/v41b1_bundle_data.tar.gz.partial")

    # per-part worker: connect, resume-append its own part file
    # (repair_target=True: discard the corrupt part and re-send from scratch)
    def worker(k, repair_target=False):
        a, b = bounds[k]
        slice_len = b - a
        if slice_len <= 0:
            return
        part = f"{parts_dir}/part_{k:03d}"
        try:
            wssh = connect()
            rsize = part_done(wssh, part, slice_len)
            if rsize >= slice_len:
                with LOCK:
                    SENT[k] = slice_len
                wssh.close()
                return
            if repair_target:
                run(wssh, f"rm -f '{part}'")
                rsize = 0
            cmd = f"cat > '{part}'" if rsize == 0 else f"cat >> '{part}'"
            stdin, _, _ = wssh.exec_command(cmd, timeout=None)
            with open(LOCAL, "rb") as f:
                f.seek(a + rsize)
                left = slice_len - rsize
                while left > 0 and not STOP:
                    buf = f.read(min(1 << 22, left))
                    if not buf:
                        break
                    stdin.write(buf)
                    left -= len(buf)
                    with LOCK:
                        SENT[k] = slice_len - left
            stdin.channel.shutdown_write()
            stdin.channel.recv_exit_status()
            wssh.close()
        except Exception as e:
            print(f"[part {k}] ERROR {e!r}", flush=True)

    if not finalize_only and not repair:
        t0 = time.time()
        ths = [threading.Thread(target=worker, args=(k,))
               for k in range(n_parts)]
        for t in ths:
            t.start()
        while any(t.is_alive() for t in ths):
            time.sleep(20)
            with LOCK:
                tot = sum(SENT.values()) / 1e9
            rate = 0.0
            print(f"\r  parts {tot:6.2f}/{lsize/1e9:.2f} GB "
                  f"({100*tot/(lsize/1e9):.1f}%)", end="", flush=True)
            if STOP:
                break
        for t in ths:
            t.join()
        wall = time.time() - t0
        with LOCK:
            tot = sum(SENT.values()) / 1e9
        print(f"\n[upload] {tot:.2f} GB in {wall/60:.0f} min "
              f"({tot*1000/max(wall,1):.1f} MB/s aggregate)")

    if repair:
        # ---- verify every part (size + slice sha256); re-upload mismatches;
        # loop up to 3 rounds. Concat only after ALL parts verify. ----
        for round_no in range(1, 4):
            bad = []
            print(f"[repair round {round_no}] verifying {n_parts} parts "
                  f"(size + slice sha256) ...", flush=True)
            for k, (a, b) in enumerate(bounds):
                part = f"{parts_dir}/part_{k:03d}"
                rsize = part_done(ssh, part, b - a)
                if rsize != b - a:
                    bad.append(k)
                    print(f"  part_{k:03d}: SIZE {rsize} != {b-a}", flush=True)
                    continue
                rsha = ""
                for att in range(3):
                    try:
                        _, out, _ = run(ssh, f"sha256sum '{part}'",
                                        timeout=3600)
                        rsha = out.split()[0] if out.strip() else ""
                        break
                    except Exception as e:
                        print(f"  part_{k:03d}: sha read retry {att+1} ({e!r})",
                              flush=True)
                        time.sleep(10)
                lsha = local_slice_sha256(LOCAL, a, b)
                if rsha != lsha:
                    bad.append(k)
                    print(f"  part_{k:03d}: SHA mismatch", flush=True)
            if not bad:
                break
            print(f"[repair round {round_no}] re-uploading parts: {bad}",
                  flush=True)
            ths = [threading.Thread(target=worker, args=(k, True))
                   for k in bad]
            for t in ths:
                t.start()
            for t in ths:
                t.join()
        if bad:
            sys.exit(f"parts still failing after {round_no} repair rounds: {bad}")
        print("[repair] all parts verified — safe to concat")
        finalize_only = True

    if not upload_only:
        # ---- finalize: remote concat + sha256 verify ----
        print("[concat] building final tarball from parts ...", flush=True)
    part_files = " ".join(f"'{parts_dir}/part_{k:03d}'" for k in range(n_parts))
    code, _, err = run(ssh, f"cat {part_files} > '{FINAL}' && "
                            f"stat -c %s '{FINAL}'", timeout=3600)
    if code:
        sys.exit(f"concat failed: {err}")
    print("[verify] remote sha256 (few minutes on 54 GB) ...", flush=True)
    code, out, err = run(ssh, f"sha256sum '{FINAL}'", timeout=3600)
    remote_sha = out.split()[0] if out.strip() else ""
    if remote_sha != LOCAL_SHA256:
        sys.exit(f"SHA256 MISMATCH!\nremote {remote_sha}\nlocal  {LOCAL_SHA256}")
    print(f"[verify] sha256 OK: {remote_sha[:16]}…")
    run(ssh, f"rm -rf {parts_dir}")

    if finalize_only:
        return

    # ---- extract + pre-flight ----
    print("[extract] code ...", flush=True)
    run(ssh, f"mkdir -p {REMOTE_DIR}/DSS_project && cd {REMOTE_DIR} && "
             f"tar -xzf v41b1_bundle_code.tar.gz -C DSS_project", timeout=600)
    print("[extract] data (10-25 min) ...", flush=True)
    code, _, err = run(ssh, f"cd {REMOTE_DIR} && "
                            f"tar -xzf v41b1_bundle_data.tar.gz -C DSS_project",
                       timeout=7200)
    if code:
        sys.exit(f"data extraction failed: {err[-800:]}")
    print("[pre-flight] ...", flush=True)
    pf = ("cd /root/autodl-tmp/DSS_project && " + REMOTE_PY +
          """ - <<'PYEOF'
import glob, hashlib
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
    code, out, err = run(ssh, pf, timeout=1800)
    print(out)
    if code:
        sys.exit(f"pre-flight failed: {err[-800:]}")
    print("ALL DONE — instance ready for the training session (runbook §5)")


if __name__ == "__main__":
    if "AUTODL_PASS" not in os.environ:
        sys.exit("set AUTODL_PASS (and optionally AUTODL_HOST/PORT) first")
    import os as _os2
    main()
