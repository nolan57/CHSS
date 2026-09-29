# -*- coding: utf-8 -*-
"""One-off: diagnose + align numpy on the box, verify torch interop."""
import os
import paramiko

HOST, PORT = "connect.bjb2.seetacloud.com", 23196
USER, PW = "root", os.environ["SS_BOX_PW"]
PY = "/root/miniconda3/bin/python"


def run(ssh, cmd, timeout=900):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    o = out.read().decode("utf-8", "replace")
    e = err.read().decode("utf-8", "replace")
    return out.channel.recv_exit_status(), o, e


ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=30, banner_timeout=30)
rc, o, e = run(ssh, f"{PY} -c 'import numpy; print(\"numpy\", numpy.__version__); "
                    f"import torch; print(\"torch\", torch.__version__)'")
print(o, e)
rc, o, e = run(ssh, f"{PY} -m pip install -q -U numpy 2>&1 | tail -2; "
                    f"{PY} -c 'import numpy, torch; print(\"after:\", numpy.__version__); "
                    f"import numpy as np; "
                    f"x = np.zeros((4, 6), dtype=np.float32); "
                    f"print(\"from_numpy ok:\", torch.from_numpy(x).shape)'")
print(o, e)
ssh.close()
