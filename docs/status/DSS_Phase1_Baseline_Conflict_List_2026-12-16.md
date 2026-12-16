# DSS Phase 1 收口：基线 / 听测指引 / 冲突清单 / 统一指标（2026-12-16）

> 状态：**ACTIVE (Phase 1 closure record)**。本文档只整理已存在证据与 owner 已记录裁决，不宣布新的感知通过，不改变代码/载波/golden。
> 权威上位：`docs/rulings/DSS_Development_Charter.md`（原则 1/7/8、§4.1、§5 Phase 1 出口）。裁决记录位置：`docs/status/EXPERIMENT_LOG.md`；决策日志：`docs/status/DECISION_LOG.md`。

## 1. 目的（Phase 1 出口）

按章程 §5 Phase 1，本阶段的出口是：

- 给出当前基线；
- 给出听测指引；
- 给出冲突清单；
- 给出统一指标；
- 连同 owner 已认可的裁决状态，形成可复现基线。

本文件把以上五项收在一处。后续任何进入正式路径的声音变化，仍按 §4.1：假设/机制/基准 → 实现 → 自动检查 → owner 听感裁决 → 记录；只有 ACCEPT 才进正式路径/可触发 golden re-bless（并写明原因）。

## 2. 当前基线（可复现）

| 项目 | 基线值 | 证据 |
|:--|:--|:--|
| 规范句子路径音色 | 女声 L3 载波 `a/e/i/o/u`，身份长度 0.145 m（D-YUE-03，owner ACCEPT/matched） | `DSS_project/pcf1_yue_l3_female.json`，`DSS_project/render_sentence_runtime.py`（`canonical_a44_of` + `CANONICAL_TRACT_LEN=0.145`），`docs/status/DECISION_LOG.md` 2026-12-12 (f) |
| 非 a/e/i/o/u 韵母（句子路径） | 回落到 zh geo-lib 侧形（`a44_of`），但在 0.145 m 句子路径长度上渲染 | `render_sentence_runtime.canonical_a44_of`；R-9 包 |
| 其他路径/默认 | `a44_of` / `LAT_RATE` / `kl_renderer.DEFAULT_PARAMS["tract_len"]` / `TractWaveguide` 默认仍 0.175 m（研究路径共享，历史实验按其测量长度成对） | `DSS_project/render_sentence_runtime.py`，`DSS_project/kl_renderer.py`，`AGENTS.md` |
| Golden | `df02d6d4485a6872`（D-YUE-03 预期声音变化后重祝福） | `DSS_project/golden/render_baseline.json`，`DSS_project/verify_render_golden_out.json` |
| Golden after C1 adoption (2026-12-16) | `1efb985abe9a6de8` | R-10 owner ACCEPT; C1 compound-final trajectories; decision log 2026-12-16. This Phase-1 baseline row above is the pre-adoption snapshot. |
| 快速门禁（最近本地通过） | smoke 8/8，contract 7/7，golden PASS，`verify_yue_l3_female_carriers` 10/10 | `DSS_project/verify_smoke_out.json`，`DSS_project/verify_contract_out.json`，`DSS_project/verify_render_golden_out.json` |
| 合同要点 | C3 = 残差形式 `y_final = y_dsp + alpha*v` + 声明上限（`A12_RESIDUAL`，值非策略锁）；C5 = 载波+身份长度成对；C1/C2/C4/C6/C7 仍为硬锁 | `docs/engineering/DSS_Engine_Contract.md`，`DSS_project/verify_contract.py`，`DSS_project/verify_smoke.py` |
| 主路径/冻结 | Route-B B-b 采纳；D6/D7 19→44；`PHN_DIM=58`；Zbio `7fbbc64d3ae38b54`；D-YUE-01 粤语主身份 | `AGENTS.md`，`VERIFICATION_CRITERIA_INDEX.md` |

## 3. Owner 已认可/已记录的裁决状态

