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

**记录的开放问题（未回答）**：同一求解器下的教科书 /i/ 管（17.5 cm、3 cm²、13 cm 处 0.3 cm² 收缩）给出 285/1535/2477，对 PolyU 的 259/2670 仍低约 700 Hz。单一构型不能证明上限，但差距大到必须先排除**结构性**成因（声道长度/收缩模型），再声称重推目标即可闭合。**→ 已由 §8e 回答：是目标/标定成因，不是结构上限。**

---

## 8e. 诊断 4 — F2 可达性：粤语元音空间在晶格**内**（2026-12-11 补测，`analyze_vowel_f2_reachability.py`）

§8d 的开放问题在问「结构成因还是目标成因」。问之前必须先修掉两个测量缺陷，否则答案无意义：

| 缺陷 | 本轮修正 |
|:--|:--|
| 目标是 `yue_identity.vowel_anchor` = `prototype.median`，而它的 `n` 只有 **2**（一男一女两条录音）。/i/ F2：男 2219、女 3121、中位数 **2670** —— 没有哪条声道在 F1 259 处有 2670 Hz | 改用**同性锚点 + 配对声道长度**（男 0.175 m、女 0.145 m） |
| 先前的自由 44 段 ES 在 /a/ /e/ 上根本没离开起点，那些臂测的是优化器 | 10 参数平滑族（3 cm² 中性管 × 全局尺度 × 8 个高斯收缩，共享宽度），Powell，3 起点，201 点搜索网格；每个解再在 2001 点复测 |

**仪器**：`tract.ref_fd_solver.reference_tract_transfer`（渲染器对标同一求解器）。201 点搜索网格与 2001 点读数在五个认证面积上**≤ 0.4 Hz** 一致。对照臂从远端起点（`front` + `back` 启发式，不是答案）拟合冻结的 **zh** 目标，5/5 落在 F1/F2 **≤ 18 Hz**（F3 ≤ 56 Hz）——所以别处的未命中不是优化器。

**结果**（对同性 PolyU 锚点，三起点最优，2001 点复测）：

| 臂 | 长度 | F1/F2 在 60 Hz 内 | 最差 F1 | 最差 F2 |
|:--|--:|:--|--:|--:|
| 对照（冻结 zh） | 0.175 m | **5/5** | −7（/o/） | −18（/i/） |
| 池化中位数（此前文档比较的对象） | 0.175 m | 3/5 | **−285**（/a/） | **−282**（/i/） |
| 男声锚点 | 0.175 m | 4/5 | −65（/a/） | +19（/u/） |
| 男声 /a/ 改 **0.150 m** | 0.150 m | **5/5** | −1 | 0 |
| 女声锚点 | 0.145 m | **5/5** | −50（/a/） | +19（/a/） |

男声 /a/ 的残余误差是**长度**效应，不是形状上限：同一拟合剖面在 0.150–0.175 m 间平移只让 F1 变 19 Hz，而在 0.150 m 重优化得到 **889.1 / 1328.1 / 2598.2 Hz** 对 **890 / 1328 / 2599** —— 三个共振峰都在 1 Hz 内。即五个有锚点元音在成人声道长度范围内全部可达（`summary.reachable_f1f2_all = true`）。

**F2 不是天花板**：把 F1 锁在目标 ±50 Hz 内最大化 F2，五类分别到 **1990–3581 Hz**，而最大目标是 2670 Hz。其中两次跑共享同一个免罚 F1 窗口却给出 1990 与 3581 —— 说明这个跨度是优化盆地的方差，不是物理；这些数字是**下界**，任何低于最大值的靶点都落在族像内。

**长度单独救不了**（`analyze_vowel_length_scaling_out.json`）：固定认证形状只改长度，F2 精确按 1/L（0.175 → 0.125 m：观测比 **1.400**，纯 1/L **1.400**）；但要把 F2 推到锚点所需的长度是男 /i/ 0.126 m（此时 F1 变 687 Hz，目标 243）、/u/ 与 /o/ 要 0.26–0.30 m —— 都不在任何成人范围内。**缺的自由度是形状，而形状可达。**

