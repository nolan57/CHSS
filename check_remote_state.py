"""One-off remote extraction-state verification (V4.1-B1 pre-training).

Usage: AUTODL_PASS='...' python check_remote_state.py
"""
import os
import time

import paramiko

EXPECT = {
    "npz_band": 41610,
    "oc_real": 3240,
    "os_real": 42356,
    "os_dss": 38643,
    "oc_dss": 2967,
}


def main():
    pwd = os.environ["AUTODL_PASS"]
    for att in range(3):
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect("connect.bjb2.seetacloud.com", port=41630,
                        username="root", password=pwd, timeout=60)
            _, out, _ = ssh.exec_command(
                "P=/root/autodl-tmp/DSS_project/data_pipeline; "
                "find $P/data03_v41_band -name '*.npz' | wc -l; "
                "ls $P/data02_out/real/*.wav 2>/dev/null | wc -l; "
                "ls $P/data02_out_opensinger/real/*.wav 2>/dev/null | wc -l; "
                "ls $P/data03_v40_out/opensinger/dss/*.wav 2>/dev/null | wc -l; "
                "ls $P/data03_v40_out/opencpop/dss/*.wav 2>/dev/null | wc -l; "
                "stat -c %s /root/autodl-tmp/DSS_project/checkpoints/"
                "bio_latent_final.pth 2>/dev/null || echo missing",
                timeout=300)
            print(out.read().decode())
            ssh.close()
            return
        except Exception as e:
            print("retry:", repr(e)[:120])
            time.sleep(45)


if __name__ == "__main__":
    main()
