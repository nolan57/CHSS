# Decision Record — 源层解冻与源模型替换（Source Layer Unfreeze / Source-Model Substitution）

- **Date:** 2026-12-06
- **Status:** **PROPOSED — 待 principal 裁决。本文件不授权任何代码改动，不宣称任何 gate 通过。**
- **Freeze Exception requested:** **FE-SRC-01**（体例沿用 FE-AE-01）
- **Parent architecture:** v3.0 四层因果栈 / v4.0 Plan §4.3–§4.4；Route-B（B-b）音素→几何→L3 物理元音；`tract/waveguide.py`（44-seg KL）+ `tract/source_interface.lf_flow_f0t_rd`（rd=1.1 canonical）
- **Preceding decisions (binding):** DR-2 Constrained Learning Residual（residual-only；identity/F0/formant/boundary 冻结）；Source-Filter Rendering Quality Audit（arm B STOP）；Speaker-Conditioned Glottal Source Modeling（设计件，未执行）；Sample Learner Step 4（设计稿，未写实现）；Hypopharynx + Aperiodic Source DR（源层 knobs 两次独立负结果）；Pressed-axis DR（te-step 修复 + tail release，听测待裁）
- **Scope note:** Python-first。C++（`cpp/`、`runtime_contract.h`、EP-13）、tract 几何、D6/D7、A12/ALPHA_MAX、L4/m6_flowmatch、PCF 身份向量、G2 store 数值，**本 DR 一律不动**。C++ 移植在候选配置被正式升格之前不授权。

---

## 0. 一句话裁决请求

> 请求把冻结对象从「LF-RD 单脉冲族」精确改为「源层可替换」，允许在**同一 seam** 后接入一个**新的源生成器**（A/B/C 三臂预注册，default = LFRD ⇒ 规范渲染 byte-identical），以便检验现有证据指向的唯一未检验假设：**源的时间结构（逐周期闭合/能量包络）+ 噪声成形，而非声道或几何，是当前音质缺口的载体。**

---

## 1. 为什么需要这次解冻：证据链

### 1.1 归因台账（全部来自已提交证据，非本 DR 新增测量）

| 步骤 | 证据 | 结论 |
|:--|:--|:--|
| DR-2 Phase 0 | `dr2_v0_envelope_out.json` | 原判 `EXCITATION_SPECTRAL_COLLAPSE` 被复检**改判**为 `F2_REGION_SALIENCE_DEFICIT`；906 Hz「坍缩」主要是取峰仪器伪影 |
| 谐波幅度消融 | `dr2_v0_ablation_out.json`（`dr2_v0_ablation.py`） | **NOT PASSED**；决定性对照：FLAT 与 CAL 的 F2 带峰位**相同** ⇒ 峰位由 tract 决定，源幅度搬不动 |
| B7 带宽诊断 | DR-2 §14 | **BANDWIDTH_NORMAL** —— 「the tract side is now fully exonerated on all three registered parameters」 |
| 波导损耗 | B2/B3 等增益；Phase B C-arm 0/8 | 排除 |
| 词级可懂 | DR-2 §12 P2 | CAL 0/7、PROD 0/7；两者都是「uniform sustained-vowel percept」 ⇒ 缺的是**时域结构**，不是静态频谱形状 |
| 主嫌登记 | DR-2 §12 fallback item 6 | **PRIME SUSPECT: LF source signal definition** —— 静态正弦堆「carries no glottal-pulse temporal structure (no per-period closure/energy envelope, no consonant onsets)」 |

### 1.2 rd 扫描：现有源族自身的天花板

`yueding_012_render/lf_rd_scan_out.json`（owner GO 2026-11-01，13 步，rd 0.8–2.0）：

