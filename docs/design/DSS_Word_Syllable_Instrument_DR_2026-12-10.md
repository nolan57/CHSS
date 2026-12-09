# Decision Record — G_syllable / G_word 仪器（measurement track）2026-12-10

- **Date:** 2026-12-10
- **Status:** **APPROVED by owner（2026-12-10 路线裁决）** —— 「先做仪器+诊断，目标口径诊断后再定」。本文档只授权**测量轨道**；不授权任何源层/渲染改动，不启动 SRC-C（S2.0 仍为 "eligible, not started"）。
- **Inputs (binding):**
  - `docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`（强制前置审计；方法层全是先作，仪器属适配）
  - `docs/status/DECISION_LOG.md` 2026-12-09 SRC-B REJECT 条目（`LF_TEMPORAL_STRUCTURE_DEFICIT` 已证伪）
  - 2026-10-30 ruling：ASR-based acceptance **permanently retired** for the waveguide path（54 条件域差证据）；PERCEPTUAL AUTHORITY：owner 耳朵是裁决
  - `DSS_Research_Audit_…` §R3：**不自研可懂度指标**；DR2 v2.5 §5.13：仪器未审计不得作为判定依据
- **Experiment identity:** `MEAS-2026-12`（G_syllable / G_word 校准轨道）
- **Scope:** Python 分析脚本 + evidence JSON；不改 `kl_renderer.py` / tract / source / 几何 / A12 / Zbio / D-YUE-01；不进 156-gate 验收套件。

---

## 0. 一句话裁决

> 在给「序列可懂度」记任何数字之前，先证明**仪器本身**能在真实粤语演唱上工作：用一条有完整字/音素级真值的粤语歌校准 ASR 与对齐器，测出 real-vs-real 上限；只有上限足够高（有 headroom）且能区分真歌词与打乱歌词，仪器才算 VALID。仪器永远只是**诊断**，不是验收门。

---

## 1. 为什么要这一步（不是又一个假设）

SRC-B 的教训是「臂与旋钮都不是瓶颈，测量才是」：

| 证据 | 说明 |
|:--|:--|
| `src_b_asr_entry_out.json` | SRC-A / SRC-B 两臂 7 条序列全部 0/7，转录塌成单字 —— **无法区分是渲染塌陷还是识别失败** |
| `nat_asr_validity_out.json` | 同一 ASR 在**真实**音频上也出现「嗯。/你。/光明。」等塌缩 → 识别器本身在这些短刺激上不可靠 |
| `real_singing_bench`（2026-10-03） | 已有真实演唱参考集，但为 **Mandarin**（OpenSinger），不能直接当粤语仪器校准 |
| `p7_asr_gate_out.json` | path-⑦ 立过同类「仪器先行」先例（real-vs-real 上限不达标即不得出结论） |

结论：**G_word/G_syllable 的第一步是仪器有效性（real-vs-real），不是给 DSS 打分。**

---

## 2. 决策

- **D1（顺序）** 测量轨道先于任何新源层/渲染臂；SRC-C 保持未启动，仅作完备性臂。
- **D2（形态）** 仪器 = **强制对齐 + 内容计分 + 声调轮廓**的组合，全部用现成工具/模型；不自研指标（审计 R3）。
- **D3（权限）** 仪器为**诊断仪器**：不得作为验收门、不得覆盖 owner 试听、不得单独宣称 PASS/FAIL。2026-10-30 的 ASR-retirement 继续有效。
- **D4（校准先行）** 在校准完成、门在证据上冻结之前，**不得**用该仪器给任何 DSS 渲染出可引用的 G_word/G_syllable 数值。
- **D5（冻结）** 校准电池（真实歌 + 控制项 + 切分规则 + 打分归一化）在任何被测渲染生成之前冻结并记录 sha256；提交用显式 pathspec。

---

## 3. 仪器定义

### 3.1 G_syllable — 音节/边界层

| 项 | 定义 |
|:--|:--|
| 输入 | 渲染音频（16 kHz 单声道重采样）+ 已知字/音素序列 |
| 对齐 | MFA 粤语模型（首选）与/或 SOFA（仓库已在用，`D:\Docs\CLS\.sofa_batch_logs`） |
| 指标 | 边界误差 MAE / p95（ms）、音节数误差、onset/coda 命中率（容差窗口先测后定） |
| 真值 | 真实歌的 TextGrid（人工/半自动，见 §4） |

### 3.2 G_word — 词/内容层

| 项 | 定义 |
|:--|:--|
| 输入 | 渲染音频 + 真值歌词（繁体字） |
| 识别 | Qwen3-ASR-1.7B（Cantonese，主）；可选第二读者（Whisper-large-v3 或 paraformer）只作一致性报告 |
| 计分 | **CER**（字级，主）与 WER（词级，次）；归一化规则（繁简、标点、SP/AP、儿化/助词变体）在校准期冻结 |
| 控制 | **打乱歌词控制**（长度匹配、字表相同但顺序打乱）+ **静音/噪声控制** |
| 指标 | 真实歌 CER、控制 CER、差值（discriminability）、两次运行一致性 |

### 3.3 G_tone — 声调层（v1 可选，先测量不设门）

| 项 | 定义 |
|:--|:--|
| 输入 | 对齐后的音节 F0 轨迹 |
| 指标 | 每音节 F0 轮廓与目标字调（六调）的 cent 偏差、方向命中率 |
| 备注 | 依赖 `yue_identity` 声调表；只报告，不在 v1 设阻塞门 |

---

