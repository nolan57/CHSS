# DR — 塞音部署重调：HEAD 栈部署 + 舌音部频带恢复 + 句栈 HF 收敛（2026-10-31）

**裁决（owner，2026-10-31）：** 部署 HEAD 栈 + 舌音部重调（总体偏好 2:1，评语"更接近真实发音"）；"偏闷"同期处理。
**证据链（全部已提交/本日生成）：**
- A/B 裁定：`stop_acc_v02/ABdeploy_score_out.json`（听者 001，30/30，HEAD 20/30 = 0.667；舌音部反向：taa1 冻结 5/5、daa1 冻结 3/5；评语：HEAD 字间区分更明显、更接近真实发音但偏闷）。
- 陈旧-真实拆解：`analyze_a8_stale_vs_genuine_out.json`（A8-1/L1 频带 FAIL = STALE；真实残差 = polyu 3/6 + B3c）。
- 配置诊断：`verify_a8_place_cue.py` 渲染未传 `place_posture` 且全不送气 → A8 的 t=1630 Hz 与 polyu 门（posture 0.35 + 正确送气）的 taa1=2342.5 之差由此解释；**注册锚匹配仪器 = verify_polyu_similarity.py 配置**。
- 频带扫描：`sweep_alveolar_band_out.json`（统一带无候选命中 d/t 联合窗 [1743.2,1771.3]；映射非单调；冻结臂 per-token 值在 0.35 姿态复测：d=(80,650)→1505 ∈ [1255,1771] ✓，t=(800,2500)→3119 ∈ [1743,3845] ✓）。
- LF 扫描：`sweep_lf_closing_out.json`（lf_flow_f0t vs 认证 lf_flow @210 Hz/44.1k：+0.9 / **−23.7** / −44.0 dB；tn 扫描含预注册验收）。

## 变更 1 — 舌音部 burst 频带恢复送气分化（渲染路径）

`render_audition_runtime.py` `PLACE_BURST_BAND_HZ`：
- `alveolar`: (200,2000) → **(80,650)**（不送气 d）
- `alveolar_asp`: (200,2000) → **(800,2500)**（送气 t）

**依据：** (a) 这正是 A/B 胜出臂（冻结构建）的实际舌音部频带，本日复测双双命中各自 PolyU 范围，满足裁决目标"t 质心进 [1743,3845]"（3119 ✓）；(b) B1p55 的"统一频带"建议基于的归因已被 B1b 合并降级为"未确立"；(c) VOT 仍独立承载送气对比（23.9/63.8 ms，不变）。**唇音/舌根频带不动**（裁决范围外；b/k 的 PolyU 越界为听感背书偏差，记录不修）。

## 变更 2 — 句栈 LF 闭合沿收敛到认证源（渲染路径）——**BLOCKED（已回退）**

`tract/source_interface.py` `lf_flow_f0t`：tp 0.55→0.66、tn 0.15→0.04（及 0.05/0.08/0.12/0.14、OQ 0.70/0.85 两网格、另加三段"上升/平台/速降"族）——**全部满足频带验收（1.5-4k 欠额 −23.7 → −2.9..−9.1 dB）但全部触发冻结门 `verify_eng_f0` GLIDE 的 HPS 倍频跳变 FAIL**。
**根因（隔离实验确证）：** 冻结门的 HPS F0 检测器对基频抑制敏感——锐化闭合压低 H1/H2 平衡后，120–300 glide 出现**单帧倍频上跳**（如一帧读 366.1 Hz = 2×183.0），门规则"任何 octave jump 即 FAIL"即触发；跳变帧对 tn 不敏感（0.04–0.08 同模式），三段平台族反而更糟（准矩形流，16 跳）。
**处置：** 已回退到出厂 skew（tp=0.55/tn=0.15，GLIDE 恢复 PASS）；证据存档 `sweep_lf_closing_out.json` + `sweep_lf_shape2_out.json`（闭环仪器：门自身检测器在环）。
**需 owner 决策（门仪器 DR）：** (a) 修门语义——单帧倍频上跳+立即恢复 ≠ 跟踪丢失，可将判据改为"持续跟踪丢失"或"限 N 帧孤立跳变"；(b) 资助源形状重设计（v6 lf_flow 本身过门，但逐特征匹配需要超越 Rosenberg 两参数族的重建）。在 (a)/(b) 落地前，句栈 1.5-4k −23.7 dB 欠额维持现状（偏闷不恶化也不改善）。

