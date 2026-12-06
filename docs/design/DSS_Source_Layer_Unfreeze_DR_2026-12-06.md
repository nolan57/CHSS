# Decision Record — 源层解冻与源模型替换（Source Layer Unfreeze / Source-Model Substitution）

- **Date:** 2026-12-06（rev1 草案同日；rev2 = 核实修订）
- **Status:** **APPROVED — principal ruling 2026-12-06（D1–D5 按建议裁决）。** 本文件现在授权 §2.1 范围内的改动；**不宣称任何 gate 通过**，未跑的门仍为空白。
- **Freeze Exception:** **FE-SRC-01 — GRANTED**（体例沿用 FE-AE-01；冻结对象重述见 §1.5）
- **Experiment identity:** **SRC-2026-12**（新身份，非 arm-B 复用；依据 Source-Filter Study DR 的 2026-10-24 principal ruling item 2）
- **Parent architecture:** v3.0 四层因果栈 / v4.0 Plan §4.3–§4.4；Route-B（B-b）；`tract/waveguide.py`（44-seg KL）+ `tract/source_interface.lf_flow_f0t_rd`（rd=1.1 canonical）
- **Preceding decisions (binding):**
  - DR-2 Constrained Learning Residual：residual-only；identity/F0/formant/boundary 冻结在物理链
  - Source-Filter Rendering Quality Audit Study DR：**arm B TERMINATED as defined**（2026-10-24 ruling item 2）；**no simultaneous new LF + cycle-variation + noise mechanisms**（ruling item 4）；instrument authority LAYERED（ruling item 1）
  - Hypopharynx + Aperiodic Source DR：源层 knobs 实现门 PASS、感知收益负
  - Speaker-Conditioned Glottal Source Modeling：设计件，未执行；拟合残差不得作验收
  - Sample Learner Ruling 2026-11-01：theta fit set = {rd, aspiration}，airflow 退出；store schema `dss-sample-learner-store/1`
- **Scope note:** Python-first。C++（`cpp/`、`runtime_contract.h`、EP-13）、tract 几何、D6/D7、A12/ALPHA_MAX、L4/m6_flowmatch、PCF 身份向量、store 数值，**本 DR 一律不动**。生产渲染路径**本阶段不改**（§3.1：只新增协议模块，`kl_renderer.py` 保持原样）。

---

## 0. 一句话裁决（已批准）

> 把冻结对象从「LF-RD 单脉冲族」精确改为「源层可替换」，在**同一 seam** 后接入新源生成器；default 仍为 canonical `lf_flow_f0t_rd`（逐样本相等）；用**单机制、串行**的臂检验唯一未被检验的假设：**源的时间结构（逐周期闭合/能量包络 + 噪声相位定位）缺失，而非声道、几何或源谱形状。**

---

## 1. 证据链（rev2 = 已逐条核实到文件与字段）

### 1.1 归因台账