**这不能授权什么**：命中的剖面在生理上极端（男 /i/ 沿声道 3.4 → 0.089 → 9.2 cm² 单调收缩再外扩），正是 Aktosun 的非唯一性（审计 R-B）。本轮是**可达性**证明，不是重推：不得把这些面积交付，不得把「命中 2670 Hz」当验收数字（审计 R-D，锚点 `n = 2`）。交付物仍是审计第 3 步：敏感度函数重推（Story 2004/2006、Kaburagi 2013、Panchapagesan & Alwan 2011）+ 以**认证面积**为正则中心，并报告未约束自由度。F3 是每个臂的残差（男 /i/ −243、女 /e/ −233、池化 /o/ −831），但男 /a/ 在 0.150 m 上 F3 差 0 Hz —— 所以本轮也没有证明 F3 上限；那是下一个单因子实验，不是结论。

**裁决后果**：（1）审计第 2 步的分支「44 段平面波晶格无法表达粤语点元音」**不成立**，不需要改几何族、架构或任何冻结契约；（2）缺口是**标定/重推**问题，且两侧都有界：zh 形状是 283 Hz 跨度的原因，而同一晶格能表达男声 1446 Hz / 女声 2261 Hz 的 F2 跨度；（3）声道长度成为显式交付参数（0.145–0.175 m，男 /a/ 0.150 m），改运行时长度属于**引擎**变更，需要单独裁决，不属于目标重推；（4）同一缺口在 2025 年 P1.0 门证据里已经存在且从未被解读：`verify_p1_0_primitive_out.json` 的 `vowel_anchor_check`，`AcousticState` 对 M+F 锚点 e2 最大 **1112 Hz**（/i/）。

## 8f. 诊断 5 — 审计第 3 步：敏感度函数重推（2026-12-11，`analyze_vowel_retarget.py`）

审计第 3 步要求「以认证面积为基线、用敏感度函数重推、报告未约束自由度」。执行方法：`u = ln A`（44 段），中心差分 `dF/du`（步长 0.01，501 点建 Jacobian、2001 点验证），Gauss–Newton，正则 `λ‖D2 u‖²`，λ 从最平滑档 0.1 依次下试，固定运行时 17.5 cm。五个男声目标都在 λ=0.1（最平滑档）收敛；两次完整运行的拟合数字在打印精度内一致。

**结果（男声，0.175 m）**：五元音 F1/F2/F3 全部命中，最大相对误差 0.064 %、最大绝对偏差 **1.6 Hz**（/u/ 的 F3），F2 跨度 1445.7 Hz 对目标 1445.8 Hz。完整对照表见 `docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md` §8.1。

**两条可达性保留项被降级为族限制**：（a）F3 也命中（max |ΔF3| 1.6 Hz）⇒ §8e 的 F3 残差是 10 参数族的限制，不是晶格限制；（b）44 段自由时五个男声锚点在 **0.175 m** 全部命中 ⇒ 长度不是共振峰可达性约束，§8e 的「男 /a/ 需 0.150 m」是族限制。但这不是保留 0.175 m 的解剖学理由：0.175 m 下的 /a/ 解用 **0.47 cm² 的声门端收缩**换取 F1，和真正的 0.150 m 喉位不是同一件事。长度从此是发音/感知与引擎问题，不是共振峰问题。

**代价与可辨识性**（本轮真正的结论）：

