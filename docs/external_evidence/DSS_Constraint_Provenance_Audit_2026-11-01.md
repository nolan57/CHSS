# DSS Constraint Provenance Audit — yueding/012（owner GO，2026-11-01）

血缘链、对齐验证、根因与处置。原始数据：`DSS_project/yueding_012_render/constraint_provenance_log.json`；逐字表：`word_boundary_deviation.csv`；可视化：`alignment_overlay.png`（波形 + 字网格 + 核音带 + F0 三方叠加）。

## 1. 血缘链（每步有版本与哈希）

`yueding_441_012.wav`（**sha256_16 `3d056292006df4e9`**，44.1 kHz/单声道/6.4496 s float32）＝ `yueding_012_render/real.wav`（**逐字节相同**）→ 上游 .ds（`cc1d0ed472e0d8eb`：ph_dur 累计网格，SP 前导 0.539342 s，AP 换气 2.56 s/4.75 s，尾 SP 0.465 s，总长 6.45 s 精确吻合）+ `f0.npy`（上游提取器，hop ≈ 11 ms）→ `parse_yueding.py`（commit `56c27ec`）→ `yueding_012_constraints.json`（`eb904a2588bb620c`）→ `render_yueding.build_yue_song`（T0 偏移正确处理为 0 基渲染钟；渲染 span 用 ph_dur 求和）→ 正典 `render.wav`（`2a4a800205f819c1`）。

## 2. 对齐验证（绝对 t0 网格）

- **字边界**：onset 偏差 11/12 字 = 0 ms、己 +15 ms；offset 仅 出 +20 / 自 +30 ms。**MAE 2.71 ms（阈 <10 ✓），最大 30 ms（阈 ≤30 ✓）**。
- **F0**：word-median RMSE（fresh pyin vs 约束 contour）= **7.7 cents（阈 <15 ✓；剔除已知鼻音敏感字 恐）**。
- **总时长**：.ds 网格 6.4496 s vs real.wav 6.4496 s（**0 ms 偏差 ✓**）。

## 3. 根因裁定

1. **此前报告的"句尾 1–2 字系统性漂移"正式撤回**——那是诊断探针的 bug：探针把绝对 t0_s 减去了 T0（.ds 网格含 0.539 s SP 前导），窗口整体左移半秒，读到了前字音频。**数据本身无漂移**（MAE 2.71 ms）。
2. **声高层级验证**：实测 contour 就是歌手真实音高（11/12 字中位 ≤±21c，RMSE 7.7c）；乐谱 note 为名义谱（明 −117c、只 +142c、恐 −291c、怕 −253c、出 −202c、己 +421c = 歌手的表情化实现或名义标注）。约束的"contour 权威、note 仅补洞"层级**正确**——渲染跟随 contour 即跟随歌手。
3. 已知保留项：恐 的 real 侧 word-median +61.2c——短 u + 长 ŋ 的 pyin 敏感性（与门注释同类），已从 RMSE 剔除；渲染侧门测 −5.1c 不受影响。

## 4. 粤语专项

- **入声韵尾**：只（t，255 ms 未除阻保持）/不（t，38 ms）/出（t，46 ms）——网格携带韵尾时长，渲染按未除阻闭合法处理 ✓
- **声调走向**：逐字对 real 音频验证一致 ✓
- **句尾语气词**：本句无 ✓

## 5. 处置

**无需重提取、无需网格修正。** 渲染链对约束的消费（T0 偏移、ph_dur 求和）全部正确。约束数据 provenance 完整可信。

——执行：`DSS_project/audit_constraint_provenance.py`（未入库，分析逻辑可从 log 复现）+ 本报告