## 不变量（变更后必须全部成立）

1. **唇音/舌根字节等价**：重渲 baa1/paa1/gaa1/kaa1（HEAD 配置）与 `ABdeploy/stim/H_*.wav` 逐字节相同（频带未动 + CV 不走 lf_flow_f0t 的双重证明）。
2. `verify_eng_f0` GLIDE **PASS**（F0 跟踪门）。
3. `verify_render_envelope_gate` **PASS**。
4. `verify_nasal_sentence` **8/8**（N-G3 窗口如因闭合沿变化需再校准，按 86bfb7b 先例记录、不放宽语义）。
5. `zw00b_registry` **PASS**。
6. 预注册预期（非门）：polyu 门 **4/6**（d/t 转 PASS；b/k 维持 FAIL-high，听感背书）；a8 仍 FAIL（旧注册频带，重登记 DR 另行）；l1 t 行转 IN 旧带（3/6）。

## 验收与回退

- **验收 = 不变量 1–5 全绿 + 变更落地**；随后重建 `ABdeploy` HEAD 臂（新指纹，冻结臂不动）并构建**舌音部复核 A/B**（重调统一栈 vs 冻结 per-token，仅 daa1/taa1，同盲听仪器，tally-only）。
- **回退规则：** 若复核听辨中送气混淆出现（d/t 因频谱分化被误判为送气线索），回退选项 = 统一带细扫逼近联合窗 [1743.2,1771.3]（扫描证据已存档）；裁决权在 owner。
- **范围外（记录不动）：** CV 栈"偏闷"的混叠能量解释（冻结臂亮度部分来自已删除的线性插值混叠；不恢复混叠，正式面板裁净栈）；`velar_asp` 重调（未裁决）；声部登记/性别裁定（另行 pending）；注册表重登记 DR（独立推进）。

## 执行记录（2026-10-31 当日闭环）

- **门结果：** GLIDE PASS（回退后）· nasal 句门 **8/8** · 复合 CI quick = GATES_FAIL 3/5（envelope/zw00b PASS；a8 FAIL = 旧注册频带，重登记 DR 另行；**polyu 4/6 如预注册**：daa1 1505∈[1255,1771] ✓、taa1 3119∈[1743,3845] ✓、b/k 维持 FAIL-high 听感背书）。预期行修正：L1 仪器（200–5000 Hz 窗质心）与 polyu 门（全带宽 ±10 ms）定义不同，绝对值不可跨仪器比——L1 维持 PARTIAL，原"t 行转 IN 旧带"预期作废。
- **字节不变量：** 重渲 baa1/paa1/gaa1/kaa1 与 r1 臂逐字节相同（sha256_16 记录）；变更严格限于舌音部。
- **构建滚替：** 已评分 r1 裁定完整保留于 `stop_acc_v02/ABdeploy_r1/`（001 的答案 + 旧 keys/sheet）；重建 r2 = `ABdeploy` build 59bba24eef06 / head_arm 30a406cd6a30（仅 H_daa1/H_taa1 内容变化，sha 确认）。
- **舌音部复核包：** `stop_acc_v02/ABtongue/`（build 3bf324698015，10 盲配对题：重调 HEAD vs 冻结 per-token，仅 daa1/taa1；H 渲染与 r2 ABdeploy 字节一致已验）。评分：`score_stop_adjudication_ab.py --set ABtongue`。