- 重推剖面都在面积上下限内（无段触底/触顶），但 max/min 面积比 **17–25**（认证形 3.3–6.9）：/a/ 在声门端收缩（0.47 cm² @ 0.6 cm）而在口腔侧张到 7.9 cm²；/i/ 是大咽腔（8.6 cm² @ 6.6 cm）+ 长窄前腔，最小点 0.38 cm² @ 12.9 cm；/u/ 从 9.7 cm² 单调收到 0.39 cm² 唇收缩；仅 /e/ 温和（`du_l2` 2.59）。声学有效、解剖边缘，正是审计 R-B 的告诫。
- 3 个方程 vs 44 个面积 ⇒ 秩 3、**41 维零空间**；沿零空间 15 % 面积扰动只改共振峰 ≤0.03 %。用三个结构不同的起点（认证形、±22 % 平滑扰动、几何均值平管）重解 /i/，三者都回到 **243 / 2219 / 3119**，两两 `du_l2` 最大 **2.35**（≈10× RMS 面积），最小面积在 0.38–0.51 cm² 间移动。
- ⇒ **F1–F3 不识别声道**；共振峰匹配不能认证几何。第 3 步的产物是**解族**，族内选点必须靠外部发音先验 + owner 试听（第 4 步），不能靠共振峰误差最小。

**状态**：仅证据/提案；未改 pcf1/引擎/渲染/golden，未 bless；女声组未跑（需 0.145 m 单独一轮）。owner 于 2026-12-12 决定先**试听**（见 §8g），长度策略仍与共振峰解耦。

### 8g 诊断 5 的下一步：A/B 试听包与 owner 判定（2026-12-12）

`audition_vowel_retarget.py` 建了五元音「认证面积 vs 重推面积」的 A/B：同一运行时、同一 `build_sentence`、同一 F0/包络，只覆盖进程内 `_a44_cache`，故引擎/pcf1/golden 不受影响；两个音区（150/300 Hz）、每刺激 3 个 token、共享增益、另有 ABAB 交替文件。诊断只做一件事：确认渲染的频带**变化量**与两个几何的 FDTD 传递函数变化量方向一致（r = 0.748–0.977，10/10），即音频确实携带新声道。

**owner 判定（已写入证据）**：ACCEPT / `level: matched` —— retarget 比 current 更像粤语元音，且 **300 Hz 比 150 Hz 更清晰**；无反向 SIGNAL 门。范围是**目标方向**（PolyU 锚点在元音层是有效感知目标），不是这些面积函数——§8f 的生理代价（max/min 17–25）仍在，未采纳任何剖面。canonical 音区 ~340 Hz，故更清晰的那一档正是出货音区；后续元音试听默认 300 Hz。

耳朵无法分辨 41 维零空间成员（沿零空间 15 % 扰动改 F1–F3 ≤0.03 %），所以未解问题不变：**生理合理的声道能否到达这些锚点、残差多大**。这使此前被否决的发音先验臂重新成立（此前没有证据说明方向对）。若先验约束后残差小 → 得到一个耳朵认可的合理解，可作为几何提案；若残差大 → 落在审计 §6 的证伪条件（可达集由非平面波成分决定），是要单独裁决的架构层结论，不是调参。证据 `audition_vowel_retarget_out.json`；审计 §8.2。

### 8h 生理先验阶梯与复听判定（2026-12-12，`analyze_vowel_prior_retarget.py`）

§8g 只授权**目标方向**；未解问题是「生理合理的声道能否到达这些锚点、残差多大」。本轮把 44 段全自由的 L0（§8f）逐步加上发音先验，每级从认证形与上一级两起点拟合取最优（同一乐器、同一目标、同一 0.175 m）：

| 级 | 假设 |
|:--|:--|
| L0 | 44 段全自由（§8f） |
| L1 | 解剖包络：咽腔 index 5–22 ∈ [0.6, 5.5] cm²，全管 ≤ 8 cm²（认证最大 6.23） |
| L2 | L1 + 声门孔径 ∈ [0.5×, 2×] 认证值（声门随发声/音区变化，冻结不合理；设界合理） |
| L3 | L2 + 声门以上最窄点落在该元音发音带（e,i→31–36；o,u→16–22 或 39–43；a 无口腔收缩，不约束） |
| L4 | L3 + 声门完全冻结（严格对照，**非候选**） |

