"""M6.0-06 monitoring: track OpenSinger processing and AVID batch-2 progress."""
import os
import json
import time

BASE = "D:/Docs/SS/DSS_project/data_pipeline"


def check_opensinger():
    """Check OpenSinger processing progress."""
    out_dir = os.path.join(BASE, "data02_out_opensinger")
    manifest_dir = os.path.join(out_dir, "manifests")
    manifest_path = os.path.join(manifest_dir, "batch_opensinger_full.json")
    
    print("=" * 60)
    print("OpenSinger Processing Status")
    print("=" * 60)
    
    if os.path.exists(manifest_path):
        with open(manifest_path, 'r') as f:
            m = json.load(f)
        print(f"Status: COMPLETE")
        print(f"  Total: {m.get('total_found', '?')}")
        print(f"  Processed: {m.get('processed', '?')}")
        print(f"  Errors: {m.get('errors', '?')}")
        print(f"  Duration: {m.get('duration_s', 0) / 3600:.1f} hours")
        return True
    
    # Count current outputs
    real_dir = os.path.join(out_dir, "real")
    dss_dir = os.path.join(out_dir, "dss")
    ann_dir = os.path.join(out_dir, "ann")
    
    if os.path.exists(real_dir):
        n_real = len(os.listdir(real_dir))
        n_dss = len(os.listdir(dss_dir)) if os.path.exists(dss_dir) else 0
        n_ann = len(os.listdir(ann_dir)) if os.path.exists(ann_dir) else 0
        pct = n_real / 43075 * 100
        eta = (43075 - n_real) / 3.0 / 3600  # estimate 3 it/s
        print(f"Status: IN PROGRESS")
        print(f"  Real: {n_real}/43075 ({pct:.1f}%)")
        print(f"  DSS:  {n_dss}/43075")
        print(f"  Annotations: {n_ann}/43075")
        print(f"  ETA: ~{eta:.1f} hours")
        
        # Estimate file sizes
        import glob
        wavs = glob.glob(os.path.join(real_dir, "*.wav"))
        if wavs:
            total_size = sum(os.path.getsize(w) for w in wavs)
            est_total = total_size / pct * 100 if pct > 0 else 0
            print(f"  Current size: {total_size/1e9:.2f} GB")
            print(f"  Est total size: {est_total/1e9:.2f} GB")
    else:
        print("Status: NOT STARTED")
    print()
    return False


def check_avid_batch2():
    """Check AVID batch-2 download progress."""
    print("=" * 60)
    print("AVID Batch-2 Download Status")
    print("=" * 60)
    
    # Check log file
    log_path = os.path.join(BASE, "avid_batch2_run.log")
    if os.path.exists(log_path):
        with open(log_path, 'r') as f:
            log = f.read()
        if log.strip():
            print(log.strip())
        else:
            print("Log file empty (download may be in progress)")
    else:
        print("No log file yet")
    
    # Check current files
    target_speakers = ["9", "20", "23", "24", "25", "26", "29", "31", "33"]
    done = []
    for spk in target_speakers:
        # Look for any AVID file starting with this speaker
        for f in os.listdir(BASE):
            if f.startswith(f"avid_Spk{spk}_"):
                size_mb = os.path.getsize(os.path.join(BASE, f)) / 1e6
                done.append((spk, size_mb))
                break
    
    print(f"\nDownloaded speakers: {len(done)}/{len(target_speakers)}")
    for spk, size_mb in done:
        print(f"  Spk{spk}: {size_mb:.1f} MB")
    
    missing = [s for s in target_speakers if s not in [x[0] for x in done]]
    if missing:
        print(f"  Missing: {missing}")
    print()


def main():
    opensinger_done = check_opensinger()
    check_avid_batch2()
    
    if not opensinger_done:
        print("=" * 60)
        print("OpenSinger still processing. Run again to update.")
        print("=" * 60)


if __name__ == "__main__":
    main()
