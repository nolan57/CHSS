#!/usr/bin/env bash
# B5: install ORT GPU for CUDA 12 and run L2 RTF bench.
set -e
export LD_LIBRARY_PATH=/root/miniconda3/lib/python3.12/site-packages/nvidia/cublas/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cudnn/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_runtime/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cuda_nvrtc/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cufft/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/curand/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cusolver/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/cusparse/lib:/root/miniconda3/lib/python3.12/site-packages/nvidia/nccl/lib:${LD_LIBRARY_PATH}

echo "=== install onnxruntime-gpu==1.20.0 ==="
/root/miniconda3/bin/pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple "onnxruntime-gpu==1.20.0"

echo "=== providers ==="
/root/miniconda3/bin/python -c "import onnxruntime as ort; print(ort.__version__, ort.get_available_providers())"

echo "=== bench ==="
cd /root/b5_gpu
/root/miniconda3/bin/python -X utf8 b5_gpu_rtf_bench.py --dir /root/b5_gpu --provider cuda --out b5_gpu_rtf_out.json

echo "=== result ==="
cat /root/b5_gpu/b5_gpu_rtf_out.json
