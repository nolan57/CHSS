# -*- coding: utf-8 -*-
import os, re
base = "listen_rq_compare"
for name in ["g1c_followup.html", "g1c_abx.html", "index.html"]:
    path = os.path.join(base, name)
    if not os.path.exists(path):
        print(name, "MISSING")
        continue
    html = open(path, encoding="utf-8").read()
    srcs = re.findall(r'src="([^"]+)"', html) + re.findall(r"src='([^']+)'", html)
    print("==", name, "srcs", len(srcs))
    for s in srcs:
        ok = os.path.exists(os.path.join(base, s))
        print(("OK  " if ok else "MISS"), s)
