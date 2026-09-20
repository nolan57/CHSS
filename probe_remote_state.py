"""Probe both AutoDL instances (bjb1 primary, bjb2 ferry source) with short
timeouts; report reachability + base-setup state. Read-only."""
import socket
import sys
import paramiko

HOSTS = [
    ("bjb1", "connect.bjb1.seetacloud.com", 10669, "root", "4rrffKWTrwMV"),
    ("bjb2", "connect.bjb2.seetacloud.com", 41630, "root", "Xjy/PsQOJa+/"),
]
PY = "/root/miniconda3/bin/python"


def probe(tag, host, port, user, pw):
    try:
        cli = paramiko.SSHClient()
        cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        cli.connect(host, port=port, username=user, password=pw,
                    timeout=12, banner_timeout=12, auth_timeout=12)
        _, out, _ = cli.exec_command(
            "hostname; uptime | sed 's/.*up/up/'; df -h /root/autodl-tmp "
            "/ 2>/dev/null | tail -2; ls /root/autodl-tmp/DSS_project 2>/dev/null "
            "| head -5; echo ---FS---; ls /root/autodl-fs 2>/dev/null | head -8",
            timeout=25)
        txt = out.read().decode("utf-8", "replace")
        cli.close()
        return tag, "REACHABLE", txt.strip()
    except Exception as e:
        return tag, "UNREACHABLE", f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    for args in HOSTS:
        tag, st, info = probe(*args)
        print(f"[{tag}] {st}")
        for ln in info.splitlines()[:14]:
            print("   ", ln)
        print()
