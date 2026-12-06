# 机器信号判读 — pressed_axis_p1

> **评分完成前不要打开本文件**（与 session_key.json 同纪律；逐码信号值可能引导听感）。本文件不含码→配置映射，对码只走 session_key.json。

门证据：`verify_perceptual_gates_v1_out.json`（全部 ADVISORY + PENDING_CALIBRATION；以下是信号侧证据，**不是听测判定**）。

## 码 A — candidate

| 维度 | 机器标记（advisory） |
|:--|:--|
| pressed_phonation | pass（未超） |
| breathiness | pass（未超） |
| tail_truncation | FLAG（超 PENDING 阈） |
| coda_integrity | FLAG（超 PENDING 阈） |
| tone_contour | pass（未超） |
| coherence | pass（未超） |

- HNR 中位 5.96 dB · 谱倾斜 -3.6 dB/kHz · jitter 0.579% · shimmer 0.407 dB
- 词尾斜率偏差 vs 参考：均值 43.3 dB/s，最大 154.5 dB/s（正 = 比真人衰减慢/膨胀）
- 入声字（3 个）burst_excess：[4.37, 4.86, 2.36] dB（真人参考自身 17–22 dB = 下一音节起音污染基线，PENDING）
- F0 DTW-RMSE 1.47% ref mean · r 0.9978 · register 压缩 1.8%
- 协音方向一致性 0.917 （12 token）

## 码 E — candidate

| 维度 | 机器标记（advisory） |
|:--|:--|
| pressed_phonation | pass（未超） |
| breathiness | pass（未超） |
| tail_truncation | FLAG（超 PENDING 阈） |
| coda_integrity | FLAG（超 PENDING 阈） |
| tone_contour | pass（未超） |
| coherence | pass（未超） |

- HNR 中位 6.95 dB · 谱倾斜 -6.02 dB/kHz · jitter 0.579% · shimmer 0.406 dB
- 词尾斜率偏差 vs 参考：均值 33.7 dB/s，最大 153.7 dB/s（正 = 比真人衰减慢/膨胀）
- 入声字（3 个）burst_excess：[4.55, 5.63, 6.58] dB（真人参考自身 17–22 dB = 下一音节起音污染基线，PENDING）
- F0 DTW-RMSE 1.92% ref mean · r 0.9966 · register 压缩 1.5%
- 协音方向一致性 0.917 （12 token）

## 码 D — candidate

| 维度 | 机器标记（advisory） |
|:--|:--|
| pressed_phonation | pass（未超） |
| breathiness | pass（未超） |
| tail_truncation | FLAG（超 PENDING 阈） |
| coda_integrity | FLAG（超 PENDING 阈） |
| tone_contour | pass（未超） |
| coherence | pass（未超） |

- HNR 中位 5.94 dB · 谱倾斜 -3.59 dB/kHz · jitter 0.579% · shimmer 0.53 dB
- 词尾斜率偏差 vs 参考：均值 49.5 dB/s，最大 166.9 dB/s（正 = 比真人衰减慢/膨胀）
- 入声字（3 个）burst_excess：[4.36, 4.41, 2.36] dB（真人参考自身 17–22 dB = 下一音节起音污染基线，PENDING）
- F0 DTW-RMSE 1.5% ref mean · r 0.9976 · register 压缩 1.8%
- 协音方向一致性 0.917 （12 token）

## 码 B — candidate

| 维度 | 机器标记（advisory） |
|:--|:--|
| pressed_phonation | pass（未超） |
| breathiness | pass（未超） |
| tail_truncation | FLAG（超 PENDING 阈） |
| coda_integrity | FLAG（超 PENDING 阈） |
| tone_contour | pass（未超） |
| coherence | pass（未超） |

- HNR 中位 6.84 dB · 谱倾斜 -6.02 dB/kHz · jitter 0.579% · shimmer 0.513 dB
- 词尾斜率偏差 vs 参考：均值 42.0 dB/s，最大 166.0 dB/s（正 = 比真人衰减慢/膨胀）
- 入声字（3 个）burst_excess：[4.54, 4.85, 6.58] dB（真人参考自身 17–22 dB = 下一音节起音污染基线，PENDING）
- F0 DTW-RMSE 1.91% ref mean · r 0.9967 · register 压缩 1.5%
- 协音方向一致性 0.917 （12 token）

## 码 C — hidden_reference（真人原唱）

- HNR 中位 6.67 dB · 谱倾斜 -4.65 dB/kHz · jitter 0.579% · shimmer 0.797 dB
- （参考轨：tail/coda 以下数值即参考基线）
- 入声字（3 个）burst_excess：[22.56, 17.53, 16.73] dB（真人参考自身 17–22 dB = 下一音节起音污染基线，PENDING）

## 码 G — duplicate（重复项，源 = 码 A）

（与源码同一音频的重复呈现，用于会话内一致性检验，不参与排名。）

## 码 F — duplicate（重复项，源 = 码 B）

（与源码同一音频的重复呈现，用于会话内一致性检验，不参与排名。）
