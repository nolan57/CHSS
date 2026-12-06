# -*- coding: utf-8 -*-
"""Generate the 5 report figures for the M5.5.11 / M6.0 corrective-release report.
All data transcribed from the logged artifacts:
  bio_latent_verify_20of23.json / bio_latent_verify.json / style_clusters.npz /
  bio_latent_run.log / m55_baseline_report.json / m6_train_log.json / m6_hook_verify.json
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 200,
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})

C1, C2, C3, C4 = "#3C2ECA", "#A9AEFF", "#6F6FFF", "#22A5F7"
OK, WARN, BAD, GRAY = "#1DC981", "#EFAA17", "#E8463A", "#9CA3AF"
TXT, MUT = "#171717", "#52525B"
OUT = r"d:\Docs\SS\docs\reports"

def grid(ax, axis="y"):
    ax.grid(axis=axis, color="0.88", lw=0.7, zorder=0)
    ax.set_axisbelow(True)

# ================= FIG 1 — gate recovery =================
fig, axes = plt.subplots(2, 2, figsize=(9.8, 7.0))

ax = axes[0, 0]
bars = ax.bar(["Failed retrain", "v1.1 fix"], [0.0026, 0.0258],
              color=[BAD, OK], width=0.5, zorder=3)
ax.axhline(0.020, ls="--", color=MUT, lw=1)
ax.text(0.98, 0.0205, "gate 0.020", ha="right", fontsize=8.5, color=MUT,
        transform=ax.get_yaxis_transform())
for b, v, off in zip(bars, [0.0026, 0.0258], [0.0006, 0.0006]):
    ax.text(b.get_x() + b.get_width() / 2, v + off, f"{v:.4f}",
            ha="center", fontsize=9.5, fontweight="bold")
ax.set_title("C \u00b7 style bio divergence (10\u00d7 recovery)")
ax.set_ylabel("pairwise distance")
ax.set_ylim(0, 0.031)
grid(ax)

ax = axes[0, 1]
bars = ax.bar(["Failed retrain", "v1.1 fix"], [0.0499, 3.60],
              color=[BAD, OK], width=0.5, zorder=3)
ax.axhline(0.100, ls="--", color=MUT, lw=1)
ax.text(0.98, 0.14, "gate 0.100", ha="right", fontsize=8.5, color=MUT,
        transform=ax.get_yaxis_transform())
for b, v in zip(bars, [0.0499, 3.60]):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.09, f"{v:.4g}",
            ha="center", fontsize=9.5, fontweight="bold")
ax.set_title("C \u00b7 style acoustic divergence (72\u00d7 recovery)")
ax.set_ylabel("pairwise distance")
ax.set_ylim(0, 4.2)
grid(ax)

ax = axes[1, 0]
labels = ["M5.0\nsynthetic", "Failed\nretrain", "v1.1\nfix"]
vals = [0.999, -0.998, -0.927]
bars = ax.bar(labels, vals, color=[C3, BAD, OK], width=0.55, zorder=3)
ax.axhline(0, color=MUT, lw=1)
ax.axhline(-0.59, ls="--", color=MUT, lw=1)
ax.text(0.02, -0.55, "corpus r = \u22120.59", fontsize=8.5, color=MUT,
        transform=ax.get_yaxis_transform())
ax.text(0, 1.06, "+0.999", ha="center", fontsize=9.5, fontweight="bold")
ax.text(1, -1.12, "\u22120.998", ha="center", fontsize=9.5, fontweight="bold")
ax.text(2, -1.06, "\u22120.927", ha="center", fontsize=9.5, fontweight="bold")
ax.set_title("B \u00b7 airflow \u2192 turbulence r (sign follows corpus)")
ax.set_ylabel("Pearson r")
ax.set_ylim(-1.3, 1.3)
grid(ax)

ax = axes[1, 1]
bars = ax.bar(["Failed retrain", "v1.1 fix"], [0.0001, -0.0435],
              color=[BAD, OK], width=0.5, zorder=3)
ax.axhline(0, color=MUT, lw=1)
ax.text(0, 0.0022, "+0.0001 (noise level)", ha="center", fontsize=9,
        fontweight="bold")
ax.text(1, -0.0475, "\u22120.0435", ha="center", fontsize=9.5, fontweight="bold")
ax.text(0.98, -0.052, "data-consistent direction: negative (corpus r = \u22120.59)",
        ha="right", fontsize=8.5, color=MUT, transform=ax.get_yaxis_transform())
ax.set_title("D-Test2 \u00b7 do(airflow +20%) \u2192 \u0394turbulence")
ax.set_ylabel("\u0394 turbulence")
ax.set_ylim(-0.058, 0.010)
grid(ax)

fig.suptitle("M5.5.11 corrective release \u2014 failed-gate recovery (verify 20/23 \u2192 22/22)",
             fontsize=12, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.955])
fig.savefig(OUT + r"\m5511_fig1_gate_recovery.png")
plt.close(fig)

# ================= FIG 2 — GMM style clusters =================
cont = np.array([
    [3, 4, 1, 1, 5, 4, 2, 4],
    [2, 5, 1, 3, 5, 3, 1, 4],
    [2, 4, 1, 2, 7, 2, 2, 4],
    [2, 1, 2, 3, 7, 4, 3, 2],
    [1, 3, 0, 2, 5, 5, 2, 6],
    [2, 7, 0, 1, 2, 5, 2, 5],
    [2, 5, 0, 1, 7, 4, 2, 3],
    [2, 7, 1, 3, 6, 1, 1, 3],
    [3, 6, 0, 3, 2, 3, 1, 6],
    [2, 7, 1, 2, 5, 1, 2, 4],
])
cmap = LinearSegmentedColormap.from_list("brand", ["#EFEFF2", "#3C2ECA"])

fig = plt.figure(figsize=(9.8, 5.6))
gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1], height_ratios=[1, 1],
                      hspace=0.42, wspace=0.28)

ax = fig.add_subplot(gs[:, 0])
im = ax.imshow(cont, cmap=cmap, aspect="auto", vmin=0, vmax=7)
ax.set_xticks(range(8), [f"C{i+1}" for i in range(8)])
ax.set_yticks(range(10), [f"spk{i}" for i in range(10)])
ax.set_xlabel("pseudo-style cluster (GMM K=8)")
ax.set_ylabel("speaker")
for i in range(10):
    for j in range(8):
        v = cont[i, j]
        ax.text(j, i, str(v), ha="center", va="center", fontsize=8.5,
                color="white" if v >= 4 else TXT,
                fontweight="bold" if v >= 5 else "normal")
ax.set_title("window counts per speaker \u00d7 cluster (240 windows)")
cb = fig.colorbar(im, ax=ax, shrink=0.85, pad=0.02)
cb.ax.tick_params(labelsize=8)

ax2 = fig.add_subplot(gs[0, 1])
names = ["Measured", "Chance mean", "Chance p95"]
vals = [0.040, 0.068, 0.084]
bars = ax2.barh(names, vals, color=[C1, GRAY, GRAY], height=0.55, zorder=3)
ax2.axvline(0.084, ls="--", color=MUT, lw=1)
ax2.text(0.084, 2.62, " gate 0.084", fontsize=8.5, color=MUT, va="center")
for b, v in zip(bars, vals):
    ax2.text(v + 0.002, b.get_y() + b.get_height() / 2, f"{v:.3f}",
             va="center", fontsize=9, fontweight="bold")
ax2.set_xlim(0, 0.105)
ax2.invert_yaxis()
ax2.set_title("NMI(style, speaker) \u2014 lower is better")
grid(ax2, axis="x")
ax2.spines["left"].set_visible(False)
ax2.tick_params(left=False)

ax3 = fig.add_subplot(gs[1, 1])
ax3.axis("off")
stats = (
    "corpus:  240 windows = 10 speakers \u00d7 24\n"
    "split:   train 192 \u00b7 test 48 (held-out spk4/spk9)\n"
    "input:   25-dim features, speaker-normalized\n"
    "cluster sizes:  21\u00b749\u00b77\u00b721\u00b751\u00b732\u00b718\u00b741\n"
    "soft posterior entropy:  0.091 nats\n"
    "                       (max ln 8 = 2.08)"
)
ax3.text(0.0, 0.95, stats, va="top", ha="left", fontsize=9.2, family="DejaVu Sans Mono",
         color=TXT, linespacing=1.55)

fig.suptitle("Pseudo-style GMM clustering (K=8) \u2014 speaker independence audit",
             fontsize=12, fontweight="bold")
fig.savefig(OUT + r"\m5511_fig2_style_clusters.png")
plt.close(fig)

# ================= FIG 3 — training dynamics =================
steps = np.array([0, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100,
                  1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2000, 2100,
                  2200, 2300, 2399])
d_style = np.array([2.021, 2.041, 2.022, 0.074, 0.023, 0.022, 0.024, 1.028, 0.298,
                    0.322, 0.142, 0.108, 0.064, 0.090, 0.099, 0.135, 0.109, 0.116,
                    0.173, 0.149, 0.123, 0.182, 0.145, 0.149, 0.153])
d_sign = np.array([0.0, 0.529, 0.633] + [0.0] * 22)
d_spk = np.array([2.225, 2.285, 2.314, 1.966, 1.938, 2.016, 2.078, 2.034, 2.225,
                  2.010, 1.885, 1.898, 1.905, 1.965, 1.927, 1.966, 2.020, 1.950,
                  2.042, 2.054, 1.908, 2.026, 2.081, 2.125, 2.086])
d_r2m = np.array([-0.008, -0.021, 0.009, 0.506, 0.457, 0.331, 0.329, 0.686, 0.636,
                  0.591, 0.477, 0.526, 0.553, 0.667, 0.714, 0.725, 0.729, 0.711,
                  0.662, 0.669, 0.734, 0.711, 0.732, 0.751, 0.727])
d_r2x = np.array([0.084, 0.054, 0.039, 0.859, 0.813, 0.686, 0.770, 0.978, 0.943,
                  0.913, 0.712, 0.869, 0.844, 0.905, 0.930, 0.925, 0.882, 0.891,
                  0.899, 0.900, 0.898, 0.896, 0.900, 0.923, 0.898])

fig, (axA, axB) = plt.subplots(2, 1, figsize=(9.8, 7.0), sharex=True,
                               gridspec_kw={"hspace": 0.16})
for ax in (axA, axB):
    for x, lab in [(200, "II"), (600, "III"), (1200, "IV")]:
        ax.axvline(x, ls="--", color="0.75", lw=0.9, zorder=1)
axA.text(100, 2.47, "I", ha="center", fontsize=9, color=MUT)
axA.text(400, 2.47, "II", ha="center", fontsize=9, color=MUT)
axA.text(900, 2.47, "III", ha="center", fontsize=9, color=MUT)
axA.text(1800, 2.47, "IV", ha="center", fontsize=9, color=MUT)

axA.plot(steps, d_style, "-o", color=C1, ms=3.5, lw=1.8, zorder=4,
         label="L_style (KL \u2192 GMM posterior)")
axA.plot(steps, d_sign, "-o", color=C2, ms=3.5, lw=1.8, zorder=4,
         label="L_sign (polarity anchor)")
axA.plot(steps, d_spk, "-o", color=C3, ms=3.5, lw=1.8, zorder=4,
         label="L_spk (GRL adversary)")
axA.axhline(np.log(10), ls="--", color=GRAY, lw=1)
axA.text(2380, 2.32, "ln 10 = chance", ha="right", fontsize=8.5, color=MUT)
axA.annotate("L_sign \u2192 0 permanently after \u2248300 steps",
             xy=(300, 0.02), xytext=(700, 0.75), fontsize=8.5, color=MUT,
             arrowprops=dict(arrowstyle="->", color=MUT, lw=0.9))
axA.set_ylim(0, 2.6)
axA.set_ylabel("loss")
axA.set_title("M5.5.11 new loss terms")
axA.legend(frameon=False, fontsize=8.5, loc="center right")
grid(axA)

axB.plot(steps, d_r2m, "-o", color=C1, ms=3.5, lw=1.8, zorder=4, label="R\u00b2 mean")
axB.plot(steps, d_r2x, "-o", color=C2, ms=3.5, lw=1.8, zorder=4, label="R\u00b2 max")
axB.set_ylim(-0.12, 1.02)
axB.set_ylabel("held-out R\u00b2")
axB.set_xlabel("training step")
axB.set_title("validation R\u00b2 (held-out speakers spk4 / spk9)")
axB.legend(frameon=False, fontsize=8.5, loc="lower right")
axB.set_xticks([0, 600, 1200, 1800, 2399])
grid(axB)

fig.suptitle("Bio-Latent-VAE corrective retrain \u2014 training dynamics (2400 steps, measured EGG)",
             fontsize=12, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.955])
fig.savefig(OUT + r"\m5511_fig3_train_dynamics.png")
plt.close(fig)

# ================= FIG 4 — baseline held-out =================
fig, ax = plt.subplots(figsize=(9.5, 4.0))
items = [("closure", 5.82, WARN, "caveat: spk9 CQ-dynamics coverage"),
         ("collision", 3.55, OK, "PASS"),
         ("turbulence (v0 proxy)", 10.03, GRAY, "registered v0 noise floor"),
         ("posture", 1.51, OK, "PASS")]
names = [i[0] for i in items][::-1]
vals = [i[1] for i in items][::-1]
cols = [i[2] for i in items][::-1]
notes = [i[3] for i in items][::-1]
bars = ax.barh(names, vals, color=cols, height=0.55, zorder=3)
ax.axvline(5.0, ls="--", color=MUT, lw=1)
ax.text(5.0, 3.62, "gate 5%", ha="center", fontsize=8.5, color=MUT)
for b, v, n in zip(bars, vals, notes):
    ax.text(v + 0.12, b.get_y() + b.get_height() / 2, f"{v:.2f}%",
            va="center", fontsize=9.5, fontweight="bold")
    ax.text(10.9, b.get_y() + b.get_height() / 2, n, va="center", ha="right",
            fontsize=8.5, color=MUT)
ax.set_xlim(0, 11)
ax.set_xlabel("MAE % (held-out speakers spk4 / spk9, 48 sequences)")
ax.set_title("M5.5-08 rendering baseline \u2014 held-out Head B error")
grid(ax, axis="x")
ax.spines["left"].set_visible(False)
ax.tick_params(left=False)
ax.text(0.0, -0.42,
        "quality sweep 72/72 finite \u00b7 peak < 1.0 \u00b7 RMS in band   |   "
        "90 s full-link drift 8.16% (gate < 10%)   |   "
        "ckpt load + first inference 56.3 ms   |   baseline 7/8",
        transform=ax.get_yaxis_transform(), fontsize=8.5, color=MUT)
fig.savefig(OUT + r"\m5511_fig4_baseline_heldout.png")
plt.close(fig)

# ================= FIG 5 — M6.0 Stage A + hook =================
m6_steps = np.array([0, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500, 550,
                     600, 650, 700, 750, 800, 850, 900, 950, 1000, 1050, 1100,
                     1150, 1199])
m6_stft = np.array([4.767, 3.539, 2.276, 1.696, 1.442, 1.536, 1.404, 1.326, 1.413,
                    1.317, 1.360, 1.557, 1.385, 1.345, 1.368, 1.394, 1.354, 1.289,
                    1.212, 1.377, 1.281, 1.304, 1.309, 1.250, 1.286])
m6_band = np.array([0.920, 0.288, 0.305, 0.340, 0.304, 0.279, 0.217, 0.245, 0.168,
                    0.203, 0.125, 0.136, 0.121, 0.134, 0.150, 0.114, 0.092, 0.101,
                    0.110, 0.085, 0.091, 0.072, 0.082, 0.103, 0.072])

fig = plt.figure(figsize=(9.8, 7.0))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.42, wspace=0.28)

axA = fig.add_subplot(gs[0, :])
axA.plot(m6_steps, m6_stft, "-o", color=C1, ms=3.5, lw=1.8, zorder=4,
         label="L_STFT (log-mag L1)")
axA.plot(m6_steps, m6_band, "-o", color=C2, ms=3.5, lw=1.8, zorder=4,
         label="L_band (band separation, R_timing 3\u00d7)")
axA.annotate("4.77 \u2192 1.29", xy=(1199, 1.286), xytext=(980, 2.6),
             fontsize=9, color=C1, fontweight="bold",
             arrowprops=dict(arrowstyle="->", color=C1, lw=0.9))
axA.annotate("0.92 \u2192 0.07", xy=(1199, 0.072), xytext=(980, 0.55),
             fontsize=9, color=MUT, fontweight="bold",
             arrowprops=dict(arrowstyle="->", color=C2, lw=0.9))
axA.set_ylim(0, 5.2)
axA.set_xlabel("training step")
axA.set_ylabel("loss")
axA.set_title("Stage A training (DATA-02 v0 \u00b7 64 pairs \u00b7 1200 steps CPU, regression-only)")
axA.legend(frameon=False, fontsize=8.5, loc="upper right")
axA.set_xticks([0, 300, 600, 900, 1199])
grid(axA)

axB = fig.add_subplot(gs[1, 0])
branches = ["R_timing", "R_periodicity", "R_resonance", "R_noise"]
frac = [0.93, 0.83, 0.91, 0.95]
bars = axB.bar(branches, frac, color=[C1, C3, C3, C3], width=0.55, zorder=3)
axB.axhline(0.60, ls="--", color=MUT, lw=1)
axB.text(3.45, 0.615, "gate 0.60", ha="right", fontsize=8.5, color=MUT)
for b, v in zip(bars, frac):
    axB.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.2f}",
             ha="center", fontsize=9.5, fontweight="bold")
axB.set_ylim(0, 1.08)
axB.set_ylabel("in-band energy fraction")
axB.set_title("Hook verification \u00b7 band separation (real DATA-02 segments)")
grid(axB)
axB.tick_params(axis="x", labelsize=8.5)

axC = fig.add_subplot(gs[1, 1])
axC.axis("off")
metrics = (
    "hook verification metrics\n"
    "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n"
    "Zbio conditioning rel diff   0.737\n"
    "                              (gate \u2265 0.05)\n"
    "residual mix \u03b1 (A12)          0.129\n"
    "                              (softplus \u2265 0)\n"
    "gradient propagation         alive\n"
    "                              (dead: none)\n"
    "output dims aligned      (1, 1, 16000)\n"
    "\n"
    "L_time plateaus \u2248 1.0 = phase-noise\n"
    "floor \u2014 expected for Stage A;\n"
    "GAN (M6.0-04) deferred to Stage B."
)
axC.text(0.0, 0.97, metrics, va="top", ha="left", fontsize=9.0,
         family="DejaVu Sans Mono", color=TXT, linespacing=1.5)

fig.suptitle("M6.0 residual renderer \u2014 Stage A training & hook verification",
             fontsize=12, fontweight="bold")
fig.savefig(OUT + r"\m5511_fig5_m6_stage_a_hook.png")
plt.close(fig)

print("done")
