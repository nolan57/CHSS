# -*- coding: utf-8 -*-
"""Inspect DSS_project on the GPU box for B5 L2 RTF assets."""
import os
import paramiko

HOST, PORT, USER, PW = ("connect.bjb2.seetacloud.com", 16346, "root",
                        os.environ["SS_BOX_PW"])

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PW,
            timeout=25, banner_timeout=40,
            look_for_keys=False, allow_agent=False)


def run(c, t=90):
    _, o, e = ssh.exec_command(c, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()


cmds = [
    "ls /root/autodl-tmp/DSS_project | head -80",
    "ls /root/autodl-tmp/DSS_project/*.py 2>/dev/null | rg -i 'm6|flow|rtf|v41|verify' | head -40",
    "ls /root/autodl-tmp/DSS_project/checkpoints 2>/dev/null | head -30",
    "ls /root/autodl-tmp/DSS_project/cpp/*.onnx 2>/dev/null; ls /root/autodl-tmp/DSS_project/cpp 2>/dev/null | head -20",
    "du -sh /root/autodl-tmp/DSS_project 2>/dev/null",
    "ls /root/l4v6/*.py 2>/dev/null | rg -i 'm6|flow|rtf|bench' | head",
    "/root/miniconda3/bin/python -c 'import torch; print(torch.cuda.get_device_capability(0))'",
]
for c in cmds:
    o, e = run(c)
    print("===", c[:110])
    print(o if o else "(empty)")
    if e:
        print("ERR", e[:300])
ssh.close()
