# SRC-B S1.13 听测表（owner）

- 目的：对 SRC-B（逐周期闭合时序/陡度 + 能量包络）vs SRC-A（if_rd 基线）给出 owner 裁决。
- 规则：先听再看 key。每个条目有 A/B 两个文件（盲化，随机）。可反复听。
- 重点：7 条 Phase-B 序列（1.47 s，有完整力度包络，电平 Δp95 0.63–1.24 dB）；4 条单音节锚点仅作参考（0.31 s，EffMax~0.30，电平 Δp95 0.55–0.80 dB，差异预期很小）。
- 判决写入 `response.json`（复制 `response_template.json` 填写，或用 `rating_page.html` 导出）：`overall_verdict` = ACCEPT/REJECT/UNDECIDED，`overall_level` = matched/not matched，并列出你认为被推翻的 SIGNAL 门。
- 填完后运行：`python -X utf8 src_b_listening_collect.py --session listening_sessions/src_b_s1_13 --response listening_sessions/src_b_s1_13/response.json`（生成 `src_b_listening_out.json` 证据）。

## 快速播放

打开 `rating_page.html`（浏览器）即可逐条 A/B 播放（音频已内嵌，file:// 直接可用）。也可直接播放各子目录下的 `A.wav` / `B.wav`。页面可重建：`python -X utf8 build_src_b_rating_page.py`。

## 条目

### PB-0-回拋兆 (phase_b_sequence, 1.47 s)
- A: PB-0-回拋兆/A.wav
- B: PB-0-回拋兆/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-1-回拋侶 (phase_b_sequence, 1.47 s)
- A: PB-1-回拋侶/A.wav
- B: PB-1-回拋侶/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-2-得不拋 (phase_b_sequence, 1.47 s)
- A: PB-2-得不拋/A.wav
- B: PB-2-得不拋/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-3-回做侶 (phase_b_sequence, 1.47 s)
- A: PB-3-回做侶/A.wav
- B: PB-3-回做侶/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-4-兆不地 (phase_b_sequence, 1.47 s)
- A: PB-4-兆不地/A.wav
- B: PB-4-兆不地/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-5-回波不 (phase_b_sequence, 1.47 s)
- A: PB-5-回波不/A.wav
- B: PB-5-回波不/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### PB-6-地拋做 (phase_b_sequence, 1.47 s)
- A: PB-6-地拋做/A.wav
- B: PB-6-地拋做/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### RV-220-a (register_vowel, 0.31 s)
- A: RV-220-a/A.wav
- B: RV-220-a/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### RV-340-i (register_vowel, 0.31 s)
- A: RV-340-i/A.wav
- B: RV-340-i/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### T3-i (tone, 0.31 s)
- A: T3-i/A.wav
- B: T3-i/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

### C-ŋ (coda, 0.44 s)
- A: C-ŋ/A.wav
- B: C-ŋ/B.wav
- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __
- 备注：

## 总裁决（owner）

- overall_verdict: ACCEPT / REJECT / UNDECIDED
- overall_level: matched / not matched（定义：本次播放电平是否与标定/声明一致；S1.1b 可选，未标定选 not matched，不影响裁决效力，只作 caveat）
- inverted_signal_gates_ack（若 ACCEPT 且与机器信号冲突，列出）: G-SRC-2 / G-SRC-10 / G-SRC-11
- overall_note:
