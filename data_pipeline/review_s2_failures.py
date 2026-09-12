"""Generate an interactive HTML review report for S2 alignment audit failures.

Card-based layout, grouped by gate type, with OK/NG radio buttons and
export functionality.

Outputs: data_pipeline/s2_failure_review.html
"""
import json, os, base64, io, random, html as html_mod
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
SR = 16000
N_PER_GATE = 30

GATE_LABELS = {
    "g_onset": "onset >= 50ms",
    "g_f0_cents": "f0 err >= 50 cents",
    "g_f0_r": "f0 contour r <= 0.85",
    "g_voicing": "voiced Jaccard <= 0.6",
}

GATE_ORDER = ["g_onset", "g_f0_cents", "g_voicing", "g_f0_r", "multi", "ref"]

GATE_COLORS = {
    "g_onset": "#f59e0b",
    "g_f0_cents": "#8b5cf6",
    "g_voicing": "#10b981",
    "g_f0_r": "#ef4444",
    "multi": "#6366f1",
    "ref": "#16a34a",
}

GATE_TITLES = {
    "g_onset": "Onset Offset (>= 50ms)",
    "g_f0_cents": "F0 Error (>= 50 cents)",
    "g_voicing": "Voiced Jaccard (<= 0.6)",
    "g_f0_r": "F0 Contour Correlation (<= 0.85)",
    "multi": "Multi-Gate Failure",
    "ref": "Reference (PASS)",
}


