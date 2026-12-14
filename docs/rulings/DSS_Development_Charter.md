# DSS 开发宪章 — 必须保持、不能偏离的原则

| 项 | 内容 |
|:--|:--|
| 日期 | 2026-12-12 |
| 状态 | **已批准**（owner，2026-12-12）。owner 对 §7 的八件事逐项裁决，裁决原文和执行读法都记在 §7，并登记在 `DECISION_LOG` 2026-12-12 (e) |
| 依据 | owner 2026-12-06、2026-12-10、2026-12-12 的裁决（`docs/status/DECISION_LOG.md`）和已采纳的架构文档 |
| 效力 | 低于 `DECISION_LOG`：日志里更新的裁决优先，之后回头修订本文件。高于清单、WBS、索引文字和各份历史报告 |
| 用途 | 任何代理或协作者开始 DSS 开发工作之前先读本文件。与旧文档冲突时，按 §6 的对照处理 |

**标注。**〔裁决〕= owner 的原文裁决，已经生效，要改需要 owner 的新裁决。〔架构〕= 已采纳架构文档里的现行契约。〔推导〕= 从前两类推出的执行规则，随本文件批准生效。草案里的〔待确认〕已全部由 owner 裁决，结果记在 §7。

**本文件的直接来源有两个**，都记在 `DECISION_LOG` 2026-12-12 (e)。一是 owner 2026-12-12 给出的方向（下面是要点复述，非逐字）：

> 开发方式参考 CHIMERA；不要被过于严谨的审计方式限制；保持架构，但不排除架构外的构件；在极致物理的基础上达致好听，所以没有必要一项项地加，应该一步到位。项目明确不追求泛化和实时，采用逐例学习。基于标准样本的粤语发音求解，形成规范参数作为基础；基于第一性原理自研改进；添加必要的神经系统，直至达成好听。神经系统可以是一个或多个动态网络系统，以协助的方式嵌入。

二是 owner 同日对 §7 八件事的裁决，原文见 §7。

---

## 0. 一句话

在保持 DSS 架构的前提下（物理承载身份和内容、分层可追溯、其余硬锁不动），把**物理发声涉及的所有可能模型一次建全**；以标准样本**逐例**求解出规范参数，作为基础；再用神经系统补足余下的差距——直到 owner 的耳朵判定**整体好听**。

---

## 1. 目标与目的

