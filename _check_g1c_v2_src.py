# -*- coding: utf-8 -*-
import os, re, wave
html = open("rq_gt_pair/g1c_v2.html", encoding="utf-8").read()
srcs = re.findall(r'src="([^"]+)"', html)
print("n", len(srcs))
for s in srcs:
    p = os.path.join("rq_gt_pair", s)
    if not os.path.exists(p):
        print("MISS", s)
        continue
    w = wave.open(p, "rb")
    print("OK", s, w.getframerate(), w.getnframes())
