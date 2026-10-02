# -*- coding: utf-8 -*-
"""upload_r2v3_deps: upload ONLY the C0 (R2-v3) dependency set to the
box (no launch). Use upload_r2v3_full.py for upload + smoke + launch."""
import os

import paramiko

BASE = r"D:\Docs\SS\DSS_project"
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("connect.bjb2.seetacloud.com", port=16346, username="root",
            password=os.environ.get("SS_BOX_PW", "6KYbgLGC/fMq"),
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=120):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode().strip()


run("mkdir -p /root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1")
sftp = ssh.open_sftp()
for f in ("dA9_r2v3_train.py", "dA9_r2v1_train.py"):
    sftp.put(os.path.join(BASE, f), "/root/l4v6/" + f)
    print("put", f)
sftp.put(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
         "/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz")
print("put dA9_vowel_geo_lib.npz")
vt = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
n = 0
for f in os.listdir(vt):
    if f.endswith(".npz"):
        sftp.put(os.path.join(vt, f),
                 "/root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1/"
                 + f)
        n += 1
print("put voweltrack:", n)
sftp.close()
print(run("ls /root/l4v6/dA9_r2v3_train.py /root/l4v6/dA9_r2v1_train.py "
          "/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz; "
          "ls /root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1 "
          "| wc -l"))
ssh.close()
