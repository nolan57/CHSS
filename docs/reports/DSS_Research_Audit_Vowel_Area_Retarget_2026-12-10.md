# DSS Research Audit — 元音面积函数重推（formant → area）的外部对齐（2026-12-10）

**触发：** `measure_vowel_identity_out.json` 的元音层诊断 —— 认证面积函数实现的是 zh 锚点，对 D-YUE-01 的 PolyU 粤语锚点 F2 跨度压缩 6.4×（i −1077 Hz）。下一步候选是「重推元音面积函数」。按仓库强制前置，先确认这条路是否已有第三方做过、做到什么程度、有哪些已知陷阱。

**依据：** `docs/architecture/Research_and_Mechanism_Alignment_Pre_Requirement.md` §5.1 / §5.2 / §5.4。
**性质：** assessment-only。不改 gate、阈值、冻结契约或既有 ruling；不改 S1.13 的 REJECT。
**核验标记：** `[V]` 本次会话核对到 DOI + 摘要；`[K]` 知识锚点，本会话未复核。

---

## 1. 结论

| # | 路线项 | 第三方做过吗 | 判决 |
|:--|:--|:--|:--|
| R-A | formant → area 的调谐（重推面积函数去命中目标共振峰） | **做过，且是 JASA 上的标准方法** | **[S]** 机制已定：用声学敏感度函数（Fant–Pauli）线性组合扰动初始面积函数，迭代命中目标 F1–F3。不要自研优化器。 |
| R-B | 「给定 F1/F2/F3 是否存在面积函数」 | **做过，答案是数学上非唯一** | **[A]** 必须加生理/平滑正则化；「能合成目标」≠「这是粤语发音」。 |
| R-C | 声道长度 17.5 cm | **是约定值，个体差异 14–19 cm** | **[A]** 长度是独立的结构参数，F2 近似随 1/L 缩放；不能当常数吸收进「目标误差」。 |
| R-D | PolyU 锚点作为目标的精度 | **有 50+50 人的粤语元音数据** | **[A]** 现用锚点是 2 人（M/F）中位数，精度不足以支撑 ±100 Hz 级别的追赶。 |
| R-E | 收缩位置/程度对共振峰的作用 | **做过，结论是非线性/quantal** | **[A]** 「把 /i/ 的收缩再往前推一点」不是线性外推；可达集有平台区。 |
| R-F | 44 段平面波无损晶格的结构保真 | 标准近似，已知局限 | **[K]** F3 以上的偏差、锥形段/分数延迟、以及 F1 对包装链敏感（本仓库已实测 250–400 Hz 分歧）。 |

一句话：**重推目标是标准工程，不是研究空白；真正的风险不是做不出来，而是做出一个「共振峰对上了、但不是粤语」的面积函数。**

---

## 2. 决定性外部数据（它改变优先级）

**(a) 方法存在，而且很成熟。** Story 用「声学敏感度函数的和/差组合」扰动初始面积函数来命中目标共振峰，2004 年给出 formant→area 转换，2006 年给出同一技术的「调谐」版本，明确用于修改已有面积函数；Kaburagi, Takano & Sakamoto 用敏感度函数作基函数 + 最小二乘迭代估计面积函数。Panchapagesan & Alwan 用 chain matrix 做 analysis-by-synthesis 的声学→发音反演，代价函数就是「前三共振峰距离 + 参数正则化 + 连续性」。

**含义：** 如果我们自己写一个 ES 去拟合 F1/F2，那是在重造一个 2004 年就发表、被引 58 次的轮子，而且更差（无解析梯度、无生理先验）。

**(b) 反演是病态的。** Aktosun（*Inverse Problems* 2005）逐类散射数据检验「横截面积能否被唯一确定」，结论是：从传递函数/唇端压力出发存在非唯一性，需要额外信息才能唯一确定。**含义：** 任何「面积函数 → 共振峰」拟合的产物都必须同时报告未约束的自由度，否则它只是众多解里随手抓到的一个。这正是本仓库已记录过的失败模式（`analyze_19v44_f2_attribution.py` 的预注册链式重拟合因目标平坦而无效）。

**(c) 目标本身比想象中薄。** Zee 2003 给出 50 男 + 50 女粤语元音的频率分析；`polyu_clc_reference_yue_v1` 是两个说话人（M/F）的中位数。**含义：** 把 /i/ 的 F2 从 1593 追到 2670 是 1077 Hz，远超锚点精度噪声，方向性问题不受影响；但**不能**把「达到 2670±20 Hz」当成验收标准，那是过拟合一个 2 人中位数。

