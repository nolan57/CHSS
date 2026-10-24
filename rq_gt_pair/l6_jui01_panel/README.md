# L6-JUI-01 N>=5 Panel — distribution instructions

1. Serve: `python -X utf8 -m http.server 8783 --directory rq_gt_pair` (from DSS_project).
2. Each listener opens BOTH sheets (base first, then wave2), ~15 min total:
   - http://127.0.0.1:8783/l6_jui01_panel/listener_00X/base/g1c_l6_jui01.html
   - http://127.0.0.1:8783/l6_jui01_panel/listener_00X/wave2/g1c_l6_jui01_wave2.html
3. Listener id REQUIRED in the sheet (their number, e.g. 002); export answers —
   the file lands in their downloads; place it in the same listener directory.
4. Scoring: python -X utf8 score_l6_jui01_panel.py  (validity: catch >=4/6 per
   listener per session with the Ruling-(i) coherence note; formal verdict at N>=5).
Listener 001 = the principal's completed sessions (already ATTESTED).