**结果（收敛判据，2026-12-12 修正后；max |ΔF1,F2,F3| Hz）**：L0 2.2 / L1 2.6 / L2 2.6 / **L3 2.5** / L4 90.1；L3 五元音全部 **≤1 %**，相对残差实际全部 **≤0.13 %**（最差 /i/ 0.127 %，其次 /a/ 0.11 %、/o/ 0.094 %、/u/ 0.051 %、/e/ 0.033 %；最大绝对残差 /o/ F3 2.5 Hz）。**一个生理合理的声道就能到达全部五个男声锚点**，L0 的 1.6 Hz 不是必需的。

**修正（同日、采纳之前）：旧数字是迭代预算，不是解剖**。首轮固定 **6 步**，而步长在 log-area 上被 `MAX_STEP = 0.30` 限制，难行只能爬（女声 `/u/` L0 要约 50 步才到自身最优，6 步时差 **159 Hz**）。因此旧记录的 L1 75.2 / L2 16.4 / L3 16.4 / L4 100.8 Hz（含「/o/ +85.9」）**撤回**。脚本改为**停止判据**：`converged`（相对残差 <1e-3）、`stalled_no_gain`（12 步内相对改善 <2 % ⇒ 约束边界）、`budget`（80 步上限，如实上报，不静默接受），并返回**最佳迭代**；每行带 `fit_stop`。此判据下 **25 行中 24 行收敛**，唯一边界行是 L4 `/a/`。