| 问题 | 答案 | 标注 | 出处 |
|:--|:--|:--|:--|
| 目标是什么 | **整体好听**。由 owner 的耳朵独自裁决；任何测量、MOS 门槛或 ASR 数字都不是验收门 | 裁决 | `DECISION_LOG` 2026-12-10、2026-12-06 |
| 怎么达到 | 把物理链路推到实际极限。物理是主干；内容、身份、韵律首先是物理问题 | 裁决 | `DECISION_LOG` 2026-12-10 |
| 产品是什么 | 一个受限、可校准、可复现的分层歌唱发声系统，分两层：第一层是**规范音素身份**（粤语）；第二层是**特定歌手再现**，在规范身份的约束内校准。最终输出是可控、可解释的歌声波形：旋律、可懂的歌词、目标音色、微观纹理 | 架构 | External Evidence Strategy §4；v3.1 §14；D-YUE-01；总架构图 |
| 它不是什么 | 不是通用歌唱合成器；不是运行时注入参考音频的换声或零样本克隆（D3）；不追求泛化，不追求实时。粤语分支提案从 2026-09-24 起就把后两条写成了设计约束 | 裁决、架构 | Route-B DR D3；Sample Learner 裁决 §0；`Cantonese_Exclusive_Physics_Synthesis_Proposal.md`；owner 2026-12-12 |
| 怎么学习 | **逐例学习**：每个样本离线反演出物理参数，参数入库成为知识资产，再聚合成规范参数。学习器是离线工具，不是运行时节点 | 裁决、架构 | owner 2026-12-12；Sample Learner 裁决 §0；Sample Learner 设计 §0 |
| 标准样本是什么 | **两组材料**（owner 2026-12-12 指认）：粤语音素发音，在 `D:\Docs\SS\DSS_project\data_pipeline\` 下的 `polyu_daily`、`polyu_initial`、`polyu_vowel`；歌手人声，在 `D:\Docs\DiffSinger\data` | 裁决 | `DECISION_LOG` 2026-12-12 (e) |
| 什么算完成 | owner 对标准样本材料上的渲染给出 ACCEPT。分层测量照常报告，但不设否决 | 推导 | 由「耳朵裁决」和 v3.1 §14.8 推出 |

「物理做到最好」和「整体好听」不是二选一：后者是目标，前者是路径（2026-12-10 裁定，关闭了此前的口径问题）。

文档里写明过，构件平面只在一种情况下必须放弃：产品转向端到端数据驱动、自然度优先于可控性的范式（`Per_Phoneme_Components_and_Continuous_Speech_Naturalness_QA.md` §III）。owner 的裁定不走这条路：好听是目标，构件架构保持，所以构件平面不放弃。

---

## 2. 十条原则

### 原则 1 — 整体好听是目标，owner 的耳朵是唯一裁决者〔裁决〕

- 原文：「物理优先和整体好听不是矛盾，极致的物理基础上可以建立起整体好听，整体好听依然是目标，但保持项目架构，并不完全排斥架构外的构件。」
- 2026-12-12 再次确认：「我的耳朵是唯一裁决者，机器仪器只做诊断和排序」。
- 2026-12-06 采纳 CHIMERA 的模式：owner 的裁决就是裁决。N≥5 听测组、EP-15 MOS、预先登记的锚点都是参考项，不是阻塞项。
- 测量照做照报。测量失去的是否决权，不是报告义务；测量与裁决矛盾时，两边都记录。
- **禁止**：用仪器数字代替或推翻 owner 的听觉结论；把听测组或 MOS 重新设为阻塞项。

### 原则 2 — 物理是主干：先把物理做到极致，再让神经补余下的〔裁决〕

- 运行读法：「Push the physical chain to its practical limit. Physics is the trunk, not an option. Content/identity/prosody are physical problems first.」
- 声音不对时，第一个问题永远是「缺了哪个物理原因，或哪个物理量没解对」，而不是「加什么模块把它盖住」。
- 动手之前先说出物理原因，以及文献、解剖学或解析解给出的应有值，并注明来源。把常数调到某个指标读数好看，不算修复，哪怕评判器说变好了（CHIMERA 的规则）。
- **一步到位**：范围是「物理发声涉及所有可能模型」（owner 2026-12-12）。一次建全，不再逐项立项、逐项审批、逐项听证。〔推导〕建成之后用消融确认每个机制的贡献。省掉的是审批链，不是归因。
- 一个差距只有处在下面两种情况之一，才能交给神经系统：物理原因已经查明并实现，仍有剩余；或者有证据表明它超出物理可及的范围，这时记为显式例外。
- 这与 2026-10-08 已采纳的判定树一致：物理核心把「是什么」定错了，就修物理；定对了而端到端还不够好，才评估神经能否改善；神经不能改善，回头修物理。

### 原则 3 — 身份归物理构件，神经系统不拥有身份〔架构〕

- 「Component owns identity. Renderer owns realization. Acceptance owns truth.」
- 「Identity's authoritative representation MUST come from an independently verifiable physical/acoustic component.」
- 「Renderer may realize identity; it has no authority to define identity.」
- 「Optimization proxy ≠ Physical observable ≠ Perceptual acceptance」：训练损失下降、谱峰存在、身份被听到，是三件不同的事，不能互相代替。
- 失败不向上爬：某个音区或某个实现层失败，不等于音素构件本身无效（Renderer FAIL ⇏ Component FAIL）。
- 粤语优先（D-YUE-01）：默认身份是粤语，规范参照是 PolyU CLC。
- **禁止**：让神经构件定义或「学出」音素身份；按音素各配一个网络直接出声（架构要求共用渲染器加适配器）。

### 原则 4 — 神经系统是协助者：不越界、可归因、可回退〔裁决〕

- owner 2026-12-12：添加必要的神经系统协助，直到好听；可以是一个或多个动态网络系统，以协助方式嵌入。
- A12 的本意保留为设计原则：神经只学物理输出与人声之间的差距，「a true residual, not a compensatory override」。物理是主干（原则 2），神经是协助者。
- **A12 的数值上限不再是硬锁**（owner 2026-12-12：「A12不维持硬锁」）。进入波形的神经贡献不再受 α ≤ 0.3 的限制。放开的是数值上限。owner 同日确认：「「残差而非替代」和「神经不拥有身份」仍作为设计原则保留」；下面的 WHAT / HOW 权限边界不变。
- A3 和 A12 是这条原则的来历：在冻结的黑箱上，可控性和自然性此消彼长（V1.9 失败的原因）；没有约束的残差网络会变成隐藏的补偿器，重新变回黑箱。
- **神经构件的权限边界**（2026-10-08 采纳的 WHAT / HOW 划分）。物理核心决定「是什么」：几何、F0、共振、声源与声道的结构、能量轨迹、音素与手势的时序。神经渲染器负责「怎么实现」：相位连续、谐波细结构、非周期性、声门的微观变化、频谱细纹理、瞬态细节。原文：「the Neural Renderer may change waveform microstructure, texture, phase/detail, naturalness — and **must not freely change** F0, F1/F2 identity, timing, geometry-derived structure, phoneme identity. Otherwise DSS degrades into just another neural vocoder / DDSP-SVC-style pipeline.」
- 任何神经构件必须同时满足〔推导〕：
  1. 写明它补的是哪个物理缺口；
  2. 同一组刺激同时报告「纯物理」和「加神经」两个结果；
  3. 有开关，关掉就回到纯物理；
  4. 不拥有身份（原则 3）；
  5. 不越过 WHAT / HOW 权限边界。波形上的贡献没有数值上限；
  6. 属于架构之外的，按原则 9 逐案立据。
- 几何与控制平面必须始终是对最终音频的因果控制（D-A10 的第二条能力契约）：固定文本、F0、时序、歌手和随机种子，只改一个构音原语，最终音频必须跟着变。现有的构音干预门只证明了起音事件的信号能到达音频，可信度审计对它有保留。所以加入神经构件之后要重新验证，不能只引用旧的通过记录。
- A10 的提醒仍然有效：纯物理加波形均方误差训练，会收敛到「机械吸引子」。所以规范参数靠逐例求解加耳朵裁决得到（原则 5），不靠端到端训练。

### 原则 5 — 规范参数从标准样本逐例求解，参数是知识资产〔裁决〕

- owner 2026-12-12：基于标准样本粤语发音求解，形成规范参数，作为基础。标准样本的构成见 §1。
- 两组标准样本对应产品的两层〔裁决〕：音素身份的规范参数从粤语音素发音求解；歌手声部的参数从歌手人声求解，并且不得改动音素身份。owner 同日确认，并补充：「但音素发音部分也可以作为逐例学习改动的构件」。〔推导〕读法：「不得改动音素身份」约束的是歌手声部的求解；规范参数本身不是手工定死的，它由逐例学习得到，也可以被逐例学习修改。
- 三条公理（Sample Learner 裁决 §0）：规范音素先验是物理合法性的锚；每个样本是一次独立求解；逐例参数必须入库，聚合成「音素 → 物理参数分布」，不能丢弃。
- 不追求泛化，不等于没有约束。有两条替代约束，缺一不可：物理合法性范围；声源与声道的解耦验证。
- 求解器只能动有物理含义的量。F0、时长、音节边界、声调是冻结输入。参考音频必须与渲染目标是同一遍、同一对齐。
- 学习器是离线工具，不是运行时节点；运行时读取参数库。标准样本只在离线求解时使用；运行时没有参考音频的输入口（D3）。
- 共振峰匹配不能认证一个几何。F1–F3 不识别面积函数：三个方程对 44 个面积，解是一个 41 维的族。从族里选定成员，要靠发音先验（L3 几何）和 owner 的耳朵，不能靠共振峰误差最小。
- 不要把对真实音频的绝对谱包络匹配当作求解目标或验收目标。已有负结果表明它是病态的：模型族本身与真实录音相差约 5 dB，而且差距随元音变化（`DSS_Stage2_RealGeometry_ReTarget_Pilot_Report.md`）。这条是在旧的一维链路上测的，新物理核心建成后要重新检验；重新检验之前它有效。
- 验收估计必须在拟合循环之外、在参数冻结之后运行。拟合得好不等于身份实现了：「Every production Gate MUST run at least one independent acceptance estimator outside the training loop, after parameters are frozen.」逐例学习不追求泛化，这条分离就是替代的约束。
- 求解方法不限〔推导〕：Gauss–Newton、进化策略、混合方法、学习得到的提议器都可以。交付物是落在合法范围内的参数组；要进入正式路径，还需通过独立的验收估计和 owner 试听。

### 原则 6 — 修原因，不用后处理伪造结果〔架构〕

- A9：音色在生成器内部固定，不靠后级滤波。N4：「naturalness must come from the source, not from output EQ」。
- CHIMERA 的对应规则：修原因要有来源；不用 EQ 去凑目标频谱。
- **禁止**：用 EQ、压缩、激励器这类后处理去逼近目标样本的频谱或响度。
- **允许**：不影响音色的统一增益，例如播放归一化和 A/B 的响度配平。

### 原则 7 — 证据必须真实、可复现〔裁决〕

- 不伪造证据，不倒填证据。「This changes who judges, not what is measured or written down.」
- 负结果是一等结果：保留它的证据 JSON 和决策日志条目。
- 门的三个组，各司其职：STOP 组失败就停，不解释，不重跑掩盖；SIGNAL 组只给方向；JUDGMENT 组的裁决权在 owner 的试听。没有任何单一的机器指标能让一个阶段通过。
- 措辞纪律：没有门证据的「必须」「不可能」一律写成假设；数值目标一律标注「未验证」。把假设写成设计目标，再被后来的报告当成已验证的上限引用，是证据链出问题的标准路径。
- 反循环：在系统自身输出上训练的打分器，不得单独作为质量里程碑的门槛；机器指标不得单独定义「更好听」。
- STOP 门照常停止，试听裁决不能覆盖它们：「That is contract integrity, not taste; an owner verdict cannot override it.」
- 同一输入两次渲染逐位相同。声明通过之前，必须重新生成证据文件。

### 原则 8 — 一次实验只改一件事；先听后立〔架构〕

- 调参期间评判器冻结。改阈值是仪器修理，走自己的决策记录，绝不搭车。仪器修理不等于放宽门槛。
- 每个实验是一个假设加一处改动。所有实验都记录，包括回退的。
- 失灵的代理不能当证据：某个仪器在某种刺激上与听者判断的一致率为零或方向相反，那么在这种刺激上它只能被记录，不得被引用来支持结论。
- 接受一个负结果之前，先审计仪器。10 月那条弧线里，每一个「失败」最后都追到了仪器缺陷，而不是系统缺陷（`DSS_Stop_Acceptance_Development_Briefing_2026-10-27.md` §7）。
- **先听后立**〔推导，由 2026-12-12 (d) 的强制顺序推广而来〕：任何声音变更进入正式路径（规范音素包、运行时长度、golden）之前，owner 必须先听过并给出 ACCEPT。采纳是一个完整提交；golden 重祝福时写明有意改变了什么声音。
- 听觉得来的采纳不是永久的通行证：它可以被之后的试听推翻（Sample Learner 裁决的方法学规则 M1）。所以裁决必须连同刺激文件一起保存。

### 原则 9 — 架构外的构件不预先排斥，但逐案立据〔裁决〕

- 原文：「Each one still needs its own case: stated gap, motivation, rollback path, and a principal ruling. Nothing is slipped in silently.」
- 准入条件：不破坏两层的职责、接口和验收定义；身份不变；改进能归到具体的层；收益不以身份漂移为代价。
- 外部方案先分类再用（R1–R5）：直接复用、借来改、最小验证、自研、终止。成熟方案优先借用，不重复造轮子，但要先判断三件事：是不是同一个问题；解决到什么程度；在 DSS 的约束下是否仍然有效。
- 借不来或不合用的，从第一性原理自研。无论借还是自研，都要能追溯到物理原因。

### 原则 10 — 分层可追溯，连续渲染〔架构〕

- 文本永不直接生成音频。音素编码、几何表示、波导渲染、残差生成是四份独立的契约。
- 可解释：每一层的输出都能追溯到具体的生理或声学机制；不允许无法审视的黑箱潜空间。
- 不做逐音素渲染再拼接；永远是先规划轨迹，再连续渲染。振荡器和滤波器状态跨音素边界连续；禁止 10 ms 帧拼接。
- D7：`G_t = f(phoneme_t, 6D_t, context, singer)`。同一个元音在不同的 F0、上下文、歌手下，不得塌缩成同一个几何。
- 每项改进都要能说出它来自哪一层。权威是分开的：Identity ≠ Geometry ≠ Acoustic realization ≠ Renderer ≠ Perception；任何一个模块不得同时持有两种权威；下游的优化不得重新定义身份；禁止跨层补偿，失败要说出它属于哪一层。
- 数据和文本都不直接生成波形，永远经过「身份 → 几何 → 物理 → 波形」。

---

## 3. 架构：保持什么，开放什么

### 3.1 保持〔裁决、架构〕

2026-12-10 的硬约束行原文：「Route-B (phoneme → tract geometry → L3 physical vowels), 19-node → 44-seg geometry, `PHN_DIM = 58`, A12 α ∈ [0, 0.3], Zbio `7fbbc64d3ae38b54`, D-YUE-01, canonical golden render.」其中 A12 的数值上限已由 owner 在 2026-12-12 解除（§7 第 3 项），移到 §3.2 的开放项；其余各项保持。

- **四层因果栈**（v3.0）：L1 因果控制器、L2 生物潜空间、L3 物理渲染器、L4 神经残差；以及 v3.1 加在它上面的层次：Language、Component、Score、Trajectory、Realization、Acceptance。
- **主路径**（Route-B / B-b）：音素 → 19 节点几何 → `GeometryAdapter` → 44 段 → L3 层 → `y_dsp` → L4 残差 `y_final = y_dsp + α·v`。
- **几何契约**（D6 冻结、D7 锁定）：19 节点 B 样条到 44 段。不另造几何表示。
- **冻结的是接口，不是渲染器后端。** 构音总谱契约（Articulatory Score）是 `A44(t) + nasal(t) + events(t) + F0(t) + timing(t) + speaker condition`；所有后端消费同一份总谱，过同一组门（Architecture Shift DR §3o）。这是 §3.2 开放 L3 层物理实现的架构依据。
- **D-A10 登记的三条能力契约**（principal 批准时称为不可移除）：① 词由音素构件组合而成，不需要词级样本；② 几何与控制平面必须是对最终音频的因果控制（见原则 4）；③ 逐声部补全是明示的运行成本，不是架构失败。
- **层归属**：Component 拥有音素身份；Trajectory 拥有自然度（协同发音、F0、时长、能量）；Realization 拥有质感和歌手适配，但不得定义音素；Acceptance 拥有各层的真值，不负责修补。
- **音色的既定约束**：D3，歌手身份通过训练逐歌手适配器获得，从不在生成时注入；A9，见原则 6；Zbio 冻结，适配是在它上面加适配器，不重训。
- **已经结束、不复活的路**（除非有新裁决）：VITS 上的控制适配器（V1.9）；没有音素的全 GPU 歌词路线（V4.2-C2，暂停）；M6B GAN（已终止）；Phase 2.5 增强层（已证伪，A9 由它而来）；Phase 2.0 的共振峰谐振器时代。
- **现行有效的裁决**：元音几何阶梯的 L3 档（下称 **L3 几何**，指「解剖包络、有界声门开度、口腔收缩位置」这一组先验）是官方的元音几何方案；女声（0.145 m）是项目默认声部；SRC-B 被拒，`LF_TEMPORAL_STRUCTURE_DEFICIT` 已被证伪；内容仪器只作诊断。

### 3.2 新方向开放的部分

这些开放项已由 owner 于 2026-12-12 批准，登记在 `DECISION_LOG` 2026-12-12 (e)。`AGENTS.md` 已指向本文件。`DSS_Engine_Contract.md` 里 C3 和 C5 的表述，以及对应的检查，在 Phase 0 剩余的工作里一起更新。

| 开放项 | 现状 | 现在允许什么 | 不能碰什么 |
|:--|:--|:--|:--|
| L3 层的物理实现 | 44 段无耗 Kelly–Lochbaum 格子；固定的声门并联阻抗和唇反射系数；每段均匀的壁损；可选鼻腔分支。2026-10-06 的 Rev2 裁决限定「no renderer modification」，2026-10-10 起渲染器冻结，只经有范围的例外解冻 | 物理发声涉及的所有可能模型都在范围内，例如：随频率和面积变化的黏热损耗、有顺应性的管壁、唇辐射、声源与声道的相互作用、狭窄处的湍流噪声、侧分支（鼻、梨状窝、鼻窦）、声门下系统、分数延迟。可以移植 CHIMERA 的机制 | 输入仍是几何契约的输出（A19(t) 映射到 44 段，加上鼻音、闭合、事件参数）；输出仍是波形；参数有物理含义和单位；结果确定 |
| 声源层 | v6 LF-RD 参数化脉冲。源层已由 SRC-2026-12 解冻 | 允许用自激振荡的物理声门（质量–弹簧、黏膜波）替代 LF-RD，声门面积与声压相互作用〔裁决〕。LF-RD 保留为回退和对照〔裁决，owner 同日确认〕 | 不得用黑箱声码器或扩散模型做声源；F0 仍是指定输入 |
| A12 的数值上限 | 代码里 `ALPHA_MAX = 0.3`；契约 C3 由 `verify_contract.py` 和 `verify_smoke.py` 检查 | 不再是硬锁。进入波形的神经贡献没有数值上限 | 原则 3 和原则 4 仍然有效。代码、契约和检查在 Phase 0 一起更新；更新之前它们照常运行 |
| 求解器 | Gauss–Newton；手写的 (1+11) 进化策略 | 任何求解方法，包括混合 | 只求解有物理含义的量；结果落在合法范围内 |
| 神经构件 | L4 有界残差（flow-M6）。生产用的神经渲染器处于冻结状态，DR2 写明「remains NOT unfrozen」 | 原则 4 允许的协助角色；架构之外的按原则 9 逐案立据 | 不拥有身份；不越过 WHAT / HOW 边界；不静默进入 |
| 外部代码 | 2026-12-06 起不授权 CHIMERA 代码、移植或 FDTD 工作 | 可以移植 CHIMERA（MIT 许可）和其他成熟实现的机制与代码。移植后的构件在 L3 层内部，一次渲染，归属清楚。owner 的读法：「排除两个引擎各出一段声音再混接，把物理机制移植进 L3 层不算合并」 | 不整体换成 CHIMERA 引擎；不做两个引擎的混合渲染 |
| 规范参数的取值 | 规范句子路径自 2026-12-12 (f)（D-YUE-03）起为女声 0.145 m + L3 载波（a/e/i/o/u，`pcf1_yue_l3_female.json`）；其余八个韵母仍是 zh 剖面，CV 路径、歌路径和渲染器默认仍是 0.175 m、携带 zh 元音空间 | 女声 0.145 m 为默认；L3 几何为官方方案；从两组标准样本逐例求解 | 进入正式路径之前必须有 owner 的试听 ACCEPT；载波和它求解时的长度成对使用 |
| 审计与分期审批 | 每个新阶段之前必须完成 Research Audit；源层逐臂推进 | 审计是工具：便宜而且能定案时才做，不再作为前置门槛 | 证据真实性（原则 7）和归因（原则 8）不放宽 |
| 算力、实时与输出格式 | 离线 Python 路径，没有实时保证。v4.0 另有 RTF 层级（冲刺 < 0.02，阶段验收 < 0.05，硬上限 ≤ 1.0），源层改动不得使整链 RTF 劣化超过 10% | 这条路线不追求实时：RTF 不作为验收条件，允许高的内部采样率和大的算力 | 渲染器在各设备采样率下保持有限输出（契约 C1）；逐位可复现 |

### 3.3 硬锁（STOP 门）

试听裁决不能覆盖这些锁。改锁是 owner 的决策，不是修 bug：先开决策记录，写入 `DECISION_LOG` 和 README 摘要，再在同一个提交里更新契约文件和检查（`DSS_Engine_Contract.md` §3）。

| 锁 | 内容 | 检查 |
|:--|:--|:--|
| 几何契约（D6、D7） | 19 节点 B 样条经 `GeometryAdapter` 到 44 段；面积下限 0.3e-4 m² | `verify_contract.py`、`verify_smoke.py`（C5） |
| `PHN_DIM = 58` | Stage-2 词汇表宽度。唯一允许的 Stage-2 改动是 `m6_flowmatch.py:334` 的条件接口 | `verify_smoke.py`（C4） |
| Zbio | `bio_latent_final.pth` 的 sha256_16 为 `7fbbc64d3ae38b54`（v1.1） | 训练脚本断言 |
| 粤语身份（D-YUE-01） | 默认 `target_language` 是 `yue`；`dss_runtime.py` 与 `cpp/runtime_contract.h` 是镜像对，保持同步；7 个元音锚点来自 `yue_identity_registry.json`；`LEGACY_ZH_VOWELS` 不得编辑；PolyU 不得用作普通话目标 | C6、`verify_yue_p1.py` |
| 确定性 | 同一输入两次渲染逐位相同 | C2、`verify_render_golden.py` |
| golden 渲染 | 正式路径的渲染哈希与 `golden/render_baseline.json` 一致 | G1 |
| 连续缓冲 | 每句一个连续的 float32 缓冲，不做逐音素波形拼接 | C7 |
| KAN 集成 | 生产路径用 `arith_u`；没有重跑 P1 和 A4 认证，不得改回对数域平均 | — |
| 仓库卫生 | 不跟踪构建产物和超过 1 MB 的二进制；`M1_verification/vits-main/` 不动 | H1 |

A12 的数值上限原来也在硬锁里。owner 于 2026-12-12 裁定它不再是硬锁，所以移到 §3.2 的开放项（§6 的 S16）。

---

## 4. 开发方式

### 4.1 循环（参考 CHIMERA 的爬坡法，裁决者是 owner）

1. **听。** owner 听正式路径和标准样本，说出最伤听感的地方。
2. **定假设。** 写下三件事：物理上错在哪里；应有的值是多少、依据是什么（文献、解剖学或解析解）；准备改什么。先查文献和成熟方案；审计在这一步是工具，不是门槛。
3. **改一处。** 实现或求解。
4. **量。** 冻结的仪器照测照报，纯物理和加神经都报。
5. **再听。** owner 给出 ACCEPT、REJECT 或 UNDECIDED。
6. **记。** 写实验记录，包括回退的。只有 ACCEPT 的才进正式路径，并重祝福 golden。

每次试听裁决记一个块：问题、刺激文件、响度是否配平、STOP 失败和反向的信号门、裁决、日期和听者。实验记录集中放在一个文件里，位置在 Phase 0 确定。

### 4.2 起步阶段怎么同时做到「一步到位」和「一次一处」

- 物理发声涉及的所有可能模型一次建全。每个机制先对照解析解核对实现（均匀管、锥管、单结）。深收缩剖面必须纳入对照：DEF-01 报告把 KL 格子的失效定位在这里，而 L3 几何正是「窄收缩对宽咽腔」的剖面。
- 新核心以开关接入，开关关掉时输出与改动之前逐位相同。在 owner 接纳之前，旧格子保持可选，用于对照和回退。
- 第一次对照是「完整核心对现状」，由 owner 听。
- 然后逐个关掉机制做消融，确认各自的贡献。
- 此后的调叔回到一次一处。

### 4.3 不再沿用的做法

- 把 Research Audit 或第三方评审当作每个阶段的前置条件。
- 逐臂立项、通过一臂再立下一臂的推进方式。
- 用听测组规模、MOS 门槛或 ASR 数字做阻塞。

### 4.4 保留的工程快环

任何改动之后跑 `verify_smoke.py`；改到渲染器、声道或运行时，再跑 `verify_contract.py` 和受影响的门；改到正式路径的声音，跑 `verify_render_golden.py`。这套检查只防止无声的工程漂移，不是验收。

---

## 5. 方案各阶段在本宪章下的位置

| 阶段 | 做什么 | 守住的原则 | 进入下一阶段的条件 |
|:--|:--|:--|:--|
| 0 立规 | 已完成：决策日志条目 2026-12-12 (e)，`AGENTS.md` 指向本文件，开放项和取代项的登记（本文件 §3.2、§6）。剩余：更新 `DSS_Engine_Contract.md` 里 C3 和 C5 的表述以及对应的检查（同一个提交），修订 Sample Learner 裁决红线 B5 的字面，README 摘要，三张图的版本说明，定下实验记录的位置 | 7、8 | 剩余工作完成 |
| 1 基线与评判器 | 标准样本已指认（§7 第 1 项）。正式路径在两组标准样本上建基线集；现有仪器在这组材料上跑一遍，并用 owner 已有的裁决检验它们的排序是否一致（重定向优于现状；300 Hz 优于 150 Hz；几何阶梯的 L3 与 L0 听不出差别；SRC-B 被拒）；之后冻结 | 1、8 | 仪器的排序与已有裁决不矛盾 |
| 2 物理核心，一步到位 | 在几何契约接口后面把物理发声涉及的所有可能模型一次建全；对照现状；消融归因 | 2、3、6、10 | owner 对「完整核心对现状」给出 ACCEPT |
| 3 规范参数 | 第一批已做（2026-12-12 (f)，D-YUE-03：五个元音的女声 L3 载波 + 规范句子路径长度 0.145 m，golden 已重祝福）。继续对两组标准样本逐例求解：其余八个韵母、`oe`/`e` 在女声长度上重认证，然后是辅音；入库；owner 试听；采纳提交（规范音素包、运行时长度、golden 重祝福、相关的门） | 5、8 | owner 的试听 ACCEPT，采纳提交完成 |
| 4 序列 | 协同发音、辅音手势与事件、随音高变化的几何；连续渲染 | 10 | 同上的试听循环 |
| 5 神经系统 | 在纯物理结果之上加协助：反演提议器、参数先验、残差补全；逐个立据 | 4、9 | 每个构件都有「纯物理 / 加神经」对照和 owner 裁决 |
| 6 爬坡 | 按 §4.1 的循环持续改进，直到 owner 判定整体好听 | 1、8 | owner 判定整体好听 |

### 5.1 这个方向要面对的反证

新方向不是在空白处下注。下面三条是它必须正面回答的证据。写在这里，是为了既不让后来的代理忽略它们，也不让它们被当成已有定论。

1. **外部的天花板。** 手工调校、积累了近 20 年的发音合成器 VTL，自然度 1.51/5；DSS 的混合链路（含学习式补全）3.67/5，仍以 1.33 分输给 DDSP-SVC。2026-12-09 的审计据此认为，纯物理链路的天花板约为 1.5。本方向的前提是：一次建全的物理核心，能高于这个数。
2. **内部的结构性上限。** 在旧的物理骨架上，A12 把残差限制在 `y_dsp` 能量的 30% 以内；mel 增量补全在两个容量上都失败，感知上零移动。当时的结论是：「The physics-primary skeleton carries too little signal for ANY bounded completion layer to reach naturalness parity.」（Architecture Shift DR §3m）。新方向换掉的是这个结论的前提，即物理骨架；结论本身没有被推翻。owner 已于 2026-12-12 裁定 A12 的数值上限不再是硬锁，所以两条线里的第一条不再构成约束。第二条仍然是关于那种补全方法的证据：新骨架上补全能不能到位，要重新测。
3. **「物理链路不承载元音身份」。** Architecture Shift DR 写过「the physics chain alone carries no vowel identity for any voice」。这条针对的是旧的几何和音区，不是物理本身（§6 的 S5）。但它提醒：身份问题不会因为换了物理核心就自动解决，规范参数（阶段 3）同样是硬骨头。

---

## 6. 旧规则对照：已被新方向取代的规则（owner 2026-12-12 逐项确认）

旧文档里的下列规则与新方向冲突。owner 于 2026-12-12 确认它们被取代：「十五项旧规则的取代，逐项确认」。S16 由 §7 第 3 项的裁决产生。确认之后，后来的代理不要再按这些旧规则办事，也不要按它们拒绝干活。登记在 `DECISION_LOG` 2026-12-12 (e)。

**确认之前的依据强弱（留作记录）。** S7 出自 2026-12-06 已入日志的裁决。S1、S2、S6、S12、S13、S14 原先只有 owner 2026-12-12 在会话中给出的方向作依据，日志里没有对应条目。S3、S4、S5、S8、S9、S10、S11、S15 是起草者根据 12 月的裁决和证据作出的判断。确认之后，它们同等有效。

| # | 旧规则 | 出处 | 新方向下 |
|:--|:--|:--|:--|
| S1 | 「Until then this entry authorizes **no** CHIMERA code, port or FDTD work」；方向问题只能由触发器 T1–T5 重开。设计侧的同一条：源层解冻 DR §5.4 写「不支持在此时把 tract 换成 FDTD（CHIMERA）」 | `DECISION_LOG` 2026-12-06 方向处置；`DSS_Source_Layer_Unfreeze_DR_2026-12-06.md` §5.4 | 被 owner 2026-12-12 的方向取代，相当于 owner 行使了 T4。不换引擎这一条不变：继续在 DSS 架构内做物理 |
| S2 | 「No phase may proceed to experiment execution without an attached Research Audit」 | `Research_and_Mechanism_Alignment_Pre_Requirement.md` §5.4；README 的「Mandatory Research Audit」 | 降为工具（§3.2） |
| S3 | 「Immediately stop further optimization of KL/KAN/GeometryAdapter」；「a neural-primary renderer … must carry vowel contrast itself」 | DA9 执行简报的 Principal's Decision（2026-10-01） | L3 的物理实现重新开放，物理核心成为主线。KAN 和 GeometryAdapter 的接口仍然冻结；是否重新优化它们，owner 没有裁决，维持不动 |
| S4 | 哲学从「物理解释一切」转为「神经模型负责感知细节」；L4 是「PRIMARY perceptual completion layer」；principal 架构裁决 `6b09e16`：per-voice formant learning **IS the architecture**；总架构图写 L4「Carries vowel identity per voice」 | Architecture Shift DR §1–§2、§3m–§3n（2026-09-30 至 10-01）；`DSS_Complete_Architecture_Diagram_v4.1_D-A1.svg` | 强调点反转：物理先承载到极限，L4 只补物理承载不了的部分，并且不拥有身份。「物理约束、参考落地、神经补全」这个分层本身保留。当时反转的理由见 §5.1 第 2 条 |
| S5 | 「DEF-01 showed L3 alone cannot carry vowel identity」；「the physics chain alone carries no vowel identity for any voice」；渲染器的一半「already correct」；声道侧「fully exonerated」 | Architecture Shift DR §1、§3m；Route-B 改进指引 §0；DR2 的 B7 | 不能再引用来证明物理链路已到头。同一份 Architecture Shift DR 也写了「the blocker is NOT the renderer family」和「The real-geometry chain at 385 Hz carries full vowel contrast」。DEF-01 报告把 KL 格子的失效定位在深收缩剖面的多结散射：解连续波动方程的 chain 和 FDTD 在同一剖面上仍有共振峰。2026-12-11 进一步定位到认证面积函数携带的是 zh 元音空间；重定向后的方向已被耳朵接受 |
| S6 | 源层按 SRC-B、SRC-C 逐臂推进，通过之后才接线 | Source Layer Unfreeze DR；2026-12-06 的路线表 | 被「一步建全的物理核心」取代。SRC-B 的 REJECT 和 `LF_TEMPORAL_STRUCTURE_DEFICIT` 被证伪，两条仍然有效，作为负结果保留 |
| S7 | 入口规范 Gate 1 的 ASR 自动拦截、Gate 3 的正式听测组、EP-15 的 MOS | `DSS_Rendering_Quality_Experiment_Entry_Specification_20251025.md`；EP-15 | 2026-12-06 已降为参考，在此重申 |
| S8 | 把 `tract/ref_fd_solver.py` 称作「独立 FDTD 参照」 | 该文件的文档字符串和若干报告 | 更正：它用状态空间求逆计算同一个格子递推式的频响，文件自己写的是「two solvers, one model」。真正的 Webster 求解器（`tract/webster_pinn.py`、`cpp/fdtd_webster.cpp`）解的也是同一个一维平面波模型类别。两者验证的是实现是否正确，不是这个模型类别的物理充分性 |
| S9 | 红线 B5「Source layer remains LF-RD three-phase flow」；「Each instance is an independent L-BFGS inversion」 | Sample Learner 裁决 §0、§2 | 红线的本意保留：不许黑箱替代声源，只动有物理含义的量。owner 已裁定允许自激振荡的物理声门替代 LF-RD；求解方法不限。两句的字面在 Phase 0 修订 |
| S10 | D-A9 生存门：DSS 输了就改用 DDSP-SVC 类架构 | Architecture Shift DR §3c | owner 已裁定保持架构，生存门不再适用 |
| S11 | 目标表述：「the goal of DSS is not: "Generate a roughly similar-sounding result." but rather: **Establish a normative, executable, composable pronunciation object.**」 | `DSS_C3_new_Perception_Gate_Reassessment.md` | 早于 2026-12-10 的裁决。产品的形态仍然是规范、可组合的发音对象，但验收目标是整体好听，由耳朵裁决 |
| S12 | RTF 层级（冲刺 < 0.02，阶段验收 < 0.05，硬上限 ≤ 1.0）和「源层不使整链 RTF 劣化 >10%」；v4.0 的 Tier-3「blind human A/B/MOS with statistical significance」 | `DSS_Architecture_v4.0_Plan.md` §6.5–§6.6；源层解冻 DR 的 G-SRC-7 | 这条路线不追求实时，RTF 不再是验收条件；统计听测已被耳朵裁决取代 |
| S13 | 留出条件（held-out）评估和泛化要求；留出清单在任何一臂之前冻结 | `DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md`；源层解冻 DR | 逐例学习不以泛化为目标，留出评估不再是验收条件。替代的约束保留在原则 5：验收估计必须在拟合循环之外、参数冻结之后运行 |
| S14 | 路线图 E0–E5：E1 端到端评估为最优先，神经渲染器可行性到 E3 才开始 | `DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md` §3 | 路线图被 §5 的阶段取代。WHAT / HOW 边界和判定树保留，并入原则 2、4 |
| S15 | 措辞：B-a（音素条件化的 L4 残差）记为「FALSIFIED at capacity」 | `DSS_V4.2-B-b-02_SP-Q_Report.md`；`DSS_Credibility_Audit_2026-10-02.md` | 可信度审计的读法更准确：它是 A12 预算下的结构性界限（预算 ≤ 0.3 使可达 ≥ 0.9 不可能），不是经验证伪。A12 的数值上限已不再是硬锁，这条界限不再约束设计 |
| S16 | A12 α ∈ [0, 0.3] 列为硬锁和 STOP 门 | `DECISION_LOG` 2026-12-10 的硬约束行；`DSS_Engine_Contract.md` 的 C3；`AGENTS.md` 的 STOP 清单 | 由 §7 第 3 项产生：数值上限不再是硬锁。A12 的本意保留为设计原则（原则 4） |

---

## 7. owner 的裁决（2026-12-12）

owner 对草案提出的八件事逐项裁决。下面第二列是原话，第三列是执行读法。登记在 `DECISION_LOG` 2026-12-12 (e)。

| # | 事项 | 裁决原文 | 执行读法 |
|:--|:--|:--|:--|
| 1 | 标准样本 | 「标准样本，粤语音素发音：D:\Docs\SS\DSS_project\data_pipeline\polyu_daily D:\Docs\SS\DSS_project\data_pipeline\polyu_initial D:\Docs\SS\DSS_project\data_pipeline\polyu_vowel；歌手人声：D:\Docs\DiffSinger\data」 | 两组材料。**粤语音素发音**在仓库的数据管线里：`polyu_vowel` 是 9 个韵母的男女声读音，带锚点文件 `l2_anchors.json`；`polyu_initial` 是 20 个声母的男女声读音；`polyu_daily` 是 255 段日常语句录音，带清单。**歌手人声**的材料在 `D:\Docs\DiffSinger\data\cantonese\`：按该目录的 README，它由 CLS 对齐语料生成，1657 段 44.1 kHz 的演唱片段，一位歌手，带音素对齐和音符。起草者原先建议的 `yueding` 整曲不作标准样本。两层分工已由 owner 同日确认，并补充「但音素发音部分也可以作为逐例学习改动的构件」 |
| 2 | 「一步到位」的范围 | 「一步到位的范围是指物理发声涉及所有可能模型」 | 物理发声可能涉及的每一个模型都在范围内，一次建全，不是从一份固定的清单里挑。建成后的消融归因，以及「先参数、后序列」，不变（§4.2、§5） |
| 3 | A12 | 「A12不维持硬锁」 | 数值上限 α ≤ 0.3 不再是硬锁，进入波形的神经贡献没有数值上限。A12 的本意（残差而非替代、神经不拥有身份）作为设计原则保留（原则 4），这一读法已由 owner 同日确认。代码、契约 C3 和检查在 Phase 0 一起更新 |
| 4 | 声源层 | 「允许自激振荡的物理声门替代 LF-RD」 | 允许。LF-RD 保留为回退和对照（owner 同日确认）。红线 B5 的字面在 Phase 0 修订 |
| 5 | 旧规则的取代 | 「十五项旧规则的取代，逐项确认」 | §6 的 S1–S15 全部确认 |
| 6 | 「合并被排除」的读法 | 「排除两个引擎各出一段声音再混接，把物理机制移植进 L3 层不算合并」 | 按原话执行 |
| 7 | 评判器 | 「我的耳朵是唯一裁决者，机器仪器只做诊断和排序」 | 与原则 1、8 一致 |
| 8 | 落位与效力 | 「批准后让 AGENTS.md 指向这份文档」 | 本文件自 2026-12-12 起生效；`AGENTS.md` 已指向本文件 |

---

## 8. 偏离的处理

**什么算偏离**：违反 §2 的任何一条原则；触碰 §3.3 的任何一把锁；没有立据就引入架构外的构件；把 owner 没听过的变更写进正式路径。

**怎么处理**：停下来，带着证据报告 owner。不绕行，不先做后补。

**谁能改原则**：只有 owner 的新裁决。原则 1–10 都来自裁决或已采纳的架构，所以都可以被新裁决修改，但必须留下决策日志条目，并回头修订本文件。

**代理认为某条原则挡路时**：提出最小例外请求，写明缺口、动机和回退路径，等 owner 裁决。

---

## 9. 术语

| 术语 | 含义 |
|:--|:--|
| **L3 层** | 架构里的第三层，物理渲染器。本文件说「L3 的物理实现」时指它 |
| **L3 几何** | 元音几何阶梯的第三档：「解剖包络、有界声门开度、口腔收缩位置」这组先验之下的拟合。决策日志 2026-12-12 (c)(d) 里说的「L3」是它，不是 L3 层 |
| 物理核心、物理链路 | L3 层里的全部物理机制：声源、声道传播、损耗、管壁、辐射、湍流、侧分支，以及几何到面积的接口 |
| 神经系统、神经构件 | 任何学习得到的组件 |
| A12 | v3.0 的公理「残差而非替代」。它的数值上限 α ≤ 0.3 自 2026-12-12 起不再是硬锁 |
| 规范参数 | 每个音素（以及每个声部）的规范物理参数组，存放在规范音素包里；由标准样本逐例求解得到，落在物理合法范围内 |
| 标准样本 | owner 于 2026-12-12 指定的两组材料：粤语音素发音（`polyu_daily`、`polyu_initial`、`polyu_vowel`）和歌手人声（`D:\Docs\DiffSinger\data`）。见 §7 第 1 项 |
| 正式路径 | `render_sentence_runtime.py`、规范音素包 `pcf1` 和 golden 基线覆盖的那条渲染路径 |
| 一步到位 | 物理发声涉及的所有可能模型一次建全，不逐项立项审批；不免除归因和试听 |
| 评判器 | 裁决者是 owner 的耳朵；机器仪器只做诊断和排序 |
| 门的三个组 | STOP：契约完整性，失败就停。SIGNAL：只给方向，照测照报。JUDGMENT：裁决权在 owner 的试听 |

---

## 10. 开工前自检

1. 这次改动补的是哪个物理原因？
2. 有没有碰 §3.3 的锁？碰了有没有决策记录？
3. 是不是架构外的构件？有没有立据？
4. 评判器改了吗？改了就是仪器修理，要单独记录。
5. 纯物理和加神经的结果都测了吗？
6. 证据文件重新生成了吗？
7. owner 听过了吗？没听过的东西有没有进正式路径？
8. 实验记录写了吗，包括回退的？

---

## 11. 出处

- `docs/status/DECISION_LOG.md`：2026-12-06 PERCEPTUAL AUTHORITY；2026-12-06 DIRECTION DISPOSITION；2026-12-10 目标裁决；2026-12-11 元音身份定位；2026-12-12 (b)(c)(d)；2026-12-12 (e) 本文件的批准和八项裁决。
- `docs/architecture/DSS_Architecture_v3.0.md`：§1.1 愿景；§2.1 公理 A3、A6、A10、A12；§2.2 设计原则；§14 产品定义、层归属、连续渲染、分层验收。
- `docs/reports/DSS_Hierarchical_Singing_Realization_Architecture_2026-10-03.md`：§1 产品定义；§2 层契约；§7 架构硬约束。
- `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md`：D1–D7；§8 与 KAN 的分工。
- `docs/reports/DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md`：§1 P1–P4；§5 三条冻结原则；§8.1–§8.2 验收原则与身份权威。
- `docs/reports/DSS_Architecture_Shift_Decision_Record.md`：§1–§2；§3c D-A9；§3m 结构性上限；§3n D-A10 能力契约；§3o 构音总谱接口。
- `docs/reports/DSS_DA9_Executive_Briefing_and_Decision_Points.md`：§3 三层定位；§6 决策点；Principal's Decision。
- `docs/reports/DSS_DA9_HeadToHead_Verification_Report.md`：A12 的登记偏离。
- `docs/reports/DSS_Stage2_Close_DEF01_Report.md`：KL 格子在深收缩剖面的失效定位。
- `docs/reports/DSS_Stage2_RealGeometry_ReTarget_Pilot_Report.md`：绝对包络匹配是病态的。
- `docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`：外部物理链路的自然度天花板。
- `docs/reports/DSS_Stop_Acceptance_Development_Briefing_2026-10-27.md`：§7 接受负结果之前先审计仪器。
- `docs/reports/Per_Phoneme_Components_and_Continuous_Speech_Naturalness_QA.md`：§III 构件平面何时才该放弃。
- `docs/reports/DSS_Credibility_Audit_2026-10-02.md`：B-a 的结构性界限；构音干预门的保留意见。
- `docs/reports/DSS_Rev2_Principal_Ruling_Disposition_2026-10-06.md`：当轮的范围限定。
- `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`：§0；§5 A12 与辅音能量的取舍。
- `docs/architecture/DSS_Timbre_Identity_Resolution.md`：§4 的既定约束（D3、A9、A12、Zbio、D6）。
- `docs/rulings/Sample_Learner_Implementation_Ruling.md`：§0 定位基线；§2 红线。
- `docs/architecture/DSS_Sample_Learner_Architecture_Design_20261101.md`：§0 学习器是离线工具。
- `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md`：§2 R1–R5；§4 两层产品定义与准入条件。
- `docs/reviews/DSS_vs_CHIMERA_Engineering_Comparison_2026-12-06.md`：§6 现行政策；§9 方向处置。
- `docs/reports/DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md`：§2 WHAT / HOW 边界；§3 判定树。
- `docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md`：§1 方向法则；§2 权威分离；§8 禁止跨层补偿。
- `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md`：设计约束（不追求实时和泛化）；措辞纪律。
- `docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md`：§5.4；§5 的门表（STOP / SIGNAL / JUDGMENT；G-SRC-7、G-SRC-11、G-SRC-12）；§6 回滚与不变性。
- `docs/design/DSS_Architecture_v4.0_Plan.md`：RTF 层级；Tier-3；反循环；外部资产是候选移植。
- `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md`：B7；「Production Neural Renderer remains NOT unfrozen」。
- `docs/design/DSS_C3_new_Perception_Gate_Reassessment.md`：早于 12-10 的目标表述。
- `docs/engineering/DSS_Engine_Contract.md`：§1 不变量；§3 改动政策。
- `docs/architecture/Research_and_Mechanism_Alignment_Pre_Requirement.md`：§5.4（被降为工具的那一条）。
- `D:\Docs\DiffSinger\data\cantonese\README.md`：歌手人声材料的构成。
- `D:\Docs\chimera-vocal-synth\docs\hill-climb\README.md`：爬坡法规则。
- `DSS_project/tract/ref_fd_solver.py`、`DSS_project/tract/webster_pinn.py`：S8 更正的依据。

---

## 附：三张架构图的现状

`Diagrams_and_Visuals/` 里的三张图是 2026-09-24 和 2026-10-30 的快照，内容早于 2026-12-06 之后的裁决，本文件不修改它们。读图时注意两点：

- **L4 是否承载元音身份，两张图说法相反。** `DSS_End_to_End_Flow_Diagram.svg` 写 L4 只做质感，「L4 carries no phone identity」；`DSS_Complete_Architecture_Diagram*.svg` 的 L4 框写「Carries vowel identity per voice」。同一张总架构图的指引目标一行又写「vowels = geometry … L4 = texture」。本文件按 owner 的裁决处理：元音身份归物理几何，L4 只补余下的部分（原则 3、4，§6 的 S4）。
- **图中的「FDTD 交叉验证」只验证实现**，不验证物理充分性（§6 的 S8）。

Phase 0 剩余的工作里，给三张图加一行版本说明，指向本文件。**已执行（2026-12-14）**：三张 SVG 各加了指向本文件的一行版本说明（L4 只辅助、元音身份归物理几何；规范音色 = 女性 L3 载波 @0.145 m）。

**Phase 0 关闭（2026-12-14）。** 除上图注外，本次提交还做了：`DSS_Engine_Contract.md` C3 改写为「余项形式 + 已声明的上限」（数值是组件参数，不是策略锁），C5 扩展到「载波 + 身份长度」对，`verify_smoke.py` / `verify_contract.py` 的 `A12_RESIDUAL` 检查一并改；`Sample_Learner_Implementation_Ruling.md` 的 B5 与方法学条目按 §6 S9 改写；实验记录位置定为 `docs/status/EXPERIMENT_LOG.md`（裁决索引 R-1…R-8，一条裁决一个块）。无声音变化，golden 不变。

---

## 附：这次通读的范围

- `Diagrams_and_Visuals/`：三张图，提取了全部文字标签。
- `docs/architecture/`、`docs/rulings/`、`docs/engineering/`、`docs/external_evidence/`：起草者读了其中的关键文档（见 §11），写进本文件的段落都核对过原文。
- `docs/design/`、`docs/legacy/`、`docs/reviews/`、`docs/checklists/`：只读代理通读；它报告的引用中，写进本文件的那些由起草者回到原文核对过。
- `docs/reports/`：只读代理通读。15 份核心报告全文读过（Route-B、Architecture Shift、Component 冻结、层级实现架构、What/How 采纳、DA9 简报与验证报告、DEF-01、粤语 Tier 1 和 Tier 2、两份 12 月审计、10-24 基线、10-27 简报等），其余按标题或检索行。写进本文件的引用由起草者回原文核对。
- 没有逐份读到的：各模块设计文档（M5、M6、PCA-R、L6 等）的细节，报告目录里的早期阶段报告（M 系列、Phase 0–2.0、V4.x、工程系列），以及各份清单的逐项状态。预计它们不改变本文件的结论；Phase 0 复核时如果发现相关的表述，回头补充。

---

## 修订记录

| 版本 | 日期 | 内容 |
|:--|:--|:--|
| 0.1 | 2026-12-12 | 草案。汇总 owner 2026-12-06 至 2026-12-12 的裁决和已采纳架构，对照新方向列出开放项、取代项和待表态事项 |
| 1.0 | 2026-12-12 | owner 批准，并入八项裁决：标准样本的指定；「一步到位」的范围是物理发声涉及的所有可能模型；A12 的数值上限不再是硬锁（从 §3.3 移到 §3.2，新增 S16）；允许自激振荡的物理声门替代 LF-RD；十五项取代确认；「合并被排除」的读法；评判器；`AGENTS.md` 指向本文件 |
| 1.1 | 2026-12-12 | owner 同日确认三处读法：「残差而非替代」和「神经不拥有身份」保留为设计原则；两组标准样本的两层分工，并补充音素发音部分也可以作为逐例学习改动的构件；LF-RD 保留为回退和对照 |
| 1.2 | 2026-12-12 | 状态更新，不改任何原则：D-YUE-03 采纳落地后，更新 §3.2「规范参数的取值」的现状和 §5 阶段 3 的进度（决策日志 2026-12-12 (f)） |