| # | 证据文件 | 关键字段（实测） | 读数 | 与 rev1 草案的差异 |
|:--|:--|:--|:--|:--|
| E1 | `dr2_v0_ablation_out.json` | `verdict` = "PARTIAL — envelope restores (P1) but word ASR stays 0 (P2)"; `p0_all_pass=true`; `p1_restored_count=4`; `p2_cal_any_positive=false`; `p2_prod_any_positive=false`; `p2_sequences` n=7，`cal_char_rate` / `prod_char_rate` 全 0.0 | **P0 5/5 精确命中；P1 4/5 峰位恢复；P2 0/7（两臂）** | rev1 只写 "NOT PASSED"，漏了 P0/P1 的事实。**修正**：§6.10.3 的 gate 判词仍是 NOT PASSED，但正确读法是「静态幅度已精确可控、峰值已恢复，序列级仍全灭」——这比「失败」更强 |
| E2 | `dr2_v0_envelope_out.json` | 仅 `source_profiles_dB` / `picks` / `P1_restored="1/5"` | 源谱表本身 | rev1 把它当作"改判 F2_REGION_SALIENCE_DEFICIT 的证据"——**错**：该字符串不在本文件。改判登记在 DR-2 文档 §12.1（v2.2 ruling mirror） |
| E3 | DR-2 文档 §12 P2 与 §14 | "CAL: 嗯。×6, 啊！×1 — one uniform sustained-vowel percept"；"Verdict (§6.10.3): ablation gate NOT PASSED" | 序列级"均匀持续元音体感" | 与本 DR 草案一致（引文已核） |
| E4 | `a2_arm_b_stop_diagnostics_out.json` | `stop_event`: d_id(armB vs armA) = **0.3056 > 0.10**；`D2_ablation`: A hnr 16.965 / B0 9.423 / B1 8.357 / B2 8.357；B0 d_id 0.3127；`D1`: 几何 bit-identical、solver d_id = 0.0（5/5 元音） | **已被终止的 arm B 把 HNR 从 16.97 推到 8.36（−8.6 dB，跌落自然带下沿 10.7）**，同时 d_id 0.31 | rev1 只用 0.3056 作身份守卫论据，**漏了 HNR 崩塌**——这是对"拟合 LF"路径最硬的一次否定 |
| E5 | 同上 `D3_fresh_arm_a_baseline` | HNR 16.97 / 22.81 / 26.70 / 18.85 / 19.81 dB（a/i/u/e/o @385）；`hnr_in_natural_band` = 4/5；`ap_4k_8k` 0.744–0.787 | **fresh 基线的持续元音源已落在自然带内**（u 超 2.3 dB） | rev1 引 E2-1 的「−8.3…−11.1 dB」与本节并存而未加区分——**两套仪器相差 ~25 dB，必须分离**（见 §4.0） |
| E6 | DR-2 §14 | "BANDWIDTH_NORMAL … The tract side is now fully exonerated on all three registered parameters: formant positions (certified solver d_id 0.006), gains (B2/B3 equal-gain), and bandwidths (B7)" | 声道三参数（位置/增益/带宽）排除 | 一致（原文已核） |
| E7 | `c1a_ablation_out.json` + Study DR §C1-A | reading **`SOURCE_INSENSITIVE__TRACT_COUNTERFACTUAL_FARTHER`**；ΔD_source = −0.044 dB（S2 与 default 仅差 0.82 dB 脉冲谱距离）；ΔD_tract = **+7.70 dB AWAY**；I = −0.07 dB | 在**测试到的**族内对比下，源谱不可见；换成 certified-formant 级联只更远 | **rev1 完全没引 C1-A**——这是本 DR 最严重的引用缺口。§4.0/§4.2 已据此改写 |
| E8 | Study DR Post-C1A ruling | "aca552e rules out two NARROW hypotheses UNDER THE TESTED CONDITIONS only … does NOT identify a unique root cause"；S3 Rosenberg（30.5 dB 对比）**DEFERRED 未跑** | 源不敏感的结论**有界**：仅覆盖 0.82 dB 族内对比 | 必须随结论一起引用，否则会重犯「过度外推」 |
| E9 | Study DR §13.2（C0 recheck） | tilt **`NOT_REPRODUCED`**：fresh −0.07…−2.60 dB/kHz vs A1 声称 −7.84…−6.63；envelope **`DEFICIT_REPRODUCED` 4/5**（7.47–14.16 dB，跨歌手 caveat）；`c1_started_this_turn:false`, `re_registration_needed:true` | 倾斜亏损不成立；包络距离成立但受跨歌手混淆 | rev1 引 HNR −8.3…−11.1 时把"渲染比自然差很多"当作既定事实——**与 E5/E9 冲突**，已降级为仪器分离问题 |
| E10 | `pressed_axis_forensics_out.json` | `a_te_step_source`: rd=1.1 → `step_mean_over_peak = 0.6367`（= 0.64×）；`b_tail_profiles` real vs dss 反向 | te-step 台阶与 tail 反转已量化 | 一致 |
| E11 | `lf_rd_scan_out.json` / `_prerepair_archive` / `_rosenberg_ceiling` | `best_rd` 0.9 / 2.0 / 1.9；三者 `within_tolerance = []`（0/13 各）；target `h1_h2_db_real 10.75 ± 1.0` | LF-RD 族内无解（三份扫描一致） | 一致 |
| E12 | `verify_source_aperiodic_out.json` / `verify_hypopharynx_geometry_out.json` | `all_pass: true`，7/7 与 6/6，2026-11-02 | **实现门 PASS** | rev1 标成"两次负结果"——**错**。负的是感知收益（Phase A 盲包排名 E>D>C>B>A），不是这两个门 |

### 1.2 三次被证伪的"源谱"路径（这条时间线必须按顺序读）

| 轮次 | 源侧改动幅度 | 结果 | 边界 |
|:--|:--|:--|:--|
| C1-A（2026-10-24） | 0.82 dB 族内脉冲谱距离（Ra 0.3→0.5） | 包络距离 Δ −0.044 dB | 只有族内小对比；S3 大对比 deferred |
| arm B（2026-10-24） | 拟合 LF 脉冲 + 逐周期变化 + HF 噪声 | **STOP**：d_id 0.3056；HNR 16.97→8.36 | 被告终止；不得以本臂身份复活 |
| DR-2 v0（2026-10-25） | 谐波幅度包络（>24 dB 级） | P2 **0/7** | 静态谱形状被彻底排除 |

**三次都动了谱，三次都没到可懂。** 唯一没被任何一次覆盖的维度是**时间结构**（逐周期闭合过程、能量包络、噪声的相位定位）——DR-2 §12 fallback item 6 把它登记为 `LF_TEMPORAL_STRUCTURE_DEFICIT`（v2.2 ruling 新增 HYPOTHESIS 标签）。

### 1.3 现有源族自身的天花板

`lf_rd_scan_out.json`（rd 0.8–2.0，13 步）：H1−H2 = 17.58–18.83 dB vs 真人 10.75 ± 1.0；`within_tolerance = []`（0/13）；倾斜 −4.65…−4.80 dB/oct vs −4.92（已对上）；HNR proxy 11.3–11.4 平坦（rd 不是该轴旋钮）。

**但**：该扫描的 H1−H2 与 tilt 均在引擎源上测量，E9 的 tilt 在同一渲染上给出 −0.07…−2.60 dB/kHz 的不同数——**族内结论（0/13）可用，绝对数值不可跨仪器搬运**（§4.0）。

### 1.4 冻结的到底是什么

不是「源」，而是「**LF-RD 单脉冲族作为唯一源实现**」。要检验 1.2 的唯一剩余维度，必须能**换族**；换族在现状下是 freeze violation。这就是 FE-SRC-01。

### 1.5 与 2026-10-24 principal ruling 的合规映射（强制）

