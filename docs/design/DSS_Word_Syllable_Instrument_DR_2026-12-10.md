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
| 对齐 | SOFA 粤语 checkpoint（本机唯一可用：`D:\Docs\SOFA\ckpt\cantonese`）。~~MFA 粤语模型~~ —— MFA 3.3.9 官方仓无粤语声学模型；So et al. 2025 的粤语 MFA 模型是论文自建、不在本机（2026-12-10 实测） |
| 指标 | 边界误差 MAE / p95（ms）、音节数误差、onset/coda 命中率（容差窗口先测后定） |
| 真值 | 真实歌的**独立**边界参照（人工或非 SOFA 来源，见 §4）—— 现有 `yueding_441.TextGrid` 由 SOFA 产出，不能自评 |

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
- **V4 对齐**：真实歌上边界误差中位/p95 记录在案；超出 MFA 文献量级（So, Xu, Cao & Mok 2025）时降级为「仅音节数/事件级」。**若本机无独立边界参照，直接降级并记录理由**（2026-12-10 即此情形）。

**V1/V2 任一失败 ⇒ 仪器 INVALID，不得出 DSS 数值**；升级路径（约束解码 / 音素级评分 / 换识别器）后重跑 Step 1。

---

## 6. 已知失效模式（防线，不是假设）

| 风险 | 事实 | 防线 |
|:--|:--|:--|
| ASR 在短刺激上塌缩 | `nat_asr_validity_out.json`：真实音频也被识别成「嗯。」 | 只用**整句/整段**计分；短音节/单词不进 G_word 主指标 |
| 粤语 ASR 绝对水平低 | CantoASR 2025；Zhang 2025 在 Common Voice 50 h 上 CER 仍 16%+ | 绝不跨语种/跨仪器比较；只做同仪器相对比较，模型哈希入 evidence |
| 唱歌 ASR 更难（F0 拉长、旋律） | 文献与 VTL 结果均显示序列层困难 | real-vs-real 上限就是上限；上限低则如实报告「仪器不足」 |
| ASR 曾对 waveguide 被判无效 | 2026-10-30 ruling | 仪器只做诊断；不得写进验收门；结论必须与 owner 听测并列 |
| 对齐器在连读/粤语特有音段上弱 | So, Xu, Cao & Mok 2025：自建粤语 MFA 模型在元音边界与人工标注一致，连读与 checked syllable 仍难 | 对齐指标分级报告；不用对齐率单独判可懂度；无独立参照就不报边界 MAE（本机情形） |

---

## 7. 产物与边界

- **脚本（已执行）**：`DSS_project/measure_gword_calibration.py`（Step 1，只读数据）；`DSS_project/verify_gword_gsyllable.py`（Step 2 门）；`DSS_project/measure_gword_sequence_diag.py`（诊断，只读已有渲染）。
- **证据（已提交）**：`measure_gword_calibration_out.json`、`verify_gword_gsyllable_out.json`、`measure_gword_sequence_diag_out.json`（均含模型路径、权重 manifest sha、电池 sha、逐句行）。
- **不改**：`kl_renderer.py`、tract/source、几何、A12、Zbio、D-YUE-01、`dss_runtime.py`、C++；不新增 156-gate 验收门。
- **负结果**：仪器 INVALID 是一等公民结果，写进 DECISION_LOG，不掩盖。

---

## 8. Step 1 / Step 2 结果（2026-12-10 执行）

### Step 1 — 真实粤语演唱上的仪器校准

数据 `D:\Docs\target\yueding`（`yueding_441.wav`，`transcriptions.csv` 字/音素真值），按 SP/AP 切句得 **42 行 / 283 字 / 132.9 s**；Qwen3-ASR-1.7B（Cantonese，CPU，float32），每行两遍。

| 指标 | 值 |
|:--|:--|
| real-vs-real CER（micro） | **0.053**（mean 0.0631） |
| 打乱同句字序控制 | **0.774** |
| 换句真值控制 | 1.385 |
| 确定性（两遍逐字相同） | **42/42 = 1.000** |
| 白噪声控制 | 3/3 行都输出「系啊」，CER 1.0（不幻觉歌词） |

典型真实演唱错误：`那樣輕快` → `阳轻快`（CER 0.50）、`凝住眼淚` → `在今世看`（0.75）、`剪影的你輪` → `剪影的你轮廓`（0.20）。**真实演唱本身在整句层面几乎完全可识别**，与 S1.10 的单字坍缩形成对照——后者是短刺激/无辅音材料造成的。

### Step 2 — 门（随后冻结）