来源：`docs/status/EXPERIMENT_LOG.md`（R-1…R-9）。

| 记录 | 状态 | 级别 | 含义 |
|:--|:--|:--|:--|
| R-1 stop acceptance | DEPLOY（会话级） | session-level ranking | 部署头栈+齿龈重调；不宣称自然度 PASS |
| R-2 /i/ anchor | ACCEPT | matched | 2710 Hz 听感上比 3121 Hz 更像 /i/（n=2 锚点离散） |
| R-3 /a/ length | ACCEPT | partial | 0.150 m 更像 /a/；仍有距离 |
| R-4 /a/ retarget | ACCEPT | matched (direction) | anchor 方向真实；L0 不可作为采纳单元 |
| R-5 prior ladder /a/ | ACCEPT | matched | L3 与 L0 几乎一样， plausibility 听感成本可忽略 |
| R-6 prior ladder all five male vowels | ACCEPT | matched | L3 作为官方方案的听感基础 |
| R-7 female default voice | ACCEPT | matched（D-YUE-03 adopted） | 女声 L3 载波被采用为句子路径规范音色 |
| R-8 sentence-level adopted voice | MIXED | mixed | block 1 元音：L3 vs adopted 无差别、清晰准确（ACCEPT/matched）。block 2 句子：before/after 无差别，但句子难辨（UNDECIDED/not matched）= **无 D-YUE-03 回归，但句子可懂度未确立** |
| R-9 eight compound finals @0.145 m | MIXED / no blanket adoption | mixed (per-final) | L0≈Prior；current 更像：ei,ai,aau；L0/Prior 更像：eoi,ou,au；都不像（L0/Prior 相对略近）：ui；都不像：iu。**不批量采纳** |

## 4. 听测指引（给 owner / 后续试听包）

1. **裁决权**：owner 的耳朵是唯一感知裁决（原则 1）。数值门禁是 STOP/SIGNAL，不是“好听”证明。
2. **裁决记录**：每次听测写入 `docs/status/EXPERIMENT_LOG.md`（新块 R-N+1，不改旧块）并同步证据 JSON 的 `owner_verdict`；字段至少含 `date/by/decision/level/question/answer/answer_original/scope`。
3. **判定词**：`ACCEPT` / `REJECT` / `UNDECIDED`；`level` 用 `matched` / `not matched` / `partial` / `mixed` 等如实描述，不虚构等级。
4. **比较方式**：优先 labelled A/B / ABAB（方向问题）或按协议的盲听；响度共享/归一化；写明刺激构造（静态核/轨迹/句子、F0、长度、是否含 onset/coda/tone glide）。
5. **禁止**：不把 MOS、N>=5 面板、ASR 误差或 band-delta 当作 owner 裁决的替代阻断项（除非 owner 新裁决）。
6. **通过含义**：只有 ACCEPT 的对象可进入正式路径；若涉及规范音色/渲染结果变化，需单独提交并重祝福 golden 且写明原因。

## 5. 冲突清单（当前真实矛盾/缺口）