| ruling 条款 | 本 DR 的遵守方式 |
|:--|:--|
| item 1 — instrument authority LAYERED | §4.0 把门分三层：STOP（几何/哈希）、SIGNAL（声学量，命名仪器）、JUDGMENT（听测/ASR）。LPC `d_id` 超阈 = **flag「acoustic-measurement difference pending attribution」**，不是自动失败 |
| item 2 — arm B TERMINATED as defined；重开需 **NEW hypothesis + NEW experiment identity** | 本 DR 身份 = **SRC-2026-12**；**不重用** arm-B identity，不做 LF 参数拟合（那也是 §5.3 的前置未满足项） |
| item 4 — **no simultaneous new LF + cycle-variation + noise mechanisms** | §3.2 的臂是**单机制串行**；rev1 的"C = B + 逐周期变化 + 噪声"**违反本条，已删除** |
| item 4 — Neural Renderer stays frozen；certified geometry untouched | §2.2 Prohibited + §6 回滚 |
| Post-C1A — 「do NOT keep modifying models for the 7.5–14 dB number; audit metric-perception alignment first」 | §4.2 明确规定：**包络距离不得作为本 DR 的判定门**（C1-A 已证其源不敏感），只作描述性记录 |

---

## 2. 裁决内容（FE-SRC-01，GRANTED）

### 2.1 Permitted（仅此范围）

1. 新增 **`tract/source_model.py`**：`SourceSpec` / `SourceModel` 协议 / 注册表，把 canonical `lf_flow_f0t_rd` 注册为 `if_rd`（默认实现，逐样本相等）；把既有 `differentiable/singer_source.singer_source_u16k` 注册为 `singer_config`（precedent 适配器，**永不默认激活**）。
2. 新增门脚本 `verify_source_model.py` + 证据 `verify_source_model_out.json`（G-SRC-0 族）。
3. 在**新模块内**实现单机制臂生成器（§3.2 的 SRC-B / SRC-C），输出作为 KL 的激励输入；**不改变 KL 内部、不改变几何、不改变 F0 轨迹所有权**。
4. 源生成器**内部**允许：逐周期闭合相位/能量包络建模（SRC-B）；噪声的 OQ 相位定位（SRC-C）。二者**不得同臂**。
5. 一个 registered switch（沿用 `te_step_legacy` 体例），默认关闭；开关状态写入 evidence，不写入 audio metadata。
6. 离线拟合/分析脚本（只读语料、只在分析期运行、不进渲染路径）。

### 2.2 Prohibited（明确禁止）

- `kl_renderer.py` 在生产路径上的任何行为改动（本阶段只允许"未使用的协议模块"）；`dss_runtime.py`、`cpp/`、`runtime_contract.h`、EP-13。
- tract 几何：`a19` / `a44` / B-spline 系数 / 44-seg 面积 / `epilarynx_warp` / `piriform_branch_areas`。
- D6/D7 表示、`GeometryAdapter`、`pcf1_canonical_phonemes.json`、D-YUE-01 的 7 个元音身份锚点。
- A12 / `ALPHA_MAX` / `m6_flowmatch.py` / L4 任何通道（含 D-A1 的 mel 补全与 NSF vocoder）。
- F0 轨迹所有权、时长、共articulation 参数、`PhonemeState` 语义、`energy` 字段含义。
- 输出级归一化、`EVENT_GAIN`、辐射模型、`source_gain_t` 语义（FE-AE-01 保持原样）。
- **LF 参数拟合（rd/aspiration 重拟）**：属 arm-B 身份且依赖 §5.3 的 store refit，本 DR 不授权。
- **同臂叠加 LF + cycle-variation + noise**（ruling item 4）。
- 跨层补偿（EP-15 FORBIDDEN）：不得用 L4 掩盖 L3 源层缺陷。
- 以「拟合残差下降」或「包络距离改善」作为验收依据。

### 2.3 继承 DR-2 §1 硬约束

> identity、**F0**、**formant positions**、**phoneme boundaries** 由物理链提供；学习/新源只允许补**源层**这一段的残差与结构。

---

## 3. 设计：一条 seam，单机制臂

### 3.1 Seam（本阶段唯一落地物）

```text
build_*_trajectory  ->  meta / LF 参数
                          |
                   tract.source_model (NEW; protocol + registry)
                     |-- if_rd          (default; = lf_flow_f0t_rd, sample-exact)
                     |-- singer_config  (precedent adapter; never default)
                     |-- src_b_temporal (Phase 1; single mechanism)
                     |-- src_c_noise    (Phase 2; single mechanism)
                          |
                          v  u(t)
                   TractWaveguide (44-seg KL)      <- untouched
                          |
                          v
                        y_dsp
```

- **Phase 0 不改 `kl_renderer.py`**：渲染器仍然直接调 `lf_flow_f0t_rd`。协议模块是可被调用的**旁路**，由 `verify_source_model.py` 证明 `registry.render("if_rd", ...)` 与直接调用逐样本相等。
- 只有当臂通过 SIGNAL 门、且 principal 批准 Phase N 接线时，才修改 `kl_renderer.py` 的**一个分支**（新增 registered switch，默认关）。
- `golden/render_baseline.json`（sha256 `29ca1635…`）在默认路径下不得移动；移动即违规，不是「重新 bless」。

### 3.2 臂（单机制 · 串行 · 不同臂不同时）