| 门 | 阈值（预登记） | 实测 | 结果 |
|:--|:--|:--|:--|
| V1 判别力 | 相对 ≥ 3× 且绝对 ≥ 0.15 | 14.6× / 0.721 | **PASS** |
| V2 余量 | real CER ≤ 0.20 | 0.053（距随机 0.947） | **PASS** |
| V3 确定性 | ≥ 0.95 行两遍一致 | 1.000 | **PASS** |
| V4 对齐层级 | 有独立边界参照才可用边界 MAE | 无（见下） | **DEGRADED → 事件/音节级** |

V4 降级理由（已实测，不是没做）：MFA 3.3.9 官方模型仓**不含粤语声学模型**（`mfa model download acoustic cantonese` 失败）；So et al. 2025 的两个粤语 MFA 模型是论文自建、不在本机；本机唯一粤语对齐器是 SOFA 的 `ckpt/cantonese`，而 `yueding_441.TextGrid` / `transcriptions.csv` 本身由 SOFA 产出，**不能给自己当参照**。故仪器只到「内容 + 事件/音节」层，不报边界 MAE。

**裁决：`G_word` 仪器 VALID**（`verify_gword_gsyllable_out.json`），可出诊断数值，不得作验收门、不得覆盖 owner 试听。

### 诊断 — 用已校准仪器复核 S1.13 的 A/B 音频

`measure_gword_sequence_diag_out.json`：7 条 phase-B 序列、两臂共 14 段，全部坍缩为 1 字（CER 1.0，len_ratio 0.333）。

**关键归因（新事实，纠正既有记录）**：`src_b_heldout_out.json` 的 `phase_b_sequence` 条目是 **纯韵母核**（`ui / aau / iu` 等），每段 450 ms、过渡 60 ms、**F0 恒为 385 Hz、无 onset/coda 音素**。因此目标歌词在该音频里**原理上不可识别**，0/7 是电池域的产物，不是渲染器缺陷的证据。这正是审计 §R2 的预测（内容承载在过渡/onset/coda，不在稳态元音谱）。

- **不变的**：SRC-B 的 A/B 负结果（两臂同域，11/11 同分）与 `LF_TEMPORAL_STRUCTURE_DEFICIT` 证伪。
- **必须改的**：「渲染器无法产出可懂序列」从未被测过；任何未来 G_word 声明都必须用**含真实 onset/coda 的整音节电池**、以本仪器计分。

### 诊断 2 — 整音节电池：渲染器一侧的数字（2026-12-10 补测）

`measure_dss_gword.py` 按 owner 裁决建「含 onset + nucleus + coda 的真实粤语整音节」电池，仅限 `render_sentence_runtime.build_sentence` 实际能产出的库存，用已冻结仪器打三臂（真实演唱 / DSS 渲染 / 同音节打乱）。

| 臂 | `yueding` 片段（n=6，有真实音频） | CLS 歌词片段（n=40） |
|:--|:--:|:--:|
| 真实演唱 | **CER 0.000**（6/6 全对） | — |
| DSS 渲染 | **CER 1.000**，6/6 坍缩为 1 字 | **CER 1.000**，39/40「嗯」、1/40「但系」 |
| DSS 打乱 | **CER 1.000**，6/6 坍缩 | **CER 1.000**，40/40 坍缩 |
| 文本信息增益（perm − dss） | **0.000** | **0.000** |

证据：`measure_dss_gword_yueding_out.json`、`measure_dss_gword_cls_out.json`。渲染音频本身健康（1.35 s、peak 0.80、RMS 0.163、非静音、无 NaN）；2–10 音节 × 150/300 Hz 探针同样全部坍缩为 1 字。

**读数**：在渲染器**能产出**的材料上，其输出与「音节顺序打乱」对照不可区分（无可测文本内容），而同一批真实片段为 0.000、真实整句演唱为 0.053。**仅诊断**，不是门、不替代试听。

**范围限制（引用时必须带上）**：渲染器只覆盖 `yueding` 音节 token 的 **52.5%**（163/305）、CLS 歌词 token 的 **40.4%**（7723/19134）。缺：塞擦音 z/c、擦音 s/f、边音 l、**全部** `ng` 声母、入声韵尾 p/t/k、yu/oe 韵母。故上述 1.000 是在**可渲染子集内部**测的，不是「缺音被罚分」，而是当前库存下的最好情况。

**顺带记录的缺陷**：`tools/jyutping.py` 把 `ng` 声母映射为 `"?"`，而 `build_sentence` 会抛 `unsupported onset: '?'`（`NASAL_PLACE` 只有 m/n/ŋ），本地 player 遇到「我 / 眼 / 屋」这类音节会失败，`"ma1 nei5 hou2"` 例子测不到。

---

## 8c. 未决问题（需 owner 决定，不阻塞已完成部分）

1. 是否把「整音节电池」扩到**全库存**（z/c/s/f/l、入声尾、ng 声母）——那需要先扩渲染器的物理库存（新阶段，需 Research Audit + 单机制 + 回退 + 试听）。
2. 是否要第二 ASR 读者（只作一致性，不作门）？
3. G_tone 是否纳入 v1 主报告，还是留到序列归因阶段？