| 量 | 现有 LF-RD 族 | 真人目标 | 差 |
|:--|:--|:--|:--|
| **H1−H2** | **17.58 – 18.83 dB** | **10.75 dB**（tol ±1.0） | **+6.8 … +8.1 dB** |
| `within_tolerance` | **`[]`（0/13）** | — | 族内无解 |
| 频谱倾斜 | −4.65 … −4.80 dB/oct | −4.92 dB/oct | 0.1–0.3（**已对上**） |
| HNR proxy | 11.3 – 11.4 dB（平坦） | — | rd 不是该轴的旋钮 |

**读法：倾斜已经对上了，差的只有低阶谐波平衡（H1 vs H2）。** 这不是「斜率没调好」，是**声门脉冲的形状/闭合过程**缺席。族内 13 个点全部落空，且 R12 已裁该轴不可分辨 ⇒ **继续调 rd 已被证伪，不是未试。**

### 1.3 两次独立负结果：knob 策略已被证伪

| 轮次 | 范围 | 结果 |
|:--|:--|:--|
| R7 / R8（README :631） | 源层 knob 组合 | 负结果，首类证据 |
| Phase A（2026-11-02，全曲盲包） | `asp_oq_mod` 预设 / `jitter` / `shimmer` / closure+js | 排名 **E(base) > D > C > B > A**，全部判分相同；**所有源 knob 均不优于基线**，jitter+shimmer 垫底 |

⇒ **本 DR 不得再提「再加一个 knob」。** 要动的是**模型族**，不是参数档位。这与 DR-2「residual-only、机制不许接管」是同一纪律的另一侧。

### 1.4 所以冻结的到底是什么

不是「源」，而是「**LF-RD 单脉冲族作为唯一源实现**」。要检验 1.1 / 1.2 指向的假设，必须能**换族**；换族在现状下是 freeze violation。这就是 FE-SRC-01 的全部内容。

---

## 2. 裁决请求（逐字，FE-AE-01 体例）

### 2.1 Permitted（仅此范围）

1. 在 `tract/source_interface.py` 引入 **`SourceModel` 协议**（`u(t) → 激励波形`），并把现有 `lf_flow_f0t_rd` 作为**其中一个实现**注册进去；**默认实现不变**。
2. 新增一个**源生成器实现**（§3 的 B/C 臂），其输出作为 KL 的激励输入；**不改变 KL 内部、不改变几何、不改变 F0 轨迹所有权**。
3. 源生成器**内部**允许：逐周期闭合相位建模、周期能量/包络成形、OQ 门控送气、受语料约束的 cycle-to-cycle 微变化与噪声成形、按目标歌手条件化的少量参数（沿用 Sample Learner 的 4 维口径：`rd / airflow / output_gain / aspiration`，可扩展但需在 §3 登记）。
4. 一个 **A/B 臂开关**（沿用 `te_step_legacy` 先例），默认关闭新臂。
5. 伴随的**离线拟合脚本**（Sample-Learner 式 L-BFGS / 逆滤波 + LF 拟合），只在拟合期运行，不进渲染路径。

### 2.2 Prohibited（明确禁止）

- tract 几何：`a19` / `a44` / B-spline 系数 / 44-seg 面积 / `epilarynx_warp` / `piriform_branch_areas`（几何侧一律不动；epilarynx 的候选升格是**另一条**待裁事项）。
- D6/D7 表示、`GeometryAdapter`、`pcf1_canonical_phonemes.json`、D-YUE-01 的 7 个元音身份锚点。
- A12 / `ALPHA_MAX` / `m6_flowmatch.py` / L4 任何通道（含 D-A1 的 mel 域补全与 NSF vocoder）。
- F0 轨迹所有权、时长、共articulation 参数、`PhonemeState` 语义、`energy` 字段含义。
- 输出级归一化、`EVENT_GAIN`、辐射模型、`source_gain_t` 的重新解释（FE-AE-01 的语义保持原样）。
- **跨层补偿**（EP-15 的 FORBIDDEN 条款仍有效）：不得用高层（L4）去掩盖 L3 源层的缺陷。
- C++ 移植、ABI 冻结、G2 store 数值覆写（refit 需单独登记，见 §5.3）。
- 以「拟合残差下降」作为任何验收依据（Speaker-Conditioned §IV 的明令）。