**代价（必须写明的限制）**：冻结声门（L4）只把 **/a/** 推到 **+90.1 Hz** 并让 15/44 段顶到 8 cm² 口腔上限、判 `stalled_no_gain` ⇒ **/a/** 的 F1 仍部分由喉部参数承担，这一行是阶梯里唯一的真边界；「/o/ 也依赖冻结声门」的说法**撤回**——收敛后 /o/ 冻结也只差 2.3 Hz。L3 的 /a/、/o/ 只轻触 8 cm² 上限，最大残差是 /o/ F3 2.5 Hz。L3 ratio 13–19 仍高于认证 3.4–6.9，但现在是「窄口腔收缩 + 宽咽腔」（/i/ 咽腔 5.5 → 齿龈 0.30；/u/ 咽腔 5.97 → 唇 0.32；/o/ 咽–软腭 0.60 宽槽 + 圆唇 0.74；/a/ 声门 0.46 + 咽腔 0.60 + 口腔 8.0），是真实元音的比例，不再是 L0 的「塌咽腔 + 爆口腔」或单调长管。朝向已核实：`tract/ref_fd_solver.py` 写明 index 0 = 声门端，故 §8f 的位置标签正确。**女声对照**：0.145 m 下 `/u/` L0 需 ~36–52 步收敛（6 步 158.9 Hz 是纯预算假象），`/a/` L1 在第 15–17 步判 `stalled_no_gain`、残差锁在 **5.3 %**（步长 ~0.22 振荡）——那是短声道的真解剖边界，不是算术。

**复听（F0 300 Hz，三臂 current / L0 / L3，同一运行时，只换进程内 44 段面积）**：prior vs retarget 平均差 0.66–2.85 dB（/o/ 最大），prior vs current 6.1–18.3 dB。**owner 判定：ACCEPT / `level: matched` ——「L3 和 retarget 几乎一样，但都比 current 更像」**，无反向 SIGNAL 门。即**生理合理化的代价在耳朵分辨率之下**。该包用首轮（6 步）L3 构建；修正后的 L3 是同族另一迭代，最大声学差 14.0 Hz（/a/ F3）、其余 ≤2 Hz，JSON 保留实际听到的剖面与残差，判定不重开。

**状态**：L3 是**候选**，不是采纳的几何——低/后元音仍用受限声门孔径，/a/、/o/ 仍顶口腔上限，锚点 `n=2` 精度未改善。未改 pcf1/引擎/渲染/golden，未 bless；女声组仍需自己的 0.145 m 一轮。把它写进 canonical 并改变出货声音是另一层决定，需独立 DR + golden 重 bless + 相应门。审计第 3/4 步闭环，走的是「残差小 → 耳朵认可的合理解」分支，不是架构层证伪。证据 `analyze_vowel_prior_retarget_out.json`、`audition_vowel_prior_out.json`；审计 §8.3。

### 8i 采纳裁决与执行计划（2026-12-12，owner）

**裁决**：L3 升为**正式方案**；**女声组成为项目默认发声**。即：选点规则（解剖包络 + 受限声门孔径 + 口腔收缩位）成为受认可的选点方式；出货的 canonical 元音几何改为**女声 L3 剖面 @ 0.145 m**，男声 L3 剖面作为同一 DR 下记录的**男声档（非默认）**保留。此前那条「41 维解族、族内选点需外部先验」的限制不变——正式的是**规则 + 具体剖面**，不是自由族。

**为什么不是立即改 pcf1**：本步之前只有男声数字；先采纳男声、再切女声会造成两次无法解释的出货声音状态。执行顺序固定为：

1. 女声 L1–L4 阶梯 @ 0.145 m（`analyze_vowel_prior_retarget.py --sex female`；女声 `/i/` 的 F3 锚点在 registry 中缺失，故 `/i/` 只拟合 F1/F2，不做插补）。
2. 女声三臂试听 @ 300 Hz（current / 无约束 / L3），owner 判定 ACCEPT/REJECT/UNDECIDED + `level`；判定写入证据 JSON。
3. 一次性的采纳提交：
   - 女声 L3 的 44 段面积写入 yue 元音载体（按既有 D-YUE-02 通道；不动 `pcf1_canonical_phonemes.json` 的 geo-lib 身份与冻结字段）。**可行性已证（男声，收敛修正后）**：`analyze_l3_a19_representability.py` 在 19 节点 B 样条空间内做有界对数最小二乘投影，重建 `a44 = clip(B @ a19, 5e-6, 2e-3)` 后五元音仍全部 ≤1% 目标（最大 **6.2 Hz**，/i/ F2；逐段最差投影比 **1.225×**，/i/）——冻结的 D6/D7 19→44 契约与 Amendment-1 载体检查不需要改，也不需要 schema 决定；女声阶梯产出后同法复核；
   - canonical 运行时声道长度 0.145 m（`kl_renderer` 的 `tract_len` 默认 / 运行时传参路径，二选一按最小契约改动定；C++ 镜像若有同一常量则同步）；
   - `verify_render_golden.py --bless` 记录**有意的声音变化**，提交 `golden/render_baseline.json`；
   - 受影响门：`verify_contract`、`verify_render_golden`、`verify_smoke`，以及 yue 身份门（`verify_yue_p1` §21 / P1-0，若锚点或几何读数受影响）。
4. 女声默认由此在出货路径成立；男声档保留为配置/证据，不做默认。

**载体落点（实现约束，2026-12-12 侦察）**：出货句子路径 `render_sentence_runtime.a44_of()` 只读 `pcf1_canonical_phonemes.json`（Mandarin geo-lib、单一性别），而 D-YUE-02 的 `pcf1_yue.json` 目前只覆盖 `oe`/`e`（扁平字段 `a19_cm2`/`a44_cm2`，非 `components.<v>.geometry` 嵌套）；`kl_renderer` 默认 `tract_len=0.175`；C++ `runtime_contract.h` 不含声道长度常量（只有 `target_language`/`sample_rate`），故长度改动**无需 C++ 镜像**。因此「女声默认」= (a) 把 a/i/u/o 的女声 L3 `a19`/`a44` 加入 yue 载体（新成员，带非 certified 产源：L3 拟合、目标、残差），(b) 句子路径的元音查找改为 yue-first（无 yue 成员时回落到 canonical），(c) canonical 长度默认 0.145 m。**不**改 zh 的 `LEGACY_ZH_VOWELS` 冻结 oracle，也不把 PolyU 用作 Mandarin 目标（D-YUE-01）。

**未决（必须单独裁决，不随本步 silent 改）**：既有女声 **source** 层（R6/R7，`render_female_ab.py` 以 0.16 m 声道渲染）与新的 0.145 m 女声 **identity** 几何不是同一轴。0.16 m 的 LTAS/气声匹配是在旧长度上调的；把它直接搬到 0.145 m 会让两层失配。本 DR 只改 identity/canonical 长度，不动该 source 层的参数与 0.16 m 渲染路径；二者如何合并（重调 0.16 参数 / 把 source 层迁到 0.145 / 保持两层可选）留给下一步裁决。

**回滚**：采纳提交可整体 revert（pcf1/yue 载体、长度默认、golden baseline 同时回到上一版）；无冻结契约变更，回滚不需要新 DR。**不改**：`PHN_DIM=58`、19→44、A12、Zbio、D-YUE-01、SRC-B 结论。

**证据**：`analyze_l3_a19_representability_out.json`（19 节点可表达性，男声已出、女声待出）；**待补**：`analyze_vowel_prior_retarget_female_out.json`、女声试听 JSON、采纳提交 + 重 bless 的 `golden/render_baseline.json`。DECISION_LOG 2026-12-12 (d)。（三项均已于同日补齐，见下。）

**执行结果（2026-12-12，D-YUE-03；DECISION_LOG (f)）**：已采纳，落在规范句子路径上。

- **女声阶梯 + 19 节点可表示性**：L0 命中全部五个女声锚点（max 1.8 Hz）；L3 下 `/i o u/` ≤3.2 Hz，`/a/` 差 **104.9 Hz**、`/e/` 差 **149.4 Hz**，均判 `stalled_no_gain`——L3 先验下的约束边界，与男声臂（只有 L4 `/a/` 是边界）不同；25 行中 6 行未收敛。19 节点载体可承载（`analyze_l3_a19_representability_female_out.json`）。
- **试听**（F0 300 Hz、0.145 m，三臂 current / L0 / L3）：**owner ACCEPT / `level: matched`** ——「L3和retarget都比current更像，L3和retarget几乎一样，但/e/的发音，L3比retarget更像」。
- **采纳内容**：`pcf1_yue_l3_female.json`（schema `pcf1-yue-l3-female/1.0`；a/e/i/o/u 的 19 节点 `a19_cm2` 与 `a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3)`，由 `adopt_l3_female_carriers.py` 从阶梯、可表示性和试听证据生成，没有 ACCEPT 判定就拒绝写出）；`render_sentence_runtime.py` 的 `canonical_a44_of`（已采纳载体优先，其余韵母回落 zh geo-lib 剖面）、`CANONICAL_TRACT_LEN = 0.145`、元通道与爆破音在该格点上合成。
- **`/e/` 也按 L3 采纳**。这偏离上面「(a) a/i/u/o 加入、e 保持认证」的写法：认证的 `/e/` 是 0.175 m 下求解的，从未在 0.145 m 听过，而 owner 的判定指名 L3 的 `/e/` 更像。`pcf1_yue.json` 原样未动，句子路径从未读过它。
- **落点与计划的差别（对上面 (b)(c) 的修订）**：没有翻 `kl_renderer.DEFAULT_PARAMS["tract_len"]`，也没有把 `a44_of` 改成 yue 优先。消费方扫描显示二者被研究路径共用：约 40 个脚本以默认长度渲染、参考值都在 0.175 m 下测得；十处把 0.175 m 格点率写死（`event_node_t` 长度不匹配会直接抛错）；`a44_of` 同时供 CV 路径与歌路径取形状，改了就会让 0.145 m 的形状在 0.175 / 0.16 m 上渲染（共振峰低 17 %）。所以采纳只落在规范句子路径（golden、播放器、句子试听），`a44_of`、`LAT_RATE`、`kl_renderer.py` 保持 0.175 m。已验证而非推定：采纳前的模块（`3bca335`，临时 worktree 检出）与现模块在五组代表性时间线上元通道哈希逐位相同，`a44_of` 对全部 13 个韵母仍等于冻结包；这些哈希冻结在新门 G8。
- **听到的与出货的距离**：试听放的是 44 段 L3 声道，契约只存 19 节点。`audition_yue_l3_female_carrier.py` 在 300 Hz / 0.145 m 下测得频带能量平均差 **0.03 / 0.24 / 0.40 / 0.11 / 0.05 dB**（a/e/i/o/u；最大单带 0.8 dB），共振峰差 ≤10 Hz，低于 owner 判为「几乎一样」的 L3 对 retarget（0.5–3.5 dB）。同一脚本把采纳前的声音钉在 0.175 m 重渲 golden 句，逐位复现旧哈希。
- **golden**：`29ca16351a9506c0` → **`df02d6d4485a6872`**（祝福时两次渲染逐位一致）。有意的声音变化：规范句子路径把 zh `/a/` @0.175 m 换成女声 L3 `/a/` @0.145 m；句中的 `ei`/`ou` 变为短声道上的 zh 剖面。基线新增 `canonical_voice` 块（决定编号、长度、载体哈希）。
- **门**：smoke 8/8、contract 7/7（改以规范长度渲染）、golden PASS、`verify_yue_l3_female_carriers`（新）10/10、nasal 8/8、`verify_yue_p1` 12/12、P1-0 26/26、认证集门见 DECISION_LOG (f)。
- **登记的缺口（不随本步闭合）**：① 八个韵母（ei ai ui aau eoi ou au iu）仍是 zh 剖面，从未在 0.145 m 听过（golden 句里就有两个）——下一步对它们跑同一 L3 阶梯并试听，并在女声长度上重认证 `oe`/`e`；② `/a/`、`/e/` 距女声锚点 105 / 149 Hz；③ 渲染器默认仍是 0.175 m，把 0.145 m 推到 `DEFAULT_PARAMS`、`TractWaveguide` 和写死的格点处，需要逐个钉扎历史实验到各自证据的长度并重跑；**更正**：上面「长度改动无需 C++ 镜像」只对 `runtime_contract.h` 成立——C++ 引擎自己写死了 0.175 m / 86,491 Hz（`cpp/waveguide_core.h` 的 `kWgTractLen`、`cpp/voice_engine.h` 的 `sr_lat_`、`eng_b3_main.cpp`、`eng_voice_main.cpp`、`eng_l3_bench.cpp`、`fdtd_webster.cpp`），所以 C++ 引擎目前渲染的是 0.175 m 的研究声音，放不出规范女声；④ R6/R7 女声 source 层仍是 0.16 m（同上「未决」）；⑤ 尚未在新声音上听过整句，A/B 已备好（`audition_yue_l3_female_carrier_out.json`，裁决字段为空）。

---

## 9. 登记

- Owner 裁决 1：2026-12-10（「先做仪器+诊断，口径诊断后再定」）。
- Owner 裁决 2（同日，**闭合上面的口径问题**）：「物理优先和整体好听不是矛盾，极致的物理基础上可以建立起整体好听，整体好听依然是目标，但保持项目架构，并不完全排斥架构外的构件。」→ 目标 = 整体好听（耳朵裁决）；路径 = 物理到极致；架构保持；架构外构件逐案裁决、不预先排斥。
- Step 1/2 执行：2026-12-10，结果见 §8 / §8 诊断 2；DECISION_LOG 同日两条。
- 诊断 3（元音层）：2026-12-10，`measure_vowel_identity.py` → `measure_vowel_identity_out.json`；结论见 §8d。几何反演对 zh 锚点忠实（≤8 Hz），但对 PolyU 粤语锚点 F2 跨度压缩 6.4×；渲染器 13/13 跟随自身几何。DECISION_LOG 同日第三条。
- 诊断 4（F2 可达性）：2026-12-11，`analyze_vowel_f2_reachability.py` → `analyze_vowel_f2_reachability_out.json`，长度轴 `analyze_vowel_length_scaling.py` → `analyze_vowel_length_scaling_out.json`；结论见 §8e。粤语 F1/F2 在配对长度下 **5/5 可达**（对照臂 5/5 命中 zh，网格 ≤0.4 Hz），F2 上限实验 1990–3581 Hz 高于最大目标 2670 Hz ⇒ 283 Hz 跨度是 zh 形状的性质，不是晶格能力上限。DECISION_LOG 2026-12-11 条。**不改变**几何族/冻结契约。
- 诊断 5（审计第 3 步重推）：2026-12-11，`analyze_vowel_retarget.py` → `analyze_vowel_retarget_out.json`；结论见 §8f。五男声锚点在 **0.175 m** 全部命中（max |ΔF| 1.6 Hz，F3 亦命中），故长度与 F3 的残余都是 10 参数族的限制；但解族 41 维、三个起点给出同一组共振峰而 `du_l2` 相差至 2.35 ⇒ 共振峰不识别声道。**提案未采纳**，未改 pcf1/引擎/渲染/golden；下一步是 owner 审阅。DECISION_LOG 2026-12-11 第二条。
- 复听 1（诊断 5 的方向）：2026-12-12，`audition_vowel_retarget.py` → `audition_vowel_retarget_out.json`；结论见 §8g。owner **ACCEPT / matched**（retarget 更像粤语元音；300 Hz 更清晰），只授权目标方向。DECISION_LOG 2026-12-12 (b)。
- 先验阶梯 + 复听 2：2026-12-12，`analyze_vowel_prior_retarget.py` → `analyze_vowel_prior_retarget_out.json`、`audition_vowel_prior.py` → `audition_vowel_prior_out.json`；结论见 §8h。L3（解剖包络 + 受限声门 + 口腔收缩位）五男声锚点 **≤2.5 Hz（相对残差 ≤0.13 %）**（收敛修正后；旧「≤16.4 Hz」撤回），唯一真代价是冻结声门下的 /a/（+90.1 Hz，非候选对照）；owner **ACCEPT / matched**（L3 与 L0 几乎一样，都比 current 更像）。**候选，未采纳**；未改 pcf1/引擎/渲染/golden。审计 §8.3；DECISION_LOG 2026-12-12 (c)。
- 采纳裁决：2026-12-12，owner 定 **L3 为正式方案、女声组为项目默认发声**；计划见 §8i，女声阶梯已启动。D-YUE-01 仍为粤语优先；女声默认属实现层裁决，按「女声拟合 → 试听 → 一次性采纳 + golden 重 bless」执行。DECISION_LOG 2026-12-12 (d)。
- 采纳执行：2026-12-12，女声 L3 载波成为规范句子路径的默认声音（**D-YUE-03**）。`pcf1_yue_l3_female.json`（`adopt_l3_female_carriers.py`）+ `render_sentence_runtime.canonical_a44_of` / `CANONICAL_TRACT_LEN = 0.145`；owner 女声试听 **ACCEPT / matched**；golden `29ca16351a9506c0` → `df02d6d4485a6872`；新门 `verify_yue_l3_female_carriers.py` 10/10。落点、与计划的差别和登记的缺口见 §8i「执行结果」。DECISION_LOG 2026-12-12 (f)。
- 与 SRC-2026-12 的关系：S2.0 / SRC-C **不启动**；SRC-B 的 REJECT 与 `LF_TEMPORAL_STRUCTURE_DEFICIT` 证伪不变。
- 相关：`docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`、`docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md`。