## 4. 校准数据（本地已核实）

| 数据 | 位置 | 内容 | 用途 |
|:--|:--|:--|:--|
| **粤语真实演唱（全标注）** | `D:\Docs\target\yueding\` | `yueding_441.wav`（≈3.5 min）+ `transcriptions.csv`（`word_seq` / `word_dur` / `ph_seq` / `ph_dur`，含 SP/AP）+ `yueding_441.TextGrid` + `yueding_441.txt` | **real-vs-real 主参考**；字/音素级真值齐全 |
| 粤语真实演唱（未核对标注） | `D:\Docs\target\yueding\yueding_other.wav`（95 MB） | 无已核对文本 | 仅作稳健性旁证，不进主指标 |
| CLS 粤语歌词对齐 | `D:\Docs\CLS` | **1,656 TextGrid + 1,653 txt**，`.sofa_batch_logs`；**本机未发现对应音频**（扫描全盘无 `1984-01_000.wav`） | 将来若音频到位可扩充；现在不能作音频真值 |
| 普通话真实演唱 | `DSS_project\real_singing_bench\` | 7 clips（real + dss），带歌词/音素 | 仅跨语言方法对照，**不作粤语有效性证据** |
| 合成 oracle | 现有 DSS 渲染 + 冻结电池 | 已知输入文本 | 上限/下限的对照，校准后再用 |

---

## 5. 校准协议（两步，门在第二步冻结）

### Step 1 — 测量（本文档授权，无门）

1. 冻结校准集：`yueding_441` 全曲 + 按句切分（用 `word_dur` 的 SP/AP 段落自动切句），记录切分 manifest 与 sha256。
2. 跑真实音频的 ASR（全曲 + 逐句），计算 CER（真值 vs 识别），重复 2 次验确定性。
3. 跑**打乱歌词控制**与**噪声控制**，计算同一指标。
4. 跑对齐器（MFA/SOFA）在真实歌 TextGrid 上的边界误差。
5. 输出 `measure_gword_calibration_out.json`（逐句行 + 汇总 + 模型名/版本/权重哈希）。

### Step 2 — 冻结门（Step 1 之后，单独提交）

以实测 real-vs-real 上限为参照注册门，至少包含：

- **V1 敏感性**：`CER(real)` 必须显著优于打乱控制（相对改善 ≥ 3×，且绝对差 ≥ 0.15）；否则仪器不具备区分内容的能力。
- **V2 余量**：`CER(real)` 必须低到能看见 DSS 的退化（若 real 已接近随机，仪器无 headroom）。
- **V3 确定性**：两次运行逐句相同（或差异 ≤ 1 字）。
- **V4 对齐**：真实歌上边界误差中位/p95 记录在案；超出 MFA 文献量级（So/Xu/Cao 2025）时降级为「仅音节数/事件级」。

**V1/V2 任一失败 ⇒ 仪器 INVALID，不得出 DSS 数值**；升级路径（约束解码 / 音素级评分 / 换识别器）后重跑 Step 1。

---

## 6. 已知失效模式（防线，不是假设）

| 风险 | 事实 | 防线 |
|:--|:--|:--|
| ASR 在短刺激上塌缩 | `nat_asr_validity_out.json`：真实音频也被识别成「嗯。」 | 只用**整句/整段**计分；短音节/单词不进 G_word 主指标 |
| 粤语 ASR 绝对水平低 | CantoASR 2025；Zhang 2025 在 Common Voice 50 h 上 CER 仍 16%+ | 绝不跨语种/跨仪器比较；只做同仪器相对比较，模型哈希入 evidence |
| 唱歌 ASR 更难（F0 拉长、旋律） | 文献与 VTL 结果均显示序列层困难 | real-vs-real 上限就是上限；上限低则如实报告「仪器不足」 |
| ASR 曾对 waveguide 被判无效 | 2026-10-30 ruling | 仪器只做诊断；不得写进验收门；结论必须与 owner 听测并列 |
| 对齐器在连读/粤语特有音段上弱 | So/Xu/Cao 2025：元音边界尚可，连读与 checked syllable 仍难 | 对齐指标分级报告；不用对齐率单独判可懂度 |

---

## 7. 产物与边界

- **脚本（计划）**：`DSS_project/measure_gword_calibration.py`（Step 1，只读数据）；后续 `verify_gword_gsyllable.py`（Step 2 门）。
- **证据**：`measure_gword_calibration_out.json`（含模型路径、权重 sha、电池 sha、逐句行、汇总）。
- **不改**：`kl_renderer.py`、tract/source、几何、A12、Zbio、D-YUE-01、`dss_runtime.py`、C++；不新增 156-gate 验收门。
- **负结果**：仪器 INVALID 是一等公民结果，写进 DECISION_LOG，不掩盖。

---

## 8. 未决问题（需 owner 决定，不阻塞 Step 1）

1. 若 V2 余量不足（真实歌 CER 过高），是否授权获取 WenetSpeech-Yue 或其它粤语语料扩充校准集？
2. 是否要第二 ASR 读者（只作一致性，不作门）？
3. G_tone 是否纳入 v1 主报告，还是留到序列归因阶段？

---

## 9. 登记

- Owner 裁决：2026-12-10（「先做仪器+诊断，口径诊断后再定」）。
- 与 SRC-2026-12 的关系：S2.0 / SRC-C **不启动**；SRC-B 的 REJECT 与 `LF_TEMPORAL_STRUCTURE_DEFICIT` 证伪不变。
- 相关：`docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`、`docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md`。