| 臂 | 唯一改动机制 | 目的 | 状态 |
|:--|:--|:--|:--|
| **SRC-A** | 无（canonical `lf_flow_f0t_rd`, rd=1.1） | 基线；唯一对照 | 已存在 |
| **SRC-B** | **逐周期闭合/能量包络**（te 位置、闭合陡度、周期峰值包络），脉冲族与噪声律**不变** | 检验 `LF_TEMPORAL_STRUCTURE_DEFICIT` 的主体 | 待实现（Phase 1） |
| **SRC-C** | **噪声 OQ 相位定位**（`asp_oq_mod` 族作为组件，单机制），闭合/包络**不变** | 检验"噪声位置 vs 噪声量" | 待实现（Phase 2，仅在 B 之后） |

**明确不做**：LF 参数重拟（arm-B 身份）；B 与 C 同臂；任何"再加一个 knob"（R7/R8、Phase A 已证伪）。

### 3.3 泛化（强制）

拟合/调参集与验收集按 **pitch / vowel / tone / coda / register** 留出；`held-out` 清单在跑任何臂之前冻结并写入 evidence。**拟合集上的波形重建误差不是验收指标。**

---

## 4. 门（三层仪器权限，沿用 2026-10-24 ruling item 1）

### 4.0 仪器分离（本轮核实强制新增）

| 量 | 唯一登记仪器 | 禁止 |
|:--|:--|:--|
| tract 漂移 | certified `_WaveguideFormantSolver` picks + 几何哈希 + buffer 位比较 | 用 audio-LPC 判定 tract 改动 |
| audio 身份差 | FE-AE-01 `lpc_formants` `d_id` | 跨版本/跨臂比较绝对值 |
| HNR / CPP | **每次实验固定一套**（A1/D3 Praat Harmonicity cc, 0.01 s, min pitch 75 Hz, silence 0.1, ppw 4.5；区间 [0.08,0.40] s）；只比 **Δ vs SRC-A 同仪器** | 把 E2-1 的 −8.3…−11.1 dB 与本表的 +16.97 dB 混用（E5 vs E1.1 差 ~25 dB，是仪器差，不是声音差） |
| H1−H2 / tilt | 每次实验声明一条：**H1−H2 = 谐波回归 k≤10**；**tilt = LTS 500–4000 Hz**（与 C0 同链） | 在 dB/oct 与 dB/kHz 之间换算后对比 |
| 可懂 | Qwen3-ASR Cantonese，7 条 Phase-B 序列（DR-2 §12 同协议） | 换 ASR 后与 0/7 直接比 |
| 包络距离 | 仅作描述（C1-A 已证源不敏感） | **作判定门** |
| 播放电平 | LUFS 归一 + peak guard；声明实际 ≈SPL | 跨 session 直接比评分（靶未标定，§12.4） |

### 4.1 门表

| Gate | 类型 | 判据 | 阈值 | 状态 |
|:--|:--|:--|:--|:--|
| **G-SRC-0a** 默认样本级不变 | STOP | `registry.render("if_rd", spec)` 与直接 `lf_flow_f0t_rd(...)` **逐样本相等**（多组参数矩阵） | bit-exact | **本轮执行** |
| **G-SRC-0b** 默认路由 | STOP | 未指定名字时解析为 `if_rd`；无臂默认激活 | 断言 | **本轮执行** |
| **G-SRC-0c** 失败关闭 | STOP | 未知臂名 → 抛错，不静默回落 | 断言 | **本轮执行** |
| **G-SRC-0d** 源波形钉 | STOP | canonical 参数下 `u` 的 sha256_16 与本 DR 钉的值一致 | 固定值 | **本轮执行** |
| **G-SRC-0e** 规范渲染不动 | STOP | `verify_render_golden.py` PASS，`golden/render_baseline.json` sha 不动 | 既有 | 既有门 |
| **G-SRC-1a** 几何零漂 | STOP | solver picks 与 SRC-A **完全相同**；几何哈希不变 | exact | 待跑 |
| **G-SRC-1b** 物理身份 | STOP | solver `d_id = 0`（5/5 元音） | 0 | 待跑 |
| **G-SRC-1c** 音频身份 | FLAG | FE-AE-01 `d_id(SRC-X vs A)`；>0.10 → 记「pending attribution」+ 必进听测项 | 记录 | 待跑 |
| **G-SRC-2** H1−H2 | SIGNAL | 与 SRC-A **同仪器**测量；目标带 10.75 ± 1.5 | ±1.5 | 待跑（`[PROPOSED]`，principal 已接受 D3） |
| **G-SRC-3** 倾斜不退化 | SIGNAL | LTS 500–4000 Hz；Δ vs SRC-A 同仪器 ≤ 0.35 dB/kHz | ±0.35 | 待跑（`[PROPOSED]`） |
| **G-SRC-4** 噪声/周期性 | SIGNAL | HNR 与 CPP 的 **Δ vs SRC-A**（同仪器）≥ 3 dB，且落回自然带 [10.7, 24.4] | ≥3 dB | 待跑（`[PROPOSED]`） |
| **G-SRC-5** 共振峰不漂移 | SIGNAL | 同几何下 F1/F2/F3 相对 SRC-A ≤ 10 Hz（solver picks） | ≤10 Hz | 待跑（`[PROPOSED]`） |
| **G-SRC-6** 确定性 | STOP | 同 seed bit-identical；`Var(f0\|seed)<5¢`、`Var(timing\|seed)<1 ms` | 全满足 | 待跑（V4.1-09 机型） |
| **G-SRC-7** 性能 | SIGNAL | 源层不使整链 RTF 劣化 >10% | ≤10% | 待跑（`[PROPOSED]`） |
| **G-SRC-8** 入口四门 | JUDGMENT | Gate 0 自检 ≥80% → Gate 1 词识别 ≥0.85 → Gate 2 快速听 ≥0.70 | 既有 | **既有门槛**（Entry Spec，顺序阻断） |
| **G-SRC-9** 正式面板 | ~~JUDGMENT~~ → **ADVISORY**（2026-12-06 PERCEPTUAL AUTHORITY） | N≥5 ATTESTED，识别率 ≥0.70 或预注册改进目标；仅在 owner 要求时运行，不阻断 | 按 EP-14 | **既有门槛 → 建议** |
| **G-SRC-10** 序列级可懂 | JUDGMENT | 7 条 Phase-B 序列，Qwen3-ASR；相对 SRC-A 的 0/7 出现**非零且可重复** | >0/7 | 待跑（DR-2 P2 同协议） |
| **G-SRC-11** 反循环 | 治理 | 机器指标不得单独定义「更好听」；v4.0 §4.5 条款原样适用 | — | 常设 |
| **G-SRC-12** 代理一致性前置 | 治理 | 某相位的刺激上，若某机器代理与听者 agreement = 0 或方向相反，该相位不得引用它作支持证据，只可记录 | agreement>0 | **本轮生效**（§12.2） |
| **G-SRC-13** 听测灵敏度 | ~~JUDGMENT~~ → **ADVISORY**（2026-12-06 PERCEPTUAL AUTHORITY） | 建议每个 session 含 ≥1 条**已知不同**锚点（退化渲染），供听者自检灵敏度；缺失不使结论作废 | 建议 | **建议**（§12.4） |
| **G-SRC-14** 播放电平 | ~~治理~~ → **ADVISORY**（2026-12-06 PERCEPTUAL AUTHORITY） | 建议标定 LUFS 靶并在结论里注明 `level: matched / not matched`；未标定不再使结论作废 | 建议 | **建议**（§12.4） |

