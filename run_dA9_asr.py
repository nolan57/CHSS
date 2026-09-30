# -*- coding: utf-8 -*-
"""Transcribe the 3 D-A9 val clips on the cloud box (faster-whisper)."""
import os
import paramiko
import time

HOST, PORT = "connect.bjb2.seetacloud.com", 16346
USER, PW = "root", os.environ["SS_BOX_PW"]
PY = "/root/miniconda3/bin/python"

CMDS = [
    (f"{PY} -m pip install -q faster-whisper -i https://mirrors.cloud.tencent.com/pypi/simple 2>&1 | tail -2", 600),
    (f"""{PY} - <<'EOF'
import json, os
from faster_whisper import WhisperModel
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
clips = ["1986-11_024", "1986-11_026", "1986-11_027"]
base = "/root/autodl-tmp/dss_clips"
model = WhisperModel("large-v3", device="cuda", compute_type="float16")
out = {{}}
for c in clips:
    segs, info = model.transcribe(os.path.join(base, c + ".wav"),
                                  language="zh", task="transcribe",
                                  beam_size=5, temperature=0.0,
                                  vad_filter=False)
    txt = "".join(s.text for s in segs)
    out[c] = {{"text": txt.strip(), "lang": info.language,
              "lang_prob": round(float(info.language_probability or 0), 3)}}
    print(c, "=>", txt.strip(), flush=True)
json.dump(out, open("/root/dA9_val_text.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved /root/dA9_val_text.json")
EOF""", 1200),
]


def run(ssh, cmd, timeout):
    transport = ssh.get_transport()
    chan = transport.open_session()
    chan.settimeout(timeout)
    chan.exec_command(cmd)
    out = b""
    while True:
        if chan.recv_ready():
            out += chan.recv(65536)
        if chan.exit_status_ready():
            if chan.recv_ready():
                out += chan.recv(65536)
            break
        time.sleep(1)
    return out.decode("utf-8", "replace").strip()


def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PW,
                timeout=30, banner_timeout=40)
    for cmd, t in CMDS:
        print("== run ==", flush=True)
        print(run(ssh, cmd, t), flush=True)
    sftp = ssh.open_sftp()
    sftp.get("/root/dA9_val_text.json", "dA9_val_text.json")
    print("downloaded dA9_val_text.json")
    sftp.close()
    ssh.close()


if __name__ == "__main__":
    main()