### 2.3 继承 DR-2 §1 的硬约束（不可协商）

> identity（发音身份）、**F0**、**formant positions**、**phoneme boundaries** 由物理链提供；学习/新源只允许补**源层**这一段的残差与结构。

本 DR 的 B/C 臂因此**不是波形残差**（那是 DR-2 / D-A1 的地盘），而是**源生成器**。

---

## 3. 设计：一条 seam，三个臂

### 3.1 Seam（唯一改动点）

```text
build_*_trajectory  ->  meta / LF 参数
                          |
                   SourceModel (protocol)          <- 新增协议，仅此一处
                     |-- LFRDModel        (默认；= 现有 lf_flow_f0t_rd，byte-identical)
                     |-- FittedLFModel    (B 臂)
                     |-- StructuredModel  (C 臂)
                          |
                          v  u(t)
                   TractWaveguide (44-seg KL)      <- 不动
                          |
                          v
                        y_dsp
```

- 默认走 `LFRDModel`，其输出必须与今日 `lf_flow_f0t_rd` **逐样本相等**（由 G-SRC-0 强制）。
- `golden/render_baseline.json` 在**默认路径下不得移动**；移动即视为违规，不是「重新 bless」。

### 3.2 三臂（预注册）

| 臂 | 内容 | 目的 | 来源 |
|:--|:--|:--|:--|
| **A** | 现有 `lf_flow_f0t_rd`，rd=1.1，canonical | 基线，唯一允许的对照 | 现状 |
| **B** | 目标歌手条件化的 LF 拟合（逐歌手一份 source configuration；三层：身份 / 条件 / 周期） | 检验「族内无解」是否只是「参数不可达」 | Speaker-Conditioned §I/§III |
| **C** | B + **受语料约束的逐周期时域结构 + 噪声成形**（闭合相位、周期能量包络、OQ 门控送气、cycle-to-cycle 微变化） | 检验 DR-2 的 PRIME SUSPECT：缺的是时间结构 | Speaker-Conditioned §IV.C；Hypopharynx 的 `asp_oq_mod` 作为**组件**复用 |

**纪律：** `jitter` / `shimmer` 只能作为 C 臂配置的**组成**进入，**不得单独成臂**（Phase A 已单独证伪）。

### 3.3 泛化（强制）

拟合集与验收集必须按 **pitch / vowel / tone / coda / register** 留出；`held-out` 清单在拟合前冻结并写入 evidence。**拟合集上的波形重建误差不是验收指标。**

---

## 4. 预注册 gate（**全部为 PROPOSED，需 principal 批准后方可执行；当前无任何结论**）

> 阈值凡标 `[PROPOSED]` 者均为本 DR 提议，**不是既有门槛**；批准前不得据此宣称通过或失败。