**读法：** STOP 组任一失败 = 停止，不解释、不重跑掩盖。SIGNAL 组给方向。JUDGMENT 组才有判定权。**没有任何单一机器指标可以 pass 本 DR。**

> **2026-12-06 修正（PERCEPTUAL AUTHORITY）：** JUDGMENT 组的裁决权已移交 **owner 试听**（`DECISION_LOG` 同日条目）。G-SRC-8 保留为入口自检顺序；G-SRC-9（N≥5 面板）、G-SRC-13（已知不同锚点）、G-SRC-14（LUFS 靶）降为 **ADVISORY/建议**，不阻断、不作废结论。STOP/SIGNAL 不变；G-SRC-12 仍有约束力但只作「不得引用失灵代理作支持」的记录规则。行内原文保留以便追溯。

---

## 5. 时序、依赖与治理

### 5.1 判定权

`listening_sessions/` 的 Perceptual-Gated 协议 session 是**唯一 accept authority**；machine-proxy 仅 SIGNAL；owner 听测可推翻机器（R12 `verdict_correction` 先例）。

### 5.2 时序（不得并行堆叠）

1. **pressed-axis 判决必须先落**：`listening_sessions/pressed_axis_p1/`（A–G.wav + `listening_sheet.md` + `session_manifest.json` 齐备，待裁）。在此之前 SRC-B/C **只许 build + measure，不许进 canonical、不许做盲包**。
2. **SRC-B 单独跑完**（含 G-SRC-10）→ 出结论 → 才允许 SRC-C。
3. 两臂结论都落地后，才讨论是否把任一方接线进 `kl_renderer.py`。

理由：两个变更叠加时感知差异不可归因（B1p55 教训）。

### 5.3 依赖：store 已「过期」

te-step 修复使 `yueding_012_render/sample_learner_store.json`（schema `dss-sample-learner-store/1`，`theta_fit_set` = rd∈[0.8,2.0]、aspiration∈[0,0.12]，airflow 已退出）的 thetas 名义上对旧映射拟合（`source_interface.py:105` 原文："nominally dates the G2 store thetas (not refitted this DR)"）。**本 DR 不做 LF 拟合，故 store refit 不是本 DR 的前置；但任何将来启用 SRC-B/C 的 rd/aspiration 条件化之前，必须先 refit**，且 refit 单独登记。

### 5.4 与 CHIMERA 的关系（记录排除项，含边界）

C1-A 已证「换成 certified-formant 级联」使包络距离 **+7.70 dB 更远**；Post-C1A ruling 明确这**不等于**"formant 位置无关"，也不排除带宽/损耗/源-声门耦合。因此：

- **不支持**在此时把 tract 换成 FDTD（CHIMERA）：可替换对象是 tract，而现有证据（B7 + C1-A）在 tract 侧指向的是"当前波导已比标准源-滤波更近"，不是"tract 需要换代"。
- CHIMERA 的合法位置：① §14.3 Language 层参考实现；② 判据架构捐赠者（`compare <run>` 范式）；③ 仅当源层变更后出现**源-声道耦合**证据时，FDTD 才成为假设驱动的候选分支。

---

## 6. 回滚与不变性

- 新臂默认关闭；关闭时全链 byte-identical（G-SRC-0a/0b/0e）。
- registered switch 沿用 `te_step_legacy` 体例；状态入 evidence，不入 audio metadata。
- 任何 STOP 门意外翻转 → STOP。
- 若 SRC-B 未过 G-SRC-2 / G-SRC-8 / G-SRC-10：记录为**一等公民负结果**（`LF_TEMPORAL_STRUCTURE_DEFICIT` 被证伪），本 DR 关闭该假设，**不得换 knob 复活**。