def load_mono(path):
    sr, d = wavfile.read(path)
    d = d.astype(np.float64)
    if d.ndim > 1:
        d = d.mean(axis=1)
    d /= np.abs(d).max() + 1e-9
    if sr != SR:
        g = np.gcd(int(sr), SR)
        from scipy.signal import resample_poly
        d = resample_poly(d, SR // g, sr // g)
    return d


def wav_to_b64(y, sr=SR):
    buf = io.BytesIO()
    y16 = np.clip(y * 32767, -32768, 32767).astype(np.int16)
    wavfile.write(buf, sr, y16)
    return base64.b64encode(buf.getvalue()).decode()


def plot_svg(y, sr=SR, width=360, height=56, color="#2563eb"):
    step = max(1, len(y) // (width * 2))
    yds = y[::step]
    n = len(yds)
    if n == 0:
        return f'<svg width="{width}" height="{height}"></svg>'
    mx = max(np.abs(yds).max(), 1e-9)
    mid = height / 2
    pts = []
    for i, v in enumerate(yds):
        x = width * i / max(n - 1, 1)
        h = (v / mx) * (mid - 2)
        pts.append(f"{x:.1f},{mid - h:.1f}")
    poly = " ".join(pts)
    return (
        f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">'
        f'<line x1="0" y1="{mid}" x2="{width}" y2="{mid}" stroke="#ddd" stroke-width="0.5"/>'
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="1"/>'
        f'</svg>'
    )


def main():
    with open(os.path.join(BASE, "s2_alignment_report.json")) as f:
        rows = json.load(f)

    os_fails = [r for r in rows if r["corpus"] == "opensinger" and not r["pass"]]
    os_pass = [r for r in rows if r["corpus"] == "opensinger" and r["pass"]]

    random.seed(42)
    by_gate = {g: [] for g in GATE_LABELS}
    multi_fail = []
    for r in os_fails:
        failed_gates = [g for g in GATE_LABELS if not r.get(g)]
        if len(failed_gates) >= 2:
            multi_fail.append(r)
        elif len(failed_gates) == 1:
            by_gate[failed_gates[0]].append(r)

    grouped = {}
    for g in GATE_ORDER:
        if g in by_gate:
            picks = random.sample(by_gate[g], min(N_PER_GATE, len(by_gate[g])))
            grouped[g] = picks
    if multi_fail:
        picks = random.sample(multi_fail, min(N_PER_GATE, len(multi_fail)))
        grouped["multi"] = picks
    ref_picks = random.sample(os_pass, min(10, len(os_pass)))
    grouped["ref"] = ref_picks

    total = sum(len(v) for v in grouped.values())

    # Build card sections
    cards_html = []
    idx = 0
    for g in GATE_ORDER:
        if g not in grouped:
            continue
        items = grouped[g]
        color = GATE_COLORS[g]
        title = GATE_TITLES[g]
        cards = []
        for r in items:
            pair = r["pair"]
            real_path = os.path.join(BASE, "data02_out_opensinger", "real", pair)
            dss_path = os.path.join(BASE, "data02_out_opensinger", "dss", pair)
            if not os.path.exists(real_path) or not os.path.exists(dss_path):
                continue
            ry = load_mono(real_path)
            dy = load_mono(dss_path)
            n = min(len(ry), len(dy))
            ry, dy = ry[:n], dy[:n]
            svg_r = plot_svg(ry, color="#2563eb")
            svg_d = plot_svg(dy, color="#dc2626")
            audio_r = wav_to_b64(ry)
            audio_d = wav_to_b64(dy)
            dur_r = len(ry) / SR
            dur_d = len(dy) / SR

            gate_flags = ""
            for gg in GATE_LABELS:
                ok = r.get(gg, True)
                cls = "gate-ok" if ok else "gate-fail"
                short = gg.replace("g_", "")
                gate_flags += f'<span class="gate-pill {cls}" title="{gg}">{short}</span> '

            metrics_line = (
                f'f0: {r.get("f0_cents_median", float("nan")):.1f}¢  '
                f'onset: {r.get("onset_delta_ms", 0):.0f}ms  '
                f'J: {r.get("voiced_jaccard", 0):.3f}  '
                f'r: {r.get("f0_contour_r", 0):.3f}'
            )

            cards.append(f"""
            <div class="pair-card" data-pair="{html_mod.escape(pair)}" data-gate="{g}" data-idx="{idx}">
              <div class="pair-header">
                <span class="pair-idx">#{idx + 1}</span>
                <code class="pair-name">{html_mod.escape(pair)}</code>
                <span class="pair-dur">{dur_r:.1f}s / {dur_d:.1f}s</span>
              </div>
              <div class="pair-gates">{gate_flags}</div>
              <div class="pair-metrics"><small>{metrics_line}</small></div>
              <div class="pair-waveforms">
                <div class="wf-col">
                  <div class="wf-label wf-real">real</div>
                  {svg_r}
                  <audio controls preload="none" class="audio-real">
                    <source src="data:audio/wav;base64,{audio_r}" type="audio/wav">
                  </audio>
                </div>
                <div class="wf-col">
                  <div class="wf-label wf-dss">DSS</div>
                  {svg_d}
                  <audio controls preload="none" class="audio-dss">
                    <source src="data:audio/wav;base64,{audio_d}" type="audio/wav">
                  </audio>
                </div>
              </div>
              <div class="pair-verdict">
                <label class="radio-label radio-ok">
                  <input type="radio" name="v{idx}" value="OK"> OK
                  <span class="radio-key">1</span>
                </label>
                <label class="radio-label radio-ng">
                  <input type="radio" name="v{idx}" value="NG"> NG
                  <span class="radio-key">2</span>
                </label>
                <label class="radio-label radio-skip">
                  <input type="radio" name="v{idx}" value="skip"> skip
                  <span class="radio-key">0</span>
                </label>
              </div>
            </div>""")
            idx += 1

        section_count = len(cards)
        cards_html.append(f"""
        <div class="gate-section" id="section-{g}">
          <div class="gate-header" style="border-left: 4px solid {color}">
            <div class="gate-title">{title}</div>
            <div class="gate-count">{section_count} pairs</div>
            <div class="gate-stats" id="stats-{g}"></div>
          </div>
          <div class="cards-grid">
            {''.join(cards)}
          </div>
        </div>""")

    actual_total = idx

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>S2 Failure Review</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, system-ui, 'Segoe UI', sans-serif; background: #1a1b26; color: #c0caf5; }}

/* Sticky top bar */
.topbar {{
  position: sticky; top: 0; z-index: 100;
  background: #24283b; border-bottom: 1px solid #3b4261;
  padding: 12px 24px; display: flex; align-items: center; gap: 24px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}}
.topbar h1 {{ font-size: 18px; white-space: nowrap; color: #c0caf5; }}
.topbar .stats-group {{ display: flex; gap: 16px; font-size: 14px; }}
.stat-box {{
  padding: 4px 12px; border-radius: 6px; background: #32364a;
  font-variant-numeric: tabular-nums; color: #a9b1d6;
}}
.stat-box.ok {{ background: #1a3a2a; color: #9ece6a; }}
.stat-box.ng {{ background: #3a1a1a; color: #f7768e; }}
.stat-box.pending {{ background: #3a3520; color: #e0af68; }}
.topbar .btn-export {{
  margin-left: auto; padding: 8px 16px; border-radius: 6px;
  background: #7aa2f7; color: #1a1b26; border: none; cursor: pointer;
  font-size: 13px; font-weight: 500;
}}
.topbar .btn-export:hover {{ background: #89b4fa; }}
.topbar .btn-export:disabled {{ background: #3b4261; color: #565f89; cursor: not-allowed; }}

/* Content */
.content {{ max-width: 1200px; margin: 0 auto; padding: 16px 24px 80px; }}

/* Gate section */
.gate-section {{ margin-bottom: 28px; }}
.gate-header {{
  padding: 12px 16px; background: #2a2e42; border-radius: 8px 8px 0 0;
  display: flex; align-items: baseline; gap: 16px;
  border-bottom: 1px solid #3b4261;
}}
.gate-title {{ font-size: 16px; font-weight: 600; color: #e0e4ff; }}
.gate-count {{ font-size: 13px; color: #7982a9; }}
.gate-stats {{ font-size: 13px; margin-left: auto; color: #7aa2f7; }}

/* Cards grid */
.cards-grid {{
  display: grid; grid-template-columns: repeat(auto-fill, minmax(520px, 1fr));
  gap: 0; background: #1f2335; border-radius: 0 0 8px 8px;
  border: 1px solid #3b4261; border-top: none;
}}

/* Pair card */
.pair-card {{
  padding: 14px 16px; border-bottom: 1px solid #292e42;
  transition: background 0.15s;
}}
.pair-card:hover {{ background: #292e42; }}
.pair-card.reviewed-ok {{ background: #1a2e1a; }}
.pair-card.reviewed-ng {{ background: #2e1a1a; }}

.pair-header {{
  display: flex; align-items: center; gap: 8px; margin-bottom: 6px;
}}
.pair-idx {{
  font-size: 12px; color: #565f89; font-weight: 500; min-width: 28px;
}}
.pair-name {{ font-size: 13px; color: #c0caf5; }}
.pair-dur {{ font-size: 11px; color: #565f89; margin-left: auto; }}

.pair-gates {{ margin-bottom: 4px; display: flex; gap: 4px; flex-wrap: wrap; }}
.gate-pill {{
  font-size: 10px; padding: 1px 6px; border-radius: 4px;
  font-weight: 500; text-transform: uppercase; letter-spacing: 0.3px;
}}
.gate-ok {{ background: #1a3a2a; color: #9ece6a; }}
.gate-fail {{ background: #3a1a1a; color: #f7768e; }}

.pair-metrics {{ margin-bottom: 8px; color: #737aa2; }}

.pair-waveforms {{ display: flex; gap: 12px; margin-bottom: 8px; }}
.wf-col {{ flex: 1; min-width: 0; }}
.wf-label {{ font-size: 10px; font-weight: 600; text-transform: uppercase; margin-bottom: 2px; }}
.wf-real {{ color: #7aa2f7; }}
.wf-dss {{ color: #f7768e; }}
svg {{ width: 100%; height: 48px; display: block; background: #1a1b26; border: 1px solid #3b4261; border-radius: 4px; }}
audio {{ width: 100%; height: 28px; margin-top: 2px; filter: invert(0.85) hue-rotate(180deg); }}

/* Verdict radio */
.pair-verdict {{
  display: flex; gap: 6px; padding-top: 6px; border-top: 1px solid #292e42;
}}
.radio-label {{
  display: flex; align-items: center; gap: 4px;
  padding: 4px 12px; border-radius: 6px; cursor: pointer;
  font-size: 13px; font-weight: 500; border: 1.5px solid #3b4261;
  transition: all 0.15s; user-select: none; color: #a9b1d6;
}}
.radio-label input {{ display: none; }}
.radio-ok:hover, .radio-ok:has(input:checked) {{ background: #1a3a2a; border-color: #9ece6a; color: #9ece6a; }}
.radio-ng:hover, .radio-ng:has(input:checked) {{ background: #3a1a1a; border-color: #f7768e; color: #f7768e; }}
.radio-skip:hover, .radio-skip:has(input:checked) {{ background: #32364a; border-color: #565f89; color: #737aa2; }}
.radio-key {{
  font-size: 10px; color: #565f89; border: 1px solid #3b4261;
  border-radius: 3px; padding: 0 4px; line-height: 16px;
}}

/* Keyboard hint */
.kbd-hint {{
  position: fixed; bottom: 16px; right: 16px; z-index: 100;
  background: #24283b; color: #a9b1d6; padding: 10px 16px;
  border-radius: 8px; font-size: 12px; opacity: 0.9;
  border: 1px solid #3b4261;
}}
.kbd-hint kbd {{
  background: #3b4261; padding: 1px 5px; border-radius: 3px;
  font-family: inherit; font-size: 11px;
}}
</style></head>
<body>

<div class="topbar">
  <h1>S2 Failure Review</h1>
  <div class="stats-group">
    <div class="stat-box">Total: {actual_total}</div>
    <div class="stat-box ok" id="stat-ok">OK: 0</div>
    <div class="stat-box ng" id="stat-ng">NG: 0</div>
    <div class="stat-box pending" id="stat-pending">Pending: {actual_total}</div>
  </div>
  <button class="btn-export" id="btn-export" onclick="exportResults()" disabled>
    Export JSON
  </button>
</div>

<div class="content">
  {''.join(cards_html)}
</div>

<div class="kbd-hint">
  <kbd>1</kbd> OK &nbsp; <kbd>2</kbd> NG &nbsp; <kbd>0</kbd> skip &nbsp;
  <kbd>←</kbd><kbd>→</kbd> navigate &nbsp;
  <kbd>Space</kbd> play/pause focused pair
</div>

<script>
const TOTAL = {actual_total};
const ratings = new Array(TOTAL).fill(null);
let focusedIdx = -1;

function updateStats() {{
  let ok = 0, ng = 0;
  ratings.forEach(v => {{ if (v === 'OK') ok++; if (v === 'NG') ng++; }});
  document.getElementById('stat-ok').textContent = 'OK: ' + ok;
  document.getElementById('stat-ng').textContent = 'NG: ' + ng;
  document.getElementById('stat-pending').textContent = 'Pending: ' + (TOTAL - ok - ng);
  const btn = document.getElementById('btn-export');
  btn.disabled = (ok + ng === 0);
}}

function setVerdict(idx, value) {{
  ratings[idx] = value;
  const card = document.querySelector(`.pair-card[data-idx="${{idx}}"]`);
  card.classList.remove('reviewed-ok', 'reviewed-ng');
  if (value === 'OK') card.classList.add('reviewed-ok');
  if (value === 'NG') card.classList.add('reviewed-ng');
  // update radio
  const radio = card.querySelector(`input[value="${{value}}"]`);
  if (radio) radio.checked = true;
  updateStats();
  // update per-section stats
  const gate = card.dataset.gate;
  const section = document.getElementById('stats-' + gate);
  if (section) {{
    const secCards = document.querySelectorAll(`.pair-card[data-gate="${{gate}}"]`);
    let sok = 0, sng = 0;
    secCards.forEach(c => {{
      const ci = parseInt(c.dataset.idx);
      if (ratings[ci] === 'OK') sok++;
      if (ratings[ci] === 'NG') sng++;
    }});
    section.textContent = sok + ' OK / ' + sng + ' NG';
  }}
}}

function focusCard(idx) {{
  if (idx < 0 || idx >= TOTAL) return;
  focusedIdx = idx;
  const card = document.querySelector(`.pair-card[data-idx="${{idx}}"]`);
  card.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  card.style.outline = '2px solid #2563eb';
  // remove outline from others
  document.querySelectorAll('.pair-card').forEach(c => {{
    if (parseInt(c.dataset.idx) !== idx) c.style.outline = '';
  }});
}}

function getCardIdxFromEvent(e) {{
  const card = e.target.closest('.pair-card');
  return card ? parseInt(card.dataset.idx) : -1;
}}

// Radio click
document.querySelectorAll('.pair-verdict input').forEach(inp => {{
  inp.addEventListener('change', e => {{
    const card = e.target.closest('.pair-card');
    const idx = parseInt(card.dataset.idx);
    setVerdict(idx, e.target.value);
    focusedIdx = idx;
  }});
}});

// Keyboard shortcuts
document.addEventListener('keydown', e => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'AUDIO') return;
  if (e.key === '1') {{ e.preventDefault(); if (focusedIdx >= 0) setVerdict(focusedIdx, 'OK'); }}
  if (e.key === '2') {{ e.preventDefault(); if (focusedIdx >= 0) setVerdict(focusedIdx, 'NG'); }}
  if (e.key === '0') {{ e.preventDefault(); if (focusedIdx >= 0) setVerdict(focusedIdx, 'skip'); }}
  if (e.key === 'ArrowRight') {{ e.preventDefault(); focusCard(Math.min(focusedIdx + 1, TOTAL - 1)); }}
  if (e.key === 'ArrowLeft') {{ e.preventDefault(); focusCard(Math.max(focusedIdx - 1, 0)); }}
  if (e.key === ' ') {{
    e.preventDefault();
    if (focusedIdx >= 0) {{
      const card = document.querySelector(`.pair-card[data-idx="${{focusedIdx}}"]`);
      const audio = card.querySelector('audio');
      if (audio) {{ audio.paused ? audio.play() : audio.pause(); }}
    }}
  }}
}});

// Click card to focus
document.querySelectorAll('.pair-card').forEach(card => {{
  card.addEventListener('click', e => {{
    if (e.target.closest('.pair-verdict') || e.target.closest('audio')) return;
    focusedIdx = parseInt(card.dataset.idx);
    document.querySelectorAll('.pair-card').forEach(c => c.style.outline = '');
    card.style.outline = '2px solid #2563eb';
  }});
}});

// Export
function exportResults() {{
  const data = [];
  document.querySelectorAll('.pair-card').forEach(card => {{
    const idx = parseInt(card.dataset.idx);
    const v = ratings[idx];
    if (v === null) return;
    data.push({{
      pair: card.dataset.pair,
      gate: card.dataset.gate,
      verdict: v,
      idx: idx
    }});
  }});
  const blob = new Blob([JSON.stringify(data, null, 2)], {{ type: 'application/json' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 's2_review_verdicts.json'; a.click();
  URL.revokeObjectURL(url);
}}
</script>
</body></html>"""

    out = os.path.join(BASE, "s2_failure_review.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Written: {out}")
    print(f"Total pairs: {actual_total}")
    for g in GATE_ORDER:
        if g in grouped:
            print(f"  {g}: {len(grouped[g])}")


if __name__ == "__main__":
    main()
