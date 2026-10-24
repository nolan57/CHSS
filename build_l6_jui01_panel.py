# -*- coding: utf-8 -*-
"""build_l6_jui01_panel — N>=5 panel deployment for L6-JUI-01 (base + wave2).

Panel DR amendment (2026-10-24): per-listener presentation orders from the
CURRENT packages (stimuli byte-identical; fresh seed = base seed + listener
index); keys separated per listener dir; hard-block export; leak check;
ATTESTED provenance (listener id + ts required). 001's own completed sessions
count as listener_001 (already ATTESTED and scored under Ruling (i)).
"""
import json
import os
import shutil

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
PANEL = os.path.join(GT, "l6_jui01_panel")
PKG = {
    "base": {
        "dir": os.path.join(GT, "l6_jui01"),
        "sheet": "g1c_l6_jui01.html",
        "keys": os.path.join(GT, "l6_jui01_keys", "l6_jui01_keys.json"),
        "seed": 20261006 + 600000,
        "n": 21,
    },
    "wave2": {
        "dir": os.path.join(GT, "l6_jui01_wave2"),
        "sheet": "g1c_l6_jui01_wave2.html",
        "keys": os.path.join(GT, "l6_jui01_wave2_keys", "l6_jui01_wave2_keys.json"),
        "seed": 20261024 + 700000,
        "n": 24,
    },
}
LISTENERS = ["002", "003", "004", "005"]


def relist(pkg, listener_idx, out_dir, keys_out):
    """Re-order a package's trials with a per-listener seed; rewrite sheet +
    keys. Stimuli untouched (byte-identical references)."""
    import re
    import numpy as np
    keys = json.load(open(pkg["keys"], encoding="utf-8"))
    trials = keys["trials"]
    rng = np.random.default_rng(pkg["seed"] + listener_idx)
    order = rng.permutation(len(trials))
    new_trials = [trials[i] | {"trial_index": j} for j, i in enumerate(order)]
    keys_panel = dict(keys)
    keys_panel["trials"] = new_trials
    keys_panel["panel_listener_index"] = listener_idx
    keys_panel["panel_source_seed"] = pkg["seed"]
    os.makedirs(keys_out, exist_ok=True)
    with open(os.path.join(keys_out, os.path.basename(pkg["keys"])), "w",
              encoding="utf-8") as f:
        json.dump(keys_panel, f, ensure_ascii=False, indent=1)

    # rewrite the sheet with the new trial order (audio srcs follow trials)
    html = open(os.path.join(pkg["dir"], pkg["sheet"]), encoding="utf-8").read()
    blocks = re.findall(r"<div class='trial'.*?</div></div>", html, re.S)
    if len(blocks) != len(trials):
        raise SystemExit(f"{pkg['sheet']}: {len(blocks)} blocks != {len(trials)} trials")
    reordered = [blocks[i] for i in order]
    # renumber the visible ids and radio names to the new positions
    fixed = []
    for j, b in enumerate(reordered):
        b = re.sub(r"<b>t\d+</b>", f"<b>t{j + 1:02d}</b>", b)
        b = re.sub(r"name='q\d+'", f"name='q{j}'", b)
        fixed.append(b)
    head, _sep, _tail = html.partition("<div class='trial'")
    new_html = head + "".join(fixed)
    # strip the old script tail after the last trial block, re-append the rest
    tail_re = re.search(r"(</div>\s*<p><label>Your name)", html)
    if tail_re:
        tail = html[tail_re.start() + len("</div>"):]
        new_html = head + "".join(fixed) + tail
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, pkg["sheet"]), "w", encoding="utf-8") as f:
        f.write(new_html)
    # audio: copy ALL wavs referenced by the package (byte-identical)
    for t in trials:
        src = os.path.join(pkg["dir"], t["wav"])
        dst = os.path.join(out_dir, t["wav"])
        if os.path.exists(src) and not os.path.exists(dst):
            shutil.copy2(src, dst)


def main():
    for idx, lid in enumerate(LISTENERS, start=2):
        ldir = os.path.join(PANEL, f"listener_{lid}")
        for name, pkg in PKG.items():
            relist(pkg, idx, os.path.join(ldir, name),
                   os.path.join(ldir, f"{name}_keys"))
            print(f"listener_{lid} {name}: {pkg['n']} trials re-ordered (seed +{idx})")
    # distribution README
    readme = """# L6-JUI-01 N>=5 Panel — distribution instructions

1. Serve: `python -X utf8 -m http.server 8783 --directory rq_gt_pair` (from DSS_project).
2. Each listener opens BOTH sheets (base first, then wave2), ~15 min total:
   - http://127.0.0.1:8783/l6_jui01_panel/listener_00X/base/g1c_l6_jui01.html
   - http://127.0.0.1:8783/l6_jui01_panel/listener_00X/wave2/g1c_l6_jui01_wave2.html
3. Listener id REQUIRED in the sheet (their number, e.g. 002); export answers —
   the file lands in their downloads; place it in the same listener directory.
4. Scoring: python -X utf8 score_l6_jui01_panel.py  (validity: catch >=4/6 per
   listener per session with the Ruling-(i) coherence note; formal verdict at N>=5).
Listener 001 = the principal's completed sessions (already ATTESTED).
"""
    with open(os.path.join(PANEL, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)
    print("panel README written")


if __name__ == "__main__":
    main()