---

## 7. 历史证据标注（强制）

本 DR 执行前产出的听测证据标注 **「Historical Evidence — Pre-SRC-2026-12」**：E1/E2 系列、L6 DVI/JUI、EP-15 的 C3_new 0.5、pressed-axis 之前的全部盲包。仍作旧刺激档案有效；**不得**与替换后刺激交叉解读。特别地：**C1-A 的 `SOURCE_INSENSITIVE` 结论不得被引用为"源层不重要"**——其登记边界只覆盖 0.82 dB 族内谱对比，且 Post-C1A ruling 已明文限定。

---

## 8. 本 DR 不决定什么

1. 不决定任何一臂升格 canonical（需独立升格包 + owner 听测）。
2. 不决定 A12 / L4 / D-A1。
3. 不决定 C++ 移植、ABI、runtime contract。
4. 不决定 tract 侧任何事项。
5. 不决定 store refit（§5.3 单独登记）。
6. 不修改任何既有阈值；§4 中标 `[PROPOSED]` 者按 D3 已获 principal 接受，其余保持既有。

---

## 9. 裁决记录（2026-12-06，principal）

| # | 决策项 | 裁决 | 落点 |
|:--|:--|:--|:--|
| D1 | 先源层还是直接 L4（AI-05） | **先源层** | §3、§5.2 |
| D2 | B 臂目标歌手/语料 | **yueding/012 + CLS 对齐集**（保持与既有盲包可比） | §3.3、§5.3 |
| D3 | G-SRC-2 用 ±1.5 dB 而非 ±1.0 | **接受，理由记录** | §4.1 |
| D4 | pressed-axis 先裁、SRC 后测 | **接受串行时序** | §5.2 |
| D5 | store refit 作前置 | **是（对任何条件化启用而言）**；本 DR 不做 LF 拟合，故不阻塞 Phase 0/1 | §5.3 |
| D6 | rev1 的 B/C 臂是否保留 | **否——违反 2026-10-24 ruling item 4**；改为 SRC-B/SRC-C 单机制串行 | §1.5、§3.2 |

---

## 10. 证据索引（已核实存在与字段）

| 文件 | 状态 | 用途 |
|:--|:--|:--|
| `yueding_012_render/lf_rd_scan_out.json` | 存在 3,728 B | H1−H2 族内现实；`within_tolerance=[]` |
| `yueding_012_render/lf_rd_scan_out_prerepair_archive.json` | 存在 3,721 B | te-step 修复前对照（best_rd 2.0） |
| `yueding_012_render/lf_rd_scan_rosenberg_ceiling_out.json` | 存在 3,730 B | Rosenberg 上限（best_rd 1.9，仍 0/13） |
| `dr2_v0_envelope_out.json` | 存在 1,343 B | 源谱表（P1 1/5） |
| `dr2_v0_ablation_out.json` | 存在 16,301 B | P0 5/5、P1 4/5、P2 0/7 |
| `a2_arm_b_stop_diagnostics_out.json` | 存在 4,424 B | STOP d_id 0.3056；HNR 16.97→8.36；solver d_id 0.0 |
| `pressed_axis_forensics_out.json` | 存在 6,064 B | te-step 0.6367；tail 反向 |
| `verify_source_aperiodic_out.json` | 存在 2,297 B，all_pass 7/7 | knobs 实现门 PASS（感知收益负另记） |
| `verify_hypopharynx_geometry_out.json` | 存在 2,580 B，all_pass 6/6 | geometry seam |
| `c1a_ablation_out.json` / `c1a_phase1_comparability_out.json` | 存在 | SOURCE_INSENSITIVE / TRACT_FARTHER |
| `listening_sessions/pressed_axis_p1/` | 12 文件齐备 | 待裁治理 session |
| `golden/render_baseline.json` | 存在 597 B，sha256 `29ca1635…`，PASS | 规范渲染钉 |
| `yueding_012_render/sample_learner_store.json` | 存在 6,520 B，schema v1，12 instances | store（refit 未做） |
| `docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md` | 存在 | arm-B 终止与仪器分层权威 |
| `docs/architecture/DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md` | 存在 | 三层源配置方法论（残差不得作验收） |
| `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md` | 存在 | residual-only 纪律、PRIME SUSPECT、改判记录 |

---

## 11. 版本与登记

| 项 | 值 |
|:--|:--|
| rev1 | 2026-12-06，PROPOSED |
| rev2 | 2026-12-06，**APPROVED**（principal ruling；含 12 条证据核实与 6 处纠正） |
| 生效范围 | §2.1；其余为记录 |
| 已同步 | `docs/status/DECISION_LOG.md`；`PROJECT_ARTIFACT_INDEX.md`（本轮登记）；`AGENTS.md` Change→check 行（改 `tract/source_model.py` → `verify_source_model.py` + `verify_render_golden.py`） |

---

## 12. 听测裁决登记 — pressed-axis（2026-12-06）

`listening_sessions/pressed_axis_p1/response.json`（listener 001，喇叭回放，≈40 dB SPL）已收。
`listening_collect.py` → `listening_collect_out.json`：**status = COLLECTED，complete = true，discard_recommended = false**；重复对 2 组（A/G、F/B）**mean |Δ| = 0.07**（丢弃阈 25.0）⇒ **会话内一致性 PASS**。