| Gate | 判据 | 阈值 | 状态 |
|:--|:--|:--|:--|
| **G-SRC-0** 默认不变 | A 臂输出与今日 `lf_flow_f0t_rd` 逐样本相等；`verify_render_golden.py` PASS 且 hash 不动 | bit-exact | 既有机制，直接沿用 |
| **G-SRC-1** 身份守卫 | 音频侧 LPC `d_id(B/C vs A) <= 0.10`（沿用 arm-B STOP 门槛）；且落在 EP-11 观测带内（0.0017–0.0086）为佳 | <=0.10 | **既有门槛**（Source-Filter Study §12.3） |
| **G-SRC-2** 低阶谐波 | H1−H2 进入 10.75 ± 1.5 dB | ±1.5 dB | `[PROPOSED]`（tol 由 ±1.0 放宽 0.5，需批准；理由：单帧估计器已登记误差） |
| **G-SRC-3** 倾斜不退化 | `tilt` 保持 −4.92 ± 0.35 dB/oct | ±0.35 | `[PROPOSED]` |
| **G-SRC-4** 噪声/周期性 | HNR 与 CPP 相对 A 臂改善 >= 3 dB（E2-1 审计：渲染 −8.3…−11.1 dB vs 自然 +4.4…+4.9 dB） | >=3 dB | `[PROPOSED]` |
| **G-SRC-5** 共振峰不漂移 | 同几何下 F1/F2/F3 相对 A 臂 <= 10 Hz | <=10 Hz | `[PROPOSED]`（防源偷偷改声道） |
| **G-SRC-6** 确定性 | 同 seed bit-identical；A17 契约（`Var(f0|seed)<5c`、`Var(timing|seed)<1 ms`） | 全满足 | 既有机型（V4.1-09） |
| **G-SRC-7** 性能 | 源层不使整链 RTF 劣化 >10% | <=10% | `[PROPOSED]` |
| **G-SRC-8** 入口四门 | Gate 0 自检 >=80% -> Gate 1 词识别 >=0.85 -> Gate 2 快速听 >=0.70 | 按 Entry Spec 顺序 | **既有门槛**（`Rendering_Quality_Experiment_Entry_Spec`） |
| **G-SRC-9** 正式面板 | N>=5 ATTESTED，识别率 >=0.70 或预注册改进目标 | 按 EP-14 模板 | **既有门槛** |

**读法约束（重要）：** G-SRC-2/4 是**信号证据**；G-SRC-8/9 是**判定权**。机器指标不得单独定义「更好听」，与 v4.0 §4.5 的反循环条款一致。

---

## 5. 判定权、时序与依赖

### 5.1 判定权

按 2026-11-03 的治理仪器升级：`listening_sessions/` 的 Perceptual-Gated 协议 session 是**唯一 accept authority**；machine-proxy 仅为佐证 SIGNAL；owner 听测可推翻机器（R12 `verdict_correction` 先例）。

### 5.2 时序（不得并行堆叠）

1. **Pressed-axis 判决必须先落。** `listening_sessions/pressed_axis_p1/` 待裁；其结果决定 te-step 与 tail-release 是否进 canonical。在它落地前，本 DR 的 B/C 臂**只许 build + measure，不许进 canonical**。
2. 之后才允许本 DR 的 A/B/C 盲包。

理由：两个变更叠加时，任何感知差异都无法归因 —— 这正是 B1p55 归因（频带 vs posture）用掉的教训。

### 5.3 依赖：G2 store 已「过期」

te-step 修复使 `G2 store` 的 thetas 名义上对旧映射拟合（DR §9.2：「refit deferred — comb target shifts」）。**本 DR 的 B 臂拟合必须以 refit 后的 thetas 为前提**；refit 作为**单独登记**的步骤，不在本 DR 内授权。

### 5.4 与 CHIMERA 的关系（记录排除项）

已考虑并**排除**「换用 CHIMERA 的 FDTD 声道」作为本问题的解：其可替换对象是 **tract**，而 B7 已经把 tract 三个参数全部排除。FDTD 只在「源-声道非线性耦合」假设成立时才成为候选，且那需要**先**有源层变更造成的耦合证据。CHIMERA 在本 DR 中的合法位置只有：Language 层参考实现、判据架构捐赠者（`compare <run>` 范式）。

---

## 6. 回滚与不变性

- 新臂默认关闭；关闭时全链 byte-identical（G-SRC-0）。
- A/B 开关沿用 `te_step_legacy` 的 registered-switch 体例；开关状态写入 evidence，不写入 audio metadata。
- 任何 gate 意外翻转 → STOP，不解释、不重跑掩盖。
- 若 B/C 均未过 G-SRC-2 / G-SRC-8：记录为**一等公民负结果**（源族替换假设被证伪），本 DR 关闭，不得再以 knob 形式复活。

---

## 7. 历史证据标注（强制）

