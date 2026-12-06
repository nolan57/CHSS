# DSS G1-C Freeze — c3_re FAIL / c3_120 PASS (2026-10-03)

**Rule:** do **not** redefine the realism bar. `0.4` is FAIL under the frozen gate.

---

## 1. Frozen status

| Condition | C1 Identity | C3 Matched Realism | Production |
|:--|:--|:--|:--|
| **@120** | 6/6 | **4/5 = 0.80 PASS** | **READY** |
| **natural high-F0 234–412 Hz** | 6/6 | **2/5 = 0.40 FAIL** | **NOT READY** |

```text
G1-C
├── identity                  PASS
├── @120 matched realism      PASS
├── natural/high-F0 realism   FAIL 0.4
└── overall production        OPEN
```

**Architecture CLOSED** · **SING-0 FROZEN** · **SING-C1–C11 CLOSED** · **SING-2 production WAIT**

**c3_re categorization (2026-10-03, RQD v0):** FAIL 0.4 → **renderer-quality candidate** (HF 3–8 kHz −17.6 dB, centroid −495 Hz). Not identity / not architecture. See `docs/reports/DSS_RQD_v0_Renderer_Quality_Diagnostic_2026-10-03.md`.

---

## 2. Why 0.4 is not reinterpreted as PASS

C3 asks: *with F0, duration, RMS matched, can listeners distinguish real from render?*

- Score 2/5 is **2/5**.
- “Render mistaken for real” is information; it is **not** a production PASS.
- Allowing 0.4/0.6/0.7 as “confusable = success” destroys the gate’s discriminative power.

**Bar stays 0.8.**

---

## 3. Why 0.4 is not an architecture failure

C3@natural FAIL does **not** prove:

- phoneme identity ✗
- Acoustic representation ✗
- geometry ✗
- KLRenderer ✗
- singing trajectory ✗

Evidence for identity remains:

- C1 **6/6 PASS**
- @120: identity + realism **PASS**

**Accurate claim:**  
*DSS preserves phoneme identity; real-vs-render perceptual discrimination under natural high-register conditions has not reached the frozen production bar.*

Do **not** reopen P0/P1/formants_meas/PCA-R/5-D/KLRenderer.

---

## 4. Critical next experiment (diagnostic only — gate unchanged)

### 4.1 Confusion matrix (per vowel, error direction)

Record for each vowel:

| | → “real” | → “render” |
|:--|:--|:--|
| **real trial** | hit | real→render |
| **render trial** | render→real | hit |

`real→render` vs `render→real` are different meanings.

### 4.2 F0 stratification (natural range 234–412 Hz)

| Band | Hz |
|:--|:--|
| B1 | 234–280 |
| B2 | 280–330 |
| B3 | 330–380 |
| B4 | 380–412 |

Test whether C3 drops **monotonically** with F0.

### 4.3 Strict F0 A/B (vs @120)

Hold constant: same vowel · duration · RMS · listener · render pipeline.  
Change **only F0**.

```text
120 Hz        C3 = 0.80
natural F0    C3 = 0.40
```

→ measures F0-dependent realism regime directly.

---

## 5. Singing link

Singing production cannot validate only “F0(t) runs”. It must cover:

```text
F0(t) × phoneme identity × source realization × timbre realism
```

Low F0 C3 PASS + natural high-F0 C3 FAIL makes **real-singing perceptual tests** the right next surface — after the F0-stratified diagnostics.

---

## 6. Immutable evidence

| Artifact | Role |
|:--|:--|
| `rq_g1c_c3_rebuilt_score_out.json` | c3_re 2/5 · c3_120 4/5 |
| `rq_g1c_taskb_c3_rebuild_out.json` | pyin match proof |
| `rq_g1c_v2_answers2_out.json` | C1 6/6 |
| scores JSON | never rewritten |