### 12.1 四个候选臂不可区分

A(legacy) / E(te-fix) / D(legacy+tail) / B(te-fix+tail)：7 维中 **5 维完全相同**（pressed 0、breathiness 0、tail 100、coherence 100、naturalness 80），tone 差 1 分，coda 全 70。排名 `[C,G,D,A,E,B,F]` 与评分自相矛盾（G≡A、F≡B 是同一 wav 的两份拷贝，却排在第 2 与第 4 / 第 6 与第 7）。⇒ **本会话不能在四臂之间作裁决**；te-step 修复与 tail release **对听感零可见**。

### 12.2 三个门与听者完全反转（本次会话的主要产出）

`analyze_listening_agreement.py`（`data_status = REAL`，n = 4）：

| 维度 | 计数 | 读法 |
|:--|:--|:--|
| pressed_phonation | fn = 4 | 门判 pass，听者 **4/4 判 fail**（0 分） |
| breathiness | fn = 4 | 同上 |
| tail_truncation | fp = 4 | 门 FLAG，听者 **4/4 判正常**（100） |
| coda_integrity | fp = 4 | 门 FLAG，听者 4/4 判基本正常（70） |
| tone_contour | tn = 4 | 一致 |
| coherence | tn = 4 | 一致 |

**4/6 维 agreement = 0.0 且方向相反。** 这不是功效不足（4/4 全部反转，不是 2/4），是**判据与感知不对齐**——正是 Post-C1A ruling 要求先做的那件审计。

### 12.3 由此产生的裁决

1. **S1.0 CLOSED。** pressed-axis：**不升格任何臂**，canonical 不变。轴本身 **OPEN** —— 压喉感在四种配置下同样存在 ⇒ 成因不在 te-step、不在 tail release。
2. **G-SRC-4（HNR/CPP Δ）由 SIGNAL 降为 ADVISORY。** 本会话已证 HNR 型门与本听者反向，不能作声质证据。
3. **新增 G-SRC-12（前置条件）**：任何机器代理（HNR / tilt / tail / coda）在某相位的刺激上若与听者 agreement = 0 或方向相反，该相位**不得**引用它作支持证据，只可记录。
4. **SRC-B 不再被 S1.0 阻塞**（canonical 未变，无叠加风险）；但 SRC-B 的听测必须把 `pressed_phonation` 作为**非退化项**，且不得用 §12.2 中被证伪的门自证。
5. 混淆登记：喇叭回放 ≈40 dB SPL、LUFS 靶 `PENDING_CALIBRATION`、单听者、同一首歌（不满足 spec §11 的 different-songs 要求）。对"臂间差异"功效低；对 §12.2 的反转不构成解释。

### 12.4 听者自述与声学对账（同日，听者补充）

听者补充原话：「真实人声全是 100 分，其他的缺陷基本一样，差异更多是音高或是否大声。」这不是补充意见，是**对本会话的定性读数**，必须与声学对账而不是与评分表对账。

证据：`analyze_pressed_axis_audibility.py` → `pressed_axis_audibility_out.json`（同一帧集、逐样本对齐、仪器已登记在文件内）。

| 量 | A legacy | E tefix | D legacy+tail | B tefix+tail | C 真人 |
|:--|--:|--:|--:|--:|--:|
| 1–2 kHz 占比 (dB) | −21.1 | −24.2 | −21.5 | −24.6 | −14.2 |
| 2–4 kHz 占比 (dB) | −24.3 | −33.1 | −24.7 | −33.5 | −12.5 |
| 4–8 kHz 占比 (dB) | −24.7 | −44.4 | −24.9 | −44.7 | −20.5 |
| 8–16 kHz 占比 (dB) | −27.3 | −45.9 | −27.6 | −46.4 | −22.4 |
| 全信号差分 vs A (dB) | — | −11.2 | −19.8 | −10.8 | — |
| 局域电平差 p95 (dB, 100 ms) | — | 3.1 | 5.4 | 6.0 | — |
| F0 差 p95 (st) | — | 0.21 | 0.01 | 0.23 | — |
| HF 包络爆发度 (dB, 2–8 kHz) | 11.5 | 12.8 | 12.8 | 13.3 | 16.2 |

**对账三条：**

1. **听者说「缺陷一样」——这在本会话的灵敏度下是必然的，不是发现。** te-fix 族（E/B）相对 legacy（A/D）在 1–16 kHz 低 9–21 dB（2–4 kHz −8.8、4–8 kHz −19.7、8–16 kHz −18.6），全信号差分 −11.2 dB；而 `breathiness` 评分 A/E/D/B **全为 0**、`naturalness` **全为 80**。⇒ **20 dB 的高频差没有移动任何一维评分。** §12.1 的"四臂不可区分"因此必须读作**仪器不敏感**，不能读作"差异为零"。
2. **听者说「差异是音高或大声」——「大声」有对应，「音高」没有。** 局域电平差 p95 = 3.1 / 5.4 / 6.0 dB（tail 臂 D 的局域电平差反而比 te-fix 臂大，与 tail 是局域改动一致）；F0 差 p95 ≤ 0.25 st，中位数 0.000 st。⇒ 可测量的唯一差异轴是**局域电平**；"音高"更可能是 20 dB 高频缺失造成的**明暗/音色位移**（暗 = 听感上更低），而非 F0。
3. **播放电平把判别带按到了听阈以下。** 按声明电平 ≈40 dB SPL 估算带级：4–8 kHz 处 A = 15.3 dB SPL、E = −4.4 dB SPL、真人 C = 19.5 dB SPL。⇒ E/B 的判别带整体低于听阈，legacy 也只是勉强可闻。**这不是"臂没差别"，是这个电平下差别听不见。**
4. **A 的高频不是咔哒。** HF 包络爆发度 A = 11.5 dB，无任何 >+20 dB 的爆发；te-fix 去掉的是**持续**高频（气声/噪声），不是伪迹。真人 C 反而最"爆发"（16.2 dB）。⇒ 不能用"te-fix 修掉了咔哒"来解释这个差。

