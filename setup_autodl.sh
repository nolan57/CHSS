#!/usr/bin/env bash
# AutoDL image-build + pre-flight script (M6.0-B).
# Run this ONCE on a cheap AutoDL instance to build the custom image, and on
# every training instance as the pre-flight gate.
#
# AutoDL notes:
#   - base image at instance creation: "PyTorch 2.x / Python 3.10 / CUDA 12.x"
#     (the ONLY extra dependency this repo adds is scipy — installed here)
#   - system disk (/root/...)     -> captured when you SAVE the image
#   - data disk  (/root/autodl-tmp) -> NOT in the image; holds code + data
#   - /root/autodl-nas            -> 网盘 (cross-instance file storage, same region)
#
# Usage:  bash setup_autodl.sh
set -e
cd "$(dirname "$0")"

echo "[1/4] torch/CUDA check"
python - <<'EOF'
import torch
assert torch.cuda.is_available(), "CUDA not available — wrong image or 无卡模式"
print("torch", torch.__version__, "| cuda", torch.version.cuda,
      "|", torch.cuda.get_device_name(0))
EOF

echo "[2/4] installing the only extra dependency (scipy) + pinning numpy"
pip install -q scipy "numpy>=1.24,<2.0"

echo "[3/4] repo smoke — train_m6b.py --smoke (8 pairs / 20 steps)"
python train_m6b.py --smoke --out-prefix m6b_smoke

echo "[4/4] data pre-flight (counts + frozen-Zbio hash)"
python - <<'EOF'
import glob, hashlib
oc = len(glob.glob("data_pipeline/data02_out/real/*.wav"))
ocd = len(glob.glob("data_pipeline/data02_out/dss/*.wav"))
osr = len(glob.glob("data_pipeline/data02_out_opensinger/real/*.wav"))
osd = len(glob.glob("data_pipeline/data02_out_opensinger/dss/*.wav"))
print(f"pairs: opencpop {oc}/{ocd}  opensinger {osr}/{osd}")
assert (oc, ocd, osr, osd) == (3240, 3240, 42352, 42352), \
    f"PAIR COUNT MISMATCH — data bundle incomplete"
h = hashlib.sha256(open("checkpoints/bio_latent_final.pth", "rb").read()).hexdigest()[:16]
assert h == "7fbbc64d3ae38b54", "FROZEN ZBIO MISMATCH (must be v1.1)"
print("ALL PRE-FLIGHT CHECKS OK — image/data ready for M6.0-B")
EOF