**(d) 可达集有平台。** Lee & Zee 2012（JASA，EMMA AG500）对粤语点元音 [iː uː i u] 做发音-声学关系分析，报告收缩位置前后移动的**声学后果是非线性的**，并据此检验 Stevens 的 quantal 理论。**含义：** 可达性研究必须做「整族扫描/优化」而不是单点外推 —— 单点外推会给出错误的「做不到」。

**(e) 长度是独立参数。** Lammert & Narayanan 2015 在 14–19 cm 的模拟声道上建立了从共振峰估计长度的框架；Hanna, Amatoury & Smith 2016 用声阻抗谱 + MRI 问「声道到底多长」。**含义：** 若可达性结论是「F2 差 900 Hz」，第一嫌疑是尺度（1/L）而不是形状；本仓库的 female-variant 层已经把 `tract_len` 参数化，这条路径现成。

---

## 3. 逐项审计（§5.4 五列）

### R-A — formant → area 调谐

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是，JASA 标准方法 |
| 关键文献 | Story 2004 `[V]` DOI 10.1121/1.4785497；Story 2006 `[V]` DOI 10.1121/1.2151802；Kaburagi, Takano & Sakamoto 2013 `[V]` DOI 10.1250/ast.34.301；Panchapagesan & Alwan 2011 `[V]` DOI 10.1121/1.3514544；方法源头 Fant & Pauli 1975 `[K]` |
| 本系统的差异 | 目标是粤语 7 元音 + 冻结的 44 段晶格 + 已认证的 L3 物理族；不是 Maeda 模型 |
| 复用还是自研 | **复用机制，自研目标与约束** |
| 判决 | `[S]` 机制已判定：用敏感度函数 + 正则化，不要用黑箱 ES 当最终交付 |

### R-B — 反演唯一性

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是，数学上已判定非唯一 |
| 关键文献 | Aktosun 2005 `[V]` DOI 10.1088/0266-5611/21/3/007；Story 2007 扰动模式 `[V]` DOI 10.1121/1.2771369 |
| 本系统的差异 | 我们有冻结的「已认证面积函数」可以作为初始点与回归基线 —— 这恰好是 Aktosun 指出的「额外信息」 |
| 复用还是自研 | 复用：以认证面积函数为唯一合法的初始化/正则中心 |
| 判决 | `[A]` 直接适配，但必须报告未约束自由度与平滑度，且禁止把拟合解直接升级为认证 |

### R-C — 声道长度

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是 |
| 关键文献 | Lammert & Narayanan 2015 `[V]` DOI 10.1371/journal.pone.0132193；Hanna, Amatoury & Smith 2016 `[V]` DOI 10.1121/2.0000400 |
| 本系统的差异 | `reference_tract_transfer(tract_len=)` 与 female-variant 层已参数化 |
| 复用还是自研 | 复用现有参数 |
| 判决 | `[A]` 可达性研究必须把长度作为显式维度，而不是固定 0.175 m 后宣称上限 |

### R-D — 锚点精度

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是，大规模 |
| 关键文献 | Zee 2003（50 男 + 50 女，粤语元音频率分析；本次仅核到条目，无 DOI）`[V]`；Lee & Zee 2012 `[V]` DOI 10.1121/1.4708533 |
| 本系统的差异 | 现用 registry 是 2 人中位数 |
| 复用还是自研 | 复用；但**不得**把锚点数值神圣化 |
| 判决 | `[A]` 目标集可以更新，但精度声明要降级；「命中 2670±20 Hz」不是验收标准 |

### R-E — 收缩敏感性与 quantal 平台

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是 |
| 关键文献 | Lee & Zee 2012 `[V]`；Stevens 1972/1989 quantal theory `[K]` |
| 本系统的差异 | 我们的晶格没有侧腔/鼻腔耦合的动态，只有主腔面积 |
| 复用还是自研 | 复用结论（非线性、有平台） |
| 判决 | `[A]` 可达集必须按族扫描/多起点搜索，单点外推无效 |

### R-F — 晶格结构保真

| 列 | 内容 |
|:--|:--|
| 第三方是否做过 | 是，Kelly–Lochbaum 的锥形段与分数延迟改进是教科书写法 |
| 关键文献 | ICSLP 1994 conical sections / fractional delay `[V]` DOI 10.21437/icslp.1994-156；ICASSP 1987 面积函数空间采样 `[V]` DOI 10.1109/icassp.1987.1169615 |
| 本系统的差异 | 44 段、平面波、近无损（`LOSS_ALPHA=0.5 m^-1`）；段长 3.98 mm ⇒ 1–2 mm 的腭位收缩无法表达，只能作为 1 段宽度。唇端是**固定** `R_LIP=-0.95` 反射，圆唇只能通过末段的结面反射实现，没有面积相关的辐射阻抗 |
| 复用还是自研 | 不动（冻结几何）；但必须在结论里声明它的分辨率下限 |
| 判决 | `[K]` 记为已知局限：**收缩的最小可表达宽度 = 1 段 = 3.98 mm**；唇端辐射是常数，圆唇自由度有限 |

---

## 4. 对下一步的修正

1. **不要**把黑箱 ES 的拟合解当作交付。ES 只能用来回答「可达/不可达」这个二值问题（它有能力证明不可达：拟合到边界仍差很远）。
2. 「可达」不等于「正确」。若可达，交付物必须是 敏感度函数调谐 + 生理正则化 + 以认证面积函数为回归基线，并报告未约束自由度（Aktosun）。
3. 可达性研究必须同时给出**长度维度**的答案（0.150–0.175 m），否则「做不到」可能只是「17.5 cm 做不到」。
4. 目标精度声明降级：不要用「±20 Hz 命中 PolyU」当门。
5. 单机制、可回退、串行 —— 与本仓库既有约束一致；每次只动一个环节（目标 / 长度 / 站点分布），其余冻结。

---

## 5. 落地顺序（修正版）

| 步 | 内容 | 依据 |
|:--|:--|:--|
| 0 | 可达性（二值）：固定 17.5 cm，问 PolyU 目标是否在 44 段晶格的像里；带 zh 对照组证明搜索机制有效 | R-A/R-E |
| 1 | 若不可达 → 加长度维度重问（0.150/0.160/0.175 m） | R-C |
| 2 | 若仍不可达 → 结论是「本晶格族（平面波、44 段、无损）无法表达粤语点元音」，交架构裁决；**不得**在未裁决前改几何族 | R-F |
| 3 | 若可达 → 用敏感度函数 + 正则化重推，认证面积函数为基线；报告未约束自由度 | R-A/R-B |
| 4 | 任何改变 canonical 渲染的落地都必须重 bless 黄金基线 + owner 试听 | PERCEPTUAL AUTHORITY |

**执行状态（2026-12-12）**：0、1、3 已完成；2 **未触发**；4 的**试听包**已建但 canonical 未改（§8.2，判定待 owner 耳朵）。0/1 证据 `DSS_project/analyze_vowel_f2_reachability_out.json`、`analyze_vowel_length_scaling_out.json`；3 证据 `DSS_project/analyze_vowel_retarget.py` + `analyze_vowel_retarget_out.json`（结果见 §8.1）；试听包 `DSS_project/audition_vowel_retarget.py` + `audition_vowel_retarget_out.json`（见 §8.2）。登记见 §8。

---

## 6. 会让本审计失效的证据

- 出现「同一个 44 段平面波晶格达到 PolyU 点元音」的独立复现（说明 0 步结论错，或我们的长度不是问题）。
- 出现「粤语点元音的可达集由非平面波成分（侧腔、鼻腔耦合、高阶模态）决定」的证据 —— 那会把结论从「目标错了」改成「晶格族不够」。
- PolyU 锚点被更大样本（Zee 2003 级）显著修正 —— 那会改变缺口的大小，但不改变方向。

---

## 7. 引用清单（本次核对）

| 标记 | 文献 |
|:--|:--|
| `[V]` | Story, B. H. 2004. *A formant-to-area conversion technique based on acoustic sensitivity functions.* JASA. DOI 10.1121/1.4785497 |
| `[V]` | Story, B. H. 2006. *Technique for "tuning" vocal tract area functions based on acoustic sensitivity functions.* JASA. DOI 10.1121/1.2151802 |
| `[V]` | Story, B. H. 2007. *A comparison of vocal tract perturbation patterns based on statistical and acoustic considerations.* JASA. DOI 10.1121/1.2771369 |
| `[V]` | Kaburagi, T., Takano, T. & Sakamoto, Y. 2013. *Estimating area function of the vocal tract from formants using a sensitivity function and least-squares.* Acoust. Sci. & Tech. 34:301. DOI 10.1250/ast.34.301 |
| `[V]` | Panchapagesan, S. & Alwan, A. 2011. *A study of acoustic-to-articulatory inversion of speech by analysis-by-synthesis using chain matrices and the Maeda articulatory model.* JASA. DOI 10.1121/1.3514544 |
| `[V]` | Aktosun, T. 2005. *Inverse scattering for vowel articulation with frequency-domain data.* Inverse Problems 21:3. DOI 10.1088/0266-5611/21/3/007 |
| `[V]` | Lammert, A. C. & Narayanan, S. S. 2015. *On short-time estimation of vocal tract length from formant frequencies.* PLoS ONE. DOI 10.1371/journal.pone.0132193 |
| `[V]` | Hanna, N., Amatoury, J. & Smith, J. R. L. 2016. *How long is a vocal tract? Comparison of acoustic impedance spectrometry with magnetic resonance imaging.* Proc. Mtgs. Acoust. DOI 10.1121/2.0000400 |
| `[V]` | Lee, W.-S. & Zee, E. 2012. *Articulatory-acoustic relations in Cantonese vowel production.* JASA. DOI 10.1121/1.4708533 |
| `[V]` | Zee, E. 2003. *Frequency Analysis of the Vowels in Cantonese from 50 Male and 50 Female Speakers.* （条目已核，无 DOI） |
| `[V]` | 1994 ICSLP. *Improving the Kelly–Lochbaum vocal tract model using conical tube sections and fractional delay filtering techniques.* DOI 10.21437/icslp.1994-156 |
| `[V]` | 1987 ICASSP. *Vocal tract simulation: implementation of continuous variations of the length in a Kelly–Lochbaum model, effects of area function spatial sampling.* DOI 10.1109/icassp.1987.1169615 |
| `[K]` | Fant & Pauli 1975（敏感度函数源头）；Stevens 1972/1989（quantal theory） |

---

## 8. 登记

- 本审计是元音面积函数重推的**强制前置**，也是可达性研究的输入。
- 结论将登记到 `docs/status/DECISION_LOG.md` 与 `docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md`。
- 不改变：SRC-B 的 REJECT、SRC-C 单机制约束、PHN_DIM=58 / 19→44 / A12 / Zbio / D-YUE-01 冻结、PERCEPTUAL AUTHORITY。
- **可达性结论（2026-12-11，`DSS_project/analyze_vowel_f2_reachability_out.json`）**：按本审计第 1、3 条执行——对照组证明搜索机制有效（5/5 命中冻结 zh 目标 ≤18 Hz），长度维度显式回答（`analyze_vowel_length_scaling_out.json`：F2 精确 1/L，但所需长度不在成人范围）。结果走**第 3 步分支（可达）**：配对性别与长度后粤语 F1/F2 **5/5 可达**（男 /a/ 需 0.150 m，三共振峰均在 1 Hz 内），固定 F1 时 F2 达 1990–3581 Hz > 最大目标 2670 Hz ⇒ 第 2 步分支（晶格无法表达粤语）**不成立**。同时**执行**了本审计的告诫：命中的剖面生理上极端（非唯一性，R-B），因此结论是可达性而非重推交付；下一步仍是第 3 步的敏感度函数 + 认证面积正则化，F3 残差未定性。登记于 DECISION_LOG 2026-12-11 条、DR §8e、checklist S2.0。

### 8.1 第 3 步执行结果：敏感度函数重推（2026-12-11）

**方法**（`DSS_project/analyze_vowel_retarget.py`，可复现，两次完整运行的拟合数字在打印精度内一致，仅 `date` 字段不同）：

- 变量 `u = ln A`（44 段），中心差分 `dF/du`（步长 0.01，501 点建 Jacobian，2001 点验证），以 `tract/ref_fd_solver.reference_tract_transfer` 为乐器，17.5 cm 固定。
- 目标 = 男声 `yue.vowel.{a,e,i,o,u}` 的 PolyU F1/F2/F3；起点 = 认证 `a44_of()`；正则 = 曲率 `‖D2 u‖²` + 步长上限 0.30。
- λ 由大到小试（0.1, 0.03, 0.01, 0.003），取「最平滑且 1 % 内」者；五个元音都在 λ=0.1（最平滑档）即收敛，说明**不是靠加大步长硬凑**。

**结果（男声，0.175 m，F1/F2/F3 单位 Hz）**：

| 元音 | 目标 | 认证（zh 起点） | 重推后 | Δ vs 目标 | `du_l2` | 曲率/段 |
|:--|:--|:--|:--|:--|--:|--:|
| a | 890 / 1328 / 2599 | 637 / 1494 / 2646 | 890 / 1328 / 2599 | −0.1 / +0.1 / −0.0 | 4.70 | 0.012 |
| e | 440 / 1807 / 2665 | 552 / 1483 / 2769 | 440 / 1807 / 2665 | +0.0 / −0.1 / +0.0 | 2.59 | 0.017 |
| i | 243 / 2219 / 3119 | 493 / 1593 / 2738 | 243 / 2219 / 3119 | +0.1 / −0.0 / −0.0 | 5.50 | 0.021 |
| o | 457 / 773 / 2683 | 583 / 1334 / 2710 | 457 / 774 / 2683 | −0.1 / +0.1 / +0.4 | 4.66 | 0.025 |
| u | 315 / 884 / 2580 | 459 / 1310 / 2768 | 315 / 884 / 2581 | −0.0 / +0.2 / +1.6 | 4.01 | 0.020 |

- 最大相对误差 0.064 %，最大绝对偏差 **1.6 Hz**；F2 跨度 1445.7 Hz vs 男声目标 1445.8 Hz（对齐属定义使然，不作验证）。
- **F3 至此也命中（max |ΔF3| 1.6 Hz）** ⇒ 可达性研究里的 F3 残差是 10 参数族的限制，**不是晶格限制**。
- **长度**：44 段自由时五个男声锚点在 0.175 m **全部命中** ⇒ 就共振峰而言长度不是约束；0.150 m 只是 10 参数族的限制。注意男 /a/ 在 0.175 m 的解代价是 0.47 cm² 的**声门端收缩**（见下），这是同一组共振峰的非唯一替代，不等于 0.150 m 的生理喉位。**长度不再是共振峰问题，是否改运行时长度仍是独立的引擎/生理问题。**

**生理代价（`shape_*` 字段）**：

| 元音 | 认证 max/min | 重推 max/min | 重推最小面积 @ 距声门 | 备注 |
|:--|--:|--:|:--|:--|
| a | 6.9 | 16.8 | 0.47 cm² @ 0.6 cm | 收缩在声门端，口腔侧张开到 7.9 cm² / 唇 7.1 cm² |
| e | 3.3 | 3.8 | 1.06 cm² @ 9.7 cm | 五个里最温和 |
| i | 6.5 | 22.6 | 0.38 cm² @ 12.9 cm | 大咽腔（8.6 cm² @ 6.6 cm）+ 长而窄的前腔 |
| o | 4.1 | 19.3 | 0.42 cm² @ 6.2 cm | 后收缩 + 圆唇（唇 1.0 cm²） |
| u | 3.4 | 24.6 | 0.39 cm² @ 17.3 cm | 单调收窄到唇收缩，咽腔 9.7 cm² |

⇒ 共振峰很「便宜」，**解剖/生理先验才是约束**。这些剖面在面积上下限内、且能精确产生目标共振峰，但 max/min 比达 17–25（认证 3.3–6.9），/a/ 的收缩落在声门端——**不作为交付剖面，不进入 pcf1 / 引擎 / 渲染**。

**可辨识性（R-B 的实证）**：

- 3 个方程 vs 44 个面积 ⇒ Jacobian 秩 3，**41 维零空间**；沿零空间的 15 % 面积扰动只改变共振峰 ≤0.03 %。
- 从 3 个结构不同的起点（认证形、±22 % 平滑扰动、几何均值平管）重解 /i/：三者都回到 **243 / 2219 / 3119**，但两两 `du_l2` 最大 **2.35**（≈ 10× RMS 面积差）；最小面积都落在 12.9 cm 附近，但幅值在 0.38–0.51 cm² 之间、咽腔峰位在 4.6–6.6 cm 之间移动。
- ⇒ **F1–F3 不识别声道**；共振峰匹配**不能**认证一个几何（R-B 由「理论告诫」升级为「实测事实」）。第 3 步的产物是一个**解族**，族内选点必须依赖外部发音先验 + owner 试听（第 4 步），不能靠共振峰误差。

**状态**：仅证据与提案；未改引擎/渲染/golden/pcf1，未 bless，未试听；女声组未跑（需 0.145 m 单独一轮）。下一步是 owner 对该表的审阅 → 决定长度策略（已非共振峰驱动）与是否有任何剖面值得进入几何提案；任何改变 canonical 声音的落地都必须走第 4 步。

### 8.2 第 4 步的前置：A/B 试听包（2026-12-12）

**owner 决定**：面对「1.6 Hz 命中但 41 维不识别」，不先加发音先验、也不搁置，而是**先听**。理由与权威顺序一致：共振峰算术无法关闭这个解族，最便宜的信息量在耳朵上。

**包**（`DSS_project/audition_vowel_retarget.py` → `audition_vowel_retarget_out.json` + `audition/retarget_2026-12-12/`，30 个 wav + `listen.html`；音频目录与其它试听 dump 一样被 `.gitignore` 覆盖）：同一套生产运行时、同一个 `build_sentence`、同一 F0 与包络，**唯一差异是运行时为韵母查表所得的 44 段面积函数**。覆盖只存在于进程内的 `_a44_cache[v]`，进程结束即消失，`pcf1`/引擎/`kl_renderer.py`/golden 均未触碰。

| 设计项 | 取值 | 理由 |
|:--|:--|:--|
| 音节 | 裸韵母，onset=none，tone=1 → 40 个 stable 帧（200 ms） | token 本身就是稳态元音，无 onset/coda/过渡混杂 |
| 音区 | F0 150 Hz 与 300 Hz | 150 Hz 能让五个目标的 F1 可分辨；300 Hz 是 owner 在其他地方听到的歌唱音区 |
| 重复 | 3 个 token、间隔 90 ms；另有 `*_ABAB.wav`（当前→重推→当前→重推） | 足够长的判断时长 + 即时交替 |
| 增益 | 每对元音/音区共用峰值增益 | A/B 不能变成响度测试 |

**乐器检查（诊断，非验收）**：两臂在 400–4200 Hz 的 200 Hz 频带能量上平均相差 5.9–17.9 dB，可分辨；更重要的是方向对——渲染频带**变化量**与两个几何的 FDTD 传递函数频带变化量相关 **r = 0.748–0.977**（10/10 刺激）。即音频确实携带新声道，而不是给旧声道换音色。绝对频带形状对传递函数形状的相关**不**作为检查：在这些 F0 下频带能量由谐波结构与源倾斜主导，两臂都接近 0，无信息量。

**状态**：仅试听辅助；未盲听（文件名标注两臂），问题是**方向**（更像粤语？）而非偏好阈值。判定属 owner：ACCEPT / REJECT / UNDECIDED 并写 `level: matched | not matched`。**未改 canonical**：无 pcf1 编辑、无引擎/渲染改动、无 golden 重 bless、未采纳任何剖面。§8.1 记录的生理代价仍然成立（max/min 17–25、/a/ 声门端收缩、/i/ 大咽腔+前腔），因此 ACCEPT 只授权一个**提案**、不授权几何采纳；REJECT 关闭的是这一族里最平滑的成员，不是整个族。女声组仍需自己的 0.145 m 一轮。

**判定（2026-12-12，已记录）**：**ACCEPT / `level: matched`** ——「retarget 听起来比 current 更像粤语元音」，且 **F0 300 Hz 比 150 Hz 更清晰更像**；无反向 SIGNAL 门。判定写在 `audition_vowel_retarget_out.json` 的 `owner_verdict` 字段里，随证据走。

- **授权范围**：只授权**目标方向**（PolyU 男声锚点在元音层是有效的感知目标，尽管每性 `n=2`，R-D），**不**授权实现它的面积函数——它们仍是 41 维解族里的一员、max/min 17–25。两个独立乐器现在在方向上一致（机器：F2 跨度 283 vs 1798 Hz；耳朵：往 1798 走更像粤语），所以锚点不是 `n=2` 的产物。
- **300 Hz 不是小事**：引擎 canonical 歌唱音区是 ~340 Hz（`build_sentence` 默认 `base_f0=340`），即**更清晰的那一档才是真正出货的那一档**；150 Hz 是更不相关的对照。后续元音试听默认 300 Hz。低音区为何浑浊**未**定性（一个候选解释是 F0 150 Hz 时低 F1 元音的一、二共振峰落在陡峭源谱内、每共振峰只有 1–2 根谐波），只作假设。
- **判定未触及的**：耳朵对解剖不可能有分辨力——41 维零空间成员按构造是声学近等价的（沿零空间 15 % 扰动只改 F1–F3 ≤0.03 %）。所以未解问题不变且更精确：**生理上合理的声道能否到达这些锚点，残差多大？** 这正是此前被（正确地）否决的发音先验臂——当时没有证据说明目标方向对，现在有了。