**由此新增的裁决：**

> **2026-12-06 同日修正：** 下列 7/8/9 已被 **PERCEPTUAL AUTHORITY** 取代 —— G-SRC-13/14 降为建议、S1.1b 不再阻断 SRC-B、owner 试听即裁决。原文保留以追溯当时的推理。

6. **`breathiness` 维度饱和**（20 dB 高频改变 = 0 分变化），与 `pressed_phonation` 同处 **ADVISORY**，不得作门或裁决依据，直至换用可分辨的估计器。
7. **G-SRC-13（听测灵敏度）强制**：任何 session 必须内置 ≥1 条**预注册的已知不同锚点**，且该锚点必须被听者分开；否则该 session 的"无差异"结论作废。本会话缺此锚点，故其对"臂间差异"的判定**作废**（对 §12.2 的门反转判定不受影响——那是"门与听者反向"，不依赖灵敏度）。
8. **G-SRC-14（播放电平）强制**：LUFS 靶 `PENDING_CALIBRATION` 在下次听测前必须标定；未标定前所有听测结论只能记「电平未标定」。≈40 dB SPL 已证不足以暴露 4–8 kHz 的 20 dB 差。
9. **对 SRC-B 的含义（不改 SRC-B 设计）**：SRC-B 的机制（逐周期闭合/能量包络）恰好落在本会话**唯一**有对应信号的轴上（3–6 dB 局域电平），因此 SRC-B 的刺激强度必须 ≥ 该轴可辨阈，而**这个阈目前未知** ⇒ checklist 新增 **S1.1b 灵敏度标定**（用 ±6 dB 局域电平与 ±10 dB 4–8 kHz 的合成锚点先定阈），在标定前不得开 SRC-B 主实验。

---

## 附录 A — 本轮核实发现并纠正的 6 处（rev1 → rev2）

| # | rev1 说法 | 核实结果 | 处置 |
|:--|:--|:--|:--|
| A1 | 「谐波幅度消融 NOT PASSED」 | JSON `verdict` = **PARTIAL**（P0 5/5、P1 4/5、P2 0/7）；§6.10.3 的 gate 判词才是 NOT PASSED | §1.1 E1 双写，避免把"部分成功"读成"什么都没发生" |
| A2 | 「改判 `F2_REGION_SALIENCE_DEFICIT`」引 `dr2_v0_envelope_out.json` | 该 JSON 无此字符串；改判在 DR-2 §12.1 | 改引文档 |
| A3 | 「两次独立负结果」引 `verify_source_aperiodic_out.json` / `verify_hypopharynx_geometry_out.json` | 两者 `all_pass = true`（7/7、6/6）——**实现门 PASS** | 改为"实现门 PASS / 感知收益负"，负结果改引 Phase A 盲包 |
| A4 | 缺 C1-A | `SOURCE_INSENSITIVE__TRACT_COUNTERFACTUAL_FARTHER`（有界：0.82 dB 对比） | §1.1 E7/E8、§4.0、§4.2、§5.4 |
| A5 | G-SRC-4 引 E2-1「HNR −8.3…−11.1」 | 同实验内 arm A 的 HNR = **+16.97 dB**（另一仪器）；两者不可混 | §1.1 E5、§4.0 仪器分离："只比 Δ vs SRC-A 同仪器" |
| A6 | rev1 的 B/C 臂 = 拟合 LF + 逐周期变化 + 噪声 | 与 **TERMINATED arm B** 同身份，且**违反 ruling item 4**（不得同时引入 LF+变化+噪声） | §3.2 改为 SRC-B（仅时间结构）/ SRC-C（仅噪声相位），串行 |
| A7 | G-SRC-1 = "d_id ≤ 0.10" 作门 | ruling item 1：LPC d_id 超阈是 **flag**，不是自动失败；tract 权威是 solver + 哈希 | 拆为 G-SRC-1a/1b（STOP）+ 1c（FLAG） |
| A8 | G-SRC-3 tilt "−4.92 ± 0.35 dB/oct" | 扫描（dB/oct，H1..H20 回归）与 C0（LTS 500–4000 Hz，dB/kHz）给出不同数 | §4.0 固定仪器为 LTS dB/kHz，靶改为"Δ vs SRC-A" |

## 附录 B — 本 DR 不覆盖的既有空白（登记，避免被误读为已解决）

1. `hil_01_feedback_mapper.py` / `hil_03_guardrail.py` 有代码无 evidence → **HIL 未认证**（M5.2+M6.2 未认证）。
2. Track C 未开始；`G_singing` 分层验收缺 `G_word/G_syllable` 仪器（可用 `D:\Docs\CLS` 1,657 个 TextGrid 建）。
3. M6.0（MOS ≥0.5）未达；V4.1 九门未验收。
4. EP-15 Perception NO-GO（0.5 vs 0.8）未重跑 —— 任何质量宣称在它被正式重跑前无效。