| ID | 冲突/缺口 | 证据 | 影响 | 处理方向（不预判采纳） |
|:--|:--|:--|:--|:--|
| C-01 | 句子难辨，但 D-YUE-03 前后无差别 | R-8 block2（UNDECIDED/not matched） | 句子可懂度上限未确立；不是载波回退 | 作为独立可懂度问题处理；不要回退 D-YUE-03；后续候选必须单独句子级/音节级听测 |
| C-02 | 复合韵母静态核表示不足 | R-9 分裂 + `build_sentence` 对复合 final 单一静态几何；静态核 0.145 m 重拟合不可批量采用 | `ui/iu` 三臂都不像；eoi/ou/au 仅相对偏好；ei/ai/aau 当前更像 | 换**表示/机理**（动态轨迹/时变几何）候选集；不再做同类静态核扫参 |
| C-03 | 8 个复合韵母仍是 zh 侧形在 0.145 m 播放 | R-9 + DECISION_LOG 缺口 #1 | golden 句子含 `ei/ou`，其身份仍非女声 L3 采纳件 | 逐 final 证据后再决策；不得批量写入 carrier |
| C-04 | `/a/` `/e/` 与女声锚点偏移 | DECISION_LOG 缺口 #2（105/149 Hz，L3 边界） | 音色仍可改进，但已被 owner 接受方向 | 仅在新证据+听测驱动下处理，不 silent 阈值放宽 |
| C-05 | C++/默认渲染长度仍 0.175 m | DECISION_LOG 缺口 #3，AGENTS “C++ engine still hard-codes…” | C++ 不能播规范女声音色；研究默认与规范路径分离 | 工程迁移需单独计划/验证；不可顺手改默认 |
| C-06 | R6/R7 女声 source 变体在 0.16 m | DECISION_LOG 缺口 #4 | source 层与 identity 载波长度轴未统一 | 单独裁决/证据 |
| C-07 | `ng` onset 映射/渲染器清单缺口 | AGENTS / brief 注册缺口 | 词/句覆盖不足，影响可懂度与诊断 | 需 DR + 消融 + 听测；不与音色采纳混做 |
| C-08 | 62 处 write_text 历史缺陷 | 已机械修复（DSS_project `465cf22`） | 旧门禁曾可能“算完崩溃” | 已修；后续新代码保持 `Path(...).write_text` |

## 6. 统一指标

### 6.1 裁决分层

- **STOP**：合同/硬锁失败即停（几何、PHN_DIM、Zbio、D-YUE-01、确定性、golden、连续 buffer、KAN arith_u、仓库卫生）。A12 数值不再是 STOP（仍受 C3 形式+声明上限检查）。
- **SIGNAL**：可测信号（formant delta、band delta/corr、投影误差、runtime 等），只作诊断/比较，不冒充裁决。
- **JUDGMENT**：owner 听感 ACCEPT/REJECT/UNDECIDED（唯一感知权威）。

### 6.2 当前使用的客观诊断量（非裁决）

| 指标 | 用途 | 备注 |
|:--|:--|:--|
| `verify_smoke` / `verify_contract` / `verify_render_golden` | 工程/合同/基线漂移 | STOP 级工程门禁 |
| formant delta Hz / rel error | 载波/梯子拟合偏差 | R-4~R-7/R-9 证据 |
| 200 Hz band mean|delta| dB + corr | 听测包方向性诊断 | R-9/R-8 载波距离；不是通过标准 |
| 19-node projection max|delta| / ratio | 表示可写回性 | 几何合同兼容性证据 |
| ABX/识别率/CER/错误率 | 诊断仪器 | 不直接等于可懂度/好听 |

### 6.3 禁止误用

- 不以 `band_delta` 小就宣布“通过”；不以 `formant` 达标就宣布“好听”。
- 不以 MOS/N>=5/ASR 作为阻断 owner 裁决的门槛（除非 owner 新裁决）。
- 不把“候选收敛”写成“采纳”。

## 7. Phase 1 出口判定

Phase 1 的文档出口满足：

- 基线：已固定（§2）。
- 听测指引：已固定（§4）。
- 冲突清单：已显式化（§5，含 R-8/R-9）。
- 统一指标：已分层（§6）。
- owner 裁决状态：已登记（§3 / EXPERIMENT_LOG）。

未解决但已命名的问题（C-01/C-02/C-03/C-07）进入后续方法/表示工作；它们不回滚已采纳的 D-YUE-03。

## 8. 下一步（受章程约束）

1. 为复合韵母动态表示写 DR/候选集（先假设/机制/变量/证据/停止条件，再代码）。
2. 产离线试听证据包（不改 pcf1/renderer 默认/golden/合同硬锁）。
3. owner 听测后再决定是否进入采纳 DR；任何规范音色变化需 ACCEPT + golden 重祝福说明。
