import sys
sys.argv = ["eval_phase1.py", "--engine", "v3",
            "--adapter-path", "checkpoints/dss_phase1_v3_final.pth"]
src = open("eval_phase1.py", encoding="utf-8").read()
src = src.replace("_ap.parse_args()", "_ap.parse_known_args()[0]")
exec(compile(src, "eval_phase1.py", "exec"))