---

## 8d. 诊断 3 — 元音层（2026-12-10 补测，`measure_vowel_identity.py`）

三层仪器，各自先校验再用：

| 层 | 仪器 | 校验 |
|:--|:--|:--|
| 几何 | FDTD 参考传递函数，输入是运行时**实际**喂给波导的 44 段面积（`a44_of`） | 均匀管闭式 491.4/1474.3/2457.1 Hz → 491/1474/2457 |
| 真实演唱 | LPC 16 kHz / order 18 / 25 ms | 合成脉冲串元音 F0=220：平均 \|ΔF1\| 34 Hz、\|ΔF2\| 55 Hz |
| 渲染 | 只用 200 Hz 频带能量 | **不对渲染做 LPC**：F0=220 时谐波间距（220 Hz）大于 F1–F2 间距，估计值会跟着 F0 走（220 Hz→704 Hz，120 Hz→501 Hz）。先前渲染侧 0/10 的 LPC 身份结果即此假象，撤回 |

**结论 1（反演是忠实的）**：`a44_of()` 精确复现冻结的 geo-lib **zh** 锚点 `LEGACY_ZH_VOWELS`，最大绝对误差 **8 Hz**。

**结论 2（目标是另一语言的元音空间）**：对 D-YUE-01 规范的 **PolyU** 中位数：

| 元音 | 声道 F1/F2 | PolyU F1/F2 | ΔF1 | ΔF2 | 向内收缩 |
|:--|:--|:--|--:|--:|:--:|
| a | 637 / 1494 | 1037 / 1469 | −400 | +25 | 否 |
| e | 552 / 1483 | 642 / 1874 | −90 | **−391** | 是 |
| i | 493 / 1593 | 259 / 2670 | +234 | **−1077** | 是 |
| o | 583 / 1333 | 598 / 936 | −15 | **+397** | 是 |
| u | 459 / 1310 | 313 / 872 | +146 | **+438** | 是 |

**五个有锚点元音的 F2 跨度：声道 283 Hz vs PolyU 1798 Hz（压缩 6.4×，平均 |ΔF2| 466 Hz）**。这正是 `pcf1_yue.json` 里登记的 `a/i/u/o keep the B-b-04 archetype blends`；`oe`/`yu` 有锚点但运行时**根本没有库存**。

**结论 3（渲染器在这一层不是缺陷）**：13/13 个韵母的渲染主能量带落在自身几何 F1 的 ±300 Hz 内，渲染忠实复现（已压缩的）几何。对一位真实粤语歌手（`yueding`）：Lobanov 归一后 F1/F2 最近邻身份 **3/11**（chance 0.091），F2 Spearman 0.57、F1 0.67。

**对 1.000 CER 的归因**：F2 只有 283 Hz 的分离度，五个元音就是同一个声学类；ASR 无论时长/声母/韵尾如何都无法从中恢复文本。内容电池坍缩为单一填充字因此发生在**渲染器上游的元音身份目标**，这也解释了 S1.10 的核-only 电池为何同样 0/7。

**记录的开放问题（未回答）**：同一求解器下的教科书 /i/ 管（17.5 cm、3 cm²、13 cm 处 0.3 cm² 收缩）给出 285/1535/2477，对 PolyU 的 259/2670 仍低约 700 Hz。单一构型不能证明上限，但差距大到必须先排除**结构性**成因（声道长度/收缩模型），再声称重推目标即可闭合。

---

## 9. 登记

- Owner 裁决 1：2026-12-10（「先做仪器+诊断，口径诊断后再定」）。
- Owner 裁决 2（同日，**闭合上面的口径问题**）：「物理优先和整体好听不是矛盾，极致的物理基础上可以建立起整体好听，整体好听依然是目标，但保持项目架构，并不完全排斥架构外的构件。」→ 目标 = 整体好听（耳朵裁决）；路径 = 物理到极致；架构保持；架构外构件逐案裁决、不预先排斥。
- Step 1/2 执行：2026-12-10，结果见 §8 / §8 诊断 2；DECISION_LOG 同日两条。
- 诊断 3（元音层）：2026-12-10，`measure_vowel_identity.py` → `measure_vowel_identity_out.json`；结论见 §8d。几何反演对 zh 锚点忠实（≤8 Hz），但对 PolyU 粤语锚点 F2 跨度压缩 6.4×；渲染器 13/13 跟随自身几何。DECISION_LOG 同日第三条。
- 与 SRC-2026-12 的关系：S2.0 / SRC-C **不启动**；SRC-B 的 REJECT 与 `LF_TEMPORAL_STRUCTURE_DEFICIT` 证伪不变。
- 相关：`docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`、`docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md`。