本 DR 执行前产出的全部听测证据标注为 **「Historical Evidence — Pre-Source-Model-Substitution」**，包含：E1/E2 系列、L6 DVI/JUI、EP-15 的 C3_new 0.5、pressed-axis 之前的全部盲包。它们仍作为**旧刺激**的档案有效；**不得**与替换后的刺激交叉解读。

---

## 8. 本 DR 不决定什么

1. 不决定任何一臂升格为 canonical（那需要独立的升格包 + owner 听测）。
2. 不决定 A12、L4、D-A1 的任何改动（各自独立 DR）。
3. 不决定 C++ 移植、ABI、runtime contract（EP-12 不变）。
4. 不决定 tract 侧任何事项（含 epilarynx 的候选升格、piriform 的负结果处置）。
5. 不修改任何既有阈值；§4 中 `[PROPOSED]` 项在批准前不存在。

---

## 9. 待 principal 裁决的决策项

| # | 问题 | 本 DR 的建议 |
|:--|:--|:--|
| D1 | 是否授权源层替换（FE-SRC-01），还是直接跳到 L4 完整训练（AI-05）？ | 先源层。理由：L4 的职责是「补人类质感」，而 DR-2 已证明当前缺口是**周期结构缺席**；L4 补不了「不存在的闭合过程」，且 A12 与 P-c 双上限下 L4 无法解释 6.8–8.1 dB 的 H1−H2 缺口 |
| D2 | B 臂的目标歌手与语料选谁？ | 沿用 yueding/012 的参考歌手 + CLS 对齐集，以保持与既有盲包可比 |
| D3 | G-SRC-2 的 ±1.5 dB 是否接受（相对既有 ±1.0）？ | 接受并记录理由；否则 0/13 的族内现实会让 gate 恒失败 |
| D4 | 是否接受「pressed-axis 先裁、本 DR 后测」的串行时序？ | 接受；并行会使归因不可解 |
| D5 | G2 refit 是否作为本 DR 的前置条件？ | 是；否则 B 臂拟合目标本身就是错的 |

---

## 10. 证据索引（既有，全部已提交）

| 文件 | 用途 |
|:--|:--|
| `yueding_012_render/lf_rd_scan_out.json` | H1−H2 族内现实（17.58–18.83；`within_tolerance=[]`） |
| `yueding_012_render/lf_rd_scan_out_prerepair_archive.json` | te-step 修复前的 rd 权威（对照） |
| `yueding_012_render/lf_rd_scan_rosenberg_ceiling_out.json` | Rosenberg 参数化上限被证伪 |
| `dr2_v0_envelope_out.json` / `dr2_v0_ablation_out.json` | Phase 0 改判 + 消融 NOT PASSED + FLAT 对照 |
| `a2_arm_b_stop_diagnostics_out.json` | arm B STOP（d_id 0.3056 > 0.10） |
| `pressed_axis_forensics_out.json` | te-step 0.64x 峰值台阶；tail 反向 |
| `listening_sessions/pressed_axis_p1/` | 待裁的治理仪器 session |
| `verify_source_aperiodic_out.json` / `verify_hypopharynx_geometry_out.json` | 源层 knobs 的两次负结果与 geometry seam |
| `docs/architecture/DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md` | B/C 臂的方法论与三组对照（§IV） |
| `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md` | residual-only 纪律与 PRIME SUSPECT 登记 |
| `docs/design/DSS_Renderer_Freeze_Exception_Amplitude_Envelope_DR_2026-10-06.md` | FE 体例（FE-AE-01）与 `source_gain_t` 语义 |

---

## 11. 版本与登记

| 项 | 值 |
|:--|:--|
| 草案 | 2026-12-06，PROPOSED |
| 生效条件 | principal 书面批准 FE-SRC-01 + §4 阈值 |
| 批准后需同步 | `docs/status/DECISION_LOG.md` 一条；`PROJECT_ARTIFACT_INDEX.md` 登记；`AGENTS.md` 的 Change→check 表加一行（改 `tract/source_interface.py` → `verify_source_aperiodic.py` + `verify_render_golden.py`） |