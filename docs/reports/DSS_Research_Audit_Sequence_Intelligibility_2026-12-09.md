# DSS Research Audit — 序列可懂度/自然度路线的外部对齐（2026-12-09）

**触发：** owner 2026-12-09 ——「在按推荐路线继续前，要先明确，路线上的工作是否已有第三方做过了」。
**依据：** `docs/architecture/Research_and_Mechanism_Alignment_Pre_Requirement.md` §5.1 / §5.2 / §5.4（强制 Research Audit，未附审计不得进入实验）。
**性质：** assessment-only。不改任何 gate、阈值、冻结契约或既有 ruling；不改 S1.13 的 REJECT 结论。
**核验标记：** `[V]` 本次会话核对到 DOI / 摘要 / 全文；`[K]` 知识锚点，本会话未复核。

---

## 1. 结论

| # | 路线项 | 第三方做过吗 | 判决 |
|:--|:--|:--|:--|
| R1 | S2.0 决策（诊断优先 vs SRC-C） | 治理问题，无外部对应 | 本仓库 `DSS Route-B Improvement Guidance` §8「Gate 0: Build the intelligibility measurement first」已写死同一顺序 |
| R2 | 序列可懂度/自然度归因 | **做过，且是教科书级结论** | **[S]** 机制已判定：身份在过渡段/协同发音，不在源层微结构 → 只应做「本系统偏离量」量化 |
| R3 | G_word / G_syllable 仪器 | **做过，已是标准做法** | **[A]** 直接适配（ASR-WER/CER + 粤语对齐/评估资源），不要自研 |
| R4 | SRC-C 噪声 OQ 相位 | **2000 年就做过** | **[A]** 有先例（LF + 逐周期幅度调制高斯噪声）；预期效应低于一轮 A/B 分辨率 |
| — | 纯物理路线的自然度天花板 | **有公开数字** | VTL-TTS 自然度 **1.51/5**（可懂度落在最差五组，WER 中位 0.04–0.14、均值 0.17–0.25 区间，论文未单列），被神经 TTS 显著超越 |

一句话：**我们的「路线」不是无人区，但我们的「系统」不是重复劳动。** 方法层几乎全部有成熟先作，本系统层（粤语 + 物理链路 + 冻结几何）没有等价的公开基准。

---

## 2. 决定性外部数据（它改变优先级）

**Krug, Stone & Birkholz 2021 (SSW)** —— 15 句德语、4 个 ASR 系统、50 名母语听测者，把 VocalTractLab（VTL，发音/物理合成 SOTA，已带自动 G2P）与神经、拼接、HMM、单元选择、共振峰系统横向比较。全文核对 `[V]`：

| 系统 | 可懂度（WER） | 自然度（5 点 Likert） |
|:--|:--|:--|
| 自然人声 | 中位 0.00 | 4.84 ± 0.50 |
| Google-Neural / Azure-Neural | 中位 0.00 | 4.53 ± 0.73 / 4.17 ± 0.89 |
| 商业参数 / 单元选择 | 中位 0.00 | 3.51 ± 1.09 / 2.72 ± 1.11 |
| dfki-HMM（最佳非商业） | 中位 0.00，分布更宽 | 与 VTL-Res、MBROLA-Res 无显著差别 |
| **VTL-TTS（物理 SOTA，带自动 G2P）** | **中位非零**，属最差五组；该组中位 0.04–0.14、均值 0.17–0.25（论文未单列 VTL 值） | **1.51 ± 0.78** |
| DRESS（双音素） | 中位 0.14，均值 0.25 | 1.22 ± 0.56 |

（`[V]` 全文核对。注意：正文只给出最差五组的**区间**——中位 0.04（dfki-unit）到 0.14（DRESS）、均值 0.17 ± 0.22（MBROLA）到 0.25 ± 0.3（DRESS）；VTL-TTS 在该组内，但论文未给单值。**不要引用「VTL WER 中位 0.04」——0.04 属 dfki-unit。**）

三条硬含义：

1. **物理链路的自然度天花板是可测的，而且很低。** 一个手工调校、近 20 年积累、带自动 G2P 的发音合成器，自然度 1.51/5。注意这与 D-A9 不是同一量级：DSS 的混合链路（含学习式补全）已到 3.67/5，**高于** VTL 的纯物理 1.51/5，但仍以 1.33 输给 DDSP-SVC。两者合起来说明：纯物理链路本身的天花板约 1.5，DSS 现在的分数是学习式分量挣来的；「整体好听」缺的正是那一层（以及控制层的时长/语调真实度），而不是源层再调一个旋钮。
2. **WER 在好的一端会饱和。** 五个系统（自然声 + 两个神经 + 两个商业）WER 中位都是 0.00，论文明确说「WER 更多受识别器限制，而不是合成质量限制」。所以**「平均 WER ≥ 某阈值」是坏仪器**：它分不出 0.00 与最差组的 0.04–0.14，只能被离群项驱动。这与 DR2 v2.5 §5.13（Evaluation Instrument Coverage Completeness：仪器未通过审计，基于它的成功/失败判定程序上无效）以及 2026-10-30 的「ASR 不是物理渲染的有效裁判」同向。
3. **我们不是第一个撞到「孤立音节还行、序列不行」的人。** 论文把 VTL 的可懂度差异直接归因到**音段时长/语调的真实度**：VTL-TTS 用更长、更均匀的时长，WER 反而优于复刻自然时长与音高的 VTL-Res（作者明说）。自然度侧，半自动发音重合成在学术组内很有竞争力（与最佳非商业 dfki-HMM 无显著差别），但 VTL-TTS 只有 1.51/5。两处都指向序列层的时长/语调控制，而不是源层微结构 —— 与本仓库 S1.10/S1.13 的指向一致。
4. **一处对 SRC-C 有利的反证，必须记下。** VTL 作者列出的三条改进起点里，第一条就是 *improved modeling of the noise sources inside the vocal tract*（另两条为 tongue-loop、microprosody）。所以「噪声源建模」确实被物理合成 SOTA 视为质量杠杆 —— 这提升了**噪声类臂**的先验。但它说的是噪声源模型本身（湍流噪声的产生/谱），而 SRC-C 只动 OQ 相位门控、噪声律不变；Lu & Smith 2000 已覆盖该具体手法。先验提升不足以让 SRC-C 免于「完备性臂」定位。

---

## 3. 逐项审计（§5.4 五列）

### R2 — 序列可懂度/自然度归因

| 项 | 内容 |
|:--|:--|
| Mechanism Principles | 可懂度承载在频谱过渡 / landmark，而非稳态；协同发音使「静态目标」必然不足（Klatt 1979；Summerfield 1981 —— 本仓库 DR v2.2 已引 `[K]`；Delattre 1955 / Öhman 1966 —— 已在本仓库 External Knowledge Audit 域 F `[V]`）。**因此「单音节高、序列低」是预测结果，不是异常。** |
| Literature Solutions | Birkholz 2007，唱歌的 score→gestural score 规则转换 + 音高相关元音发音 `[V]`（DOI 10.21437/interspeech.2007-743）；Birkholz 2007，三阶动力学目标逼近 + 辅音-元音协同发音 `[V 全文]`；Birkholz 2013 PLoS ONE，C-V 协同发音模型 `[V]`；van Niekerk 2022，复杂音节 onset 的优化式 gestural 学习 `[V]`；Kröger 2026，音节振荡器相位协调 `[V]`。 |
| Determinable in advance | (a) 序列失败不会由源层脉冲/闭合微结构解释（SRC-B 已实测证伪，与文献同向）；(b) 缺口应出现在 onset/coda/过渡与时长/音高轨迹，而非稳态元音谱；(c) 粤语额外有一个结构性变量 —— **字调 vs 旋律**（Schellenberg 2013 `[V]`；Li 2021, *Cantopop and Speech-Melody Complex* `[V]`；ARIA 2026 用数据驱动建模粤语旋律-字调关系 `[V]`）。若 F0 完全由谱面决定而不带字调条件化，字调身份在结构上就被削弱。 |
| Still needs quantification | 本系统上：(a) 音节边界可检出率；(b) onset/coda 事件强度；(c) 字调轮廓偏离目标多少 cent；(d) 各缺口对 ASR 错误的贡献排序。这些只能在本系统上量。 |
| Engineering risk | 别把「归因」做成「再开一个臂」。归因只应读现有渲染 + 冻结电池，不引入新机制、不改 `kl_renderer.py`。 |

### R3 — G_word / G_syllable 仪器

| 项 | 内容 |
|:--|:--|
| Mechanism Principles | 可懂度分层可测（phoneme / syllable / word / sentence）；单一聚合指标会掩盖错误类型（DR2 v2.5 §5.13 已立法：仪器覆盖完整性，未审计不得作为判定依据 `[V]`）。 |
| Literature Solutions | ASR-WER/CER 作为 SVS 内容准确度指标已是常规：SemBridge 2026 用 WER/CER 评 SVS `[V]`；VocalRender 2026 以 intelligibility 为卖点 `[V]`；Krug 2021 在发音合成上直接用 ASR-WER 做可懂度 `[V]`。粤语侧：WenetSpeech-Yue 2025（大规模、多维标注、含 TTS 用途）`[V]`；IPAPACK / CLAP-IPA 2024（任意语言开放词表强制对齐）`[V]`；**MFA 在粤语上已有专门研究（So et al. 2025 自建两个粤语 MFA 模型）：元音边界与人工标注「满意地一致」，但粤语特有音段与连读仍是主要困难** `[V 摘要]`；注意这不是 MFA 官方模型仓的一部分（本机 `mfa model download acoustic cantonese` 实测无此模型），自建模型不在本机；临床侧有 CSIT（Cantonese Sentence Intelligibility Test，见 Hui 2021 `[V]`）、CUCHILD 2020 `[V]`、粤语失语症自动评估 Qin/Wu/Lee 2020 `[V]`。 |
| Determinable in advance | 仪器本身不需要研究：对齐 + 计分是工程。**不要自研可懂度指标。** |
| Still needs quantification | 仪器在本系统上的**有效性**：real-vs-real 上限、oracle 下限，以及 S1.10 那种「全部塌成单字」到底是渲染塌陷还是识别器失败。本仓库有先例：path-⑦ 仪器 37%→71% 升级后才 VALID。 |
| Engineering risk | 粤语 ASR 本身弱（CantoASR 2025 明说 Whisper 在粤语 WER 高 `[V]`）→ **绝对 WER 不得与 Krug 的数字跨语种/跨仪器比较**；只能同仪器、同电池相对比较，并把 ASR 模型名/版本/哈希钉进 evidence。**本仓库已有一条更强的既有 ruling（2026-10-30，`DSS_Progress_Brief.md` §4(3)）：ASR 不是物理渲染的有效裁判，54 条件域差证据已永久退役 ASR-based acceptance for the waveguide path。** 因此 G_word 只能建成**经有效性校准的诊断仪器**（real-vs-real 上限 / oracle 下限），不得当验收门，也不得覆盖 owner 试听。`[V 本仓库]` |

### R4 — SRC-C（噪声 OQ 相位定位）

| 项 | 内容 |
|:--|:--|
| Mechanism Principles | 气声 = 声门开放期的噪声激励；位置与幅度随 OQ 变化（源-滤波 + 气声感知文献）。 |
| Literature Solutions | **Lu & Smith 2000 (ICMC)「Glottal source modeling for singing voice synthesis」：LF 波形 + pitch-synchronous, amplitude-modulated Gaussian noise（气声分量），并给出 laryngealized→normal→breathy 的规则** `[V 摘要]` —— 等于 SRC-B 的逐周期包络与 SRC-C 的噪声幅度/相位合体，26 年前。另：Cabral 2008/2014 声门谱分离做音质控制 `[V]`；Mehta 2006 气声噪声分析/合成 `[V]`；GOLF 2024（可微声门流 wavetable + LPC 的 SVS）`[V]`。 |
| Determinable in advance | 该机制**不是新发现**；且气声感知本身测量信度低（Labuschagne & Ciocca 2016：跨研究不一致、评分者一致性低 `[V]`）。预期效应量低于 11 对 A/B 的可分辨率（SRC-B 已演示 11/11 全同）。 |
| Still needs quantification | 只有「本系统上噪声相位能否被仪器检出」值得量；感知收益不值得再投一轮盲包。 |
| Engineering risk | 做了会被误读成「源层还有救」。若做，必须在预注册里写死：**完备性臂，非期望收益臂**。 |

---

## 4. 此前的建议需要修正的地方

此前建议「先做序列诊断 + G_word 仪器，SRC-C 作可选侧线」。审计后修正两点：

1. **R2 的定位从「发现」降为「量化」。** 机制已被外部判定，所以这项工作必须预注册为「测本系统偏离量」，输出是一份数值画像（音节边界可检出率、onset/coda 事件强度、字调偏离 cent、错误类型分布），不是一个新假设。把探索性归因写成假设检验会重犯 SRC-B 的错：为一个已被判定的机制再烧一轮门。
2. **新增一条更高层的决策点。** Krug 2021 给出了纯物理路线的外部天花板（1.51/5）。所以真正要 owner 裁的不是「SRC-C 还是诊断」，而是目标口径：
   - **(i) 物理优先**：接受已记录的天花板，把目标定为「在物理链路内做到最好」；或
   - **(ii) 整体好听**（当前硬要求）：文献与 D-A9 同时指向必须引入学习型分量 / 更强控制层 —— 这会把 CHIMERA DEFERRED 重新摆上桌。

   这条不该由 S2.0 的起草者替你决定。

---

## 5. 落地顺序（修正版）

1. **S2.0 决策记录**：写「诊断优先」，并明确目标口径 (i)/(ii)。**不启动 SRC-C。**
2. **G_word / G_syllable 仪器**（适配，不自研）：先做仪器有效性（real-vs-real / oracle），再谈数值。
3. **序列归因**（探索性、只读现有渲染）：音节边界、onset/coda、字调-旋律偏离、错误类型。
4. 仅在 (i) 被选中时才回源层；SRC-C 保留为完备性臂。

---

## 6. 会让本审计失效的证据

- 出现已发表的**粤语物理/发音合成**词级可懂度基准（本次未检索到，不等同不存在）；
- 我们的渲染在 real-vs-real 校准下其实不塌陷（则 S1.10 的 0/7 是仪器问题，归因对象改变）；
- 现有渲染的字调/时长轨迹与谱面一致（则字调假设被削弱，缺口转向段事件）。

---

## 7. 引用清单（本次核对）

| 标记 | 引用 | 用途 |
|:--|:--|:--|
| `[V]` | Krug, Stone & Birkholz 2021, *Intelligibility and naturalness of articulatory synthesis with VocalTractLab…*, SSW 2021, DOI 10.21437/ssw.2021-18（全文） | 物理路线天花板；ASR-WER 做可懂度的先例 |
| `[V]` | Birkholz 2007, *Articulatory synthesis of singing*, Interspeech 2007, DOI 10.21437/interspeech.2007-743 | score→gestural score；音高相关元音 |
| `[V]` | Birkholz 2007, *Control of an articulatory speech synthesizer based on dynamic approximation of spatial articulatory targets*, Interspeech 2007（全文） | 目标逼近 + 协同发音控制 |
| `[V]` | Birkholz 2013, *Modeling consonant-vowel coarticulation for articulatory speech synthesis*, PLoS ONE 8(4):e60603 | 协同发音模型（成熟解） |
| `[V]` | van Niekerk et al. 2022, *Exploration strategies for articulatory synthesis of complex syllable onsets*, Interspeech 2022 | onset 优化 |
| `[V]` | Kröger 2026, *From syllable representation via gesture generation to articulation: a spiking neural model*, arXiv 2611.22499 | 音节级时序协调 |
| `[V]` | Lu & Smith 2000, *Glottal source modeling for singing voice synthesis*, ICMC 2000（OpenAlex 记录：Hui-Ling Lu; Julius O. Smith） | SRC-B/SRC-C 的直接先作 |
| `[V]` | Yu & Fazekas 2024, *GOLF: A Singing Voice Synthesiser with Glottal Flow Wavetables and LPC Filters*, TISMIR, DOI 10.5334/tismir.210 | 声门源建模在 SVS 中仍是活跃路线 |
| `[V]` | Labuschagne & Ciocca 2016, *The perception of breathiness: acoustic correlates and the influence of methodological factors*, Acoust. Sci. Tech. 37:191, DOI 10.1250/ast.37.191 | 气声感知信度低 |
| `[V]` | SemBridge 2026, arXiv 2608.07462（WER/CER 评 SVS）; VocalRender 2026, arXiv 2607.27768 | ASR 指标已是 SVS 常规评测 |
| `[V]` | TCSinger 2, Findings ACL 2025, DOI 10.18653/v1/2025.findings-acl.687 | 「phoneme/note 过渡差」是公认失效模式 |
| `[V]` | MMGenre, Interspeech 2026, DOI 10.21437/interspeech.2026-137 | SVS「诊断型」基准已存在 |
| `[V]` | WenetSpeech-Yue 2025, arXiv 2509.03959 | 粤语大规模语料 |
| `[V]` | Zhu et al. 2024, *The taste of IPA* (IPAPACK / CLAP-IPA), NAACL 2024, DOI 10.18653/v1/2024.naacl-long.43 | 任意语言强制对齐 |
| `[V]` | So, Xu, Cao & Mok 2025, *Performance of Montreal Forced Aligner on Cantonese Spontaneous Speech*, Interspeech 2025, DOI 10.21437/interspeech.2025-1882 | 粤语对齐：自建模型在元音边界与人工标注一致，连读/粤语特有音段仍是难点 |
| `[V]` | Zhang et al. 2025, Sensors 25:4288, DOI 10.3390/s25144288 | 粤语 ASR 在 Common Voice 50 h 上 CER 26.2%→16.x% —— ASR 绝对水平低 |
| `[V]` | CantoASR 2025, arXiv 2511.04139 | 粤语 ASR 弱 → 绝对 WER 不可跨仪器比较 |
| `[V]` | Qin, Wu & Lee 2020, *An End-to-End Approach to Automatic Speech Assessment for Cantonese-speaking People with Aphasia*, J. Signal Process. Syst., DOI 10.1007/s11265-019-01511-3 | 粤语分层（含声调）评估先例 |
| `[V]` | Hui, Cox & Huang 2021, *The Effect of Clear Speech on Cantonese Alaryngeal Speakers' Intelligibility*, Folia Phoniatr. Logop., DOI 10.1159/000517676（使用 CSIT）; Ng et al. 2020 CUCHILD, Interspeech, DOI 10.21437/interspeech.2020-2148 | 粤语句子/音节可懂度临床仪器 |
| `[V]` | Schellenberg 2013, *The realization of tone in singing in Cantonese and Mandarin*, UBC, DOI 10.14288/1.0073581; Li 2021, *Cantopop and Speech-Melody Complex*, Music Theory Online, DOI 10.30535/mto.27.1.6; Li/Wang/Liu 2026, *ARIA*, Findings EMNLP, DOI 10.18653/2026.findings-emnlp.695 | 粤语字调-旋律映射 |
| `[V]` | Heinrich, Knight & Hawkins 2015, JASA, DOI 10.1121/1.4929901 | 唱词可懂度受词可预测性/掩蔽噪声调制 |
| `[V]` | Qin & Chen 2026, *Beyond Pitch: … Original Cantonese Singing*, Mendeley Data 10.17632/nfdz3jcy5f | 粤语同曲渲染/VC 对照数据（最接近的邻近工作） |
| `[K]` | Klatt 1979; Summerfield 1981（已在 DR v2.2）; Delattre 1955 / Öhman 1966（已在本仓库审计域 F） | 过渡/landmark 机制 |

---

## 8. 登记

- 本审计为 **S2.0 的强制输入**（`docs/architecture/Research_and_Mechanism_Alignment_Pre_Requirement.md` §5.4）。
- 结论已登记到 `docs/status/DECISION_LOG.md` 2026-12-09 条目；checklist S2.0 / 状态板已更新。
- 不改变：SRC-B 的 REJECT、SRC-C 的单机制约束、PHN_DIM=58 / 19→44 / A12 / Zbio / D-YUE-01 冻结。
