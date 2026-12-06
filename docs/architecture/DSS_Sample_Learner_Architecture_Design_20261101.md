# DSS Sample Learner — Architecture Design (Step 4, 2026-11-01)

> 依据：`Sample_Learner_Prompt_and_Checklist_20261101.md`（Part A Step 4 + Part B 自检）
> 前置审计：A 节去重审计（裁定 = 升级 existing 模块）+ E 节文献审计 + 治理文档对齐（A2 预注册三步法 / Glottal 建模 Layer 1/2/3 / Theory Framework 硬教训）——见对话审计记录，本文件为其 Step 4 设计稿。
> 状态：**设计稿，未写实现代码**。实现需再过一次 F 节交付验收。

## 0. 定位与边界（A5 收口重申）

**升级 existing 模块，非新组件**：

| 复用件 | 升级内容 |
|:--|:--|
| `differentiable/diff_glottal.py` | + F0(t) 相位连续模式（torch 化 `lf_flow_f0t` 的相位积分器）+ Rd 三相直控（今日 `lf_flow_f0t_rd` 的形态，torch 重写）+ 声息 EMA 混合（已有）→ `DifferentiableGlottalModelF0T` |
| `tune_female_voice_loop.py` | 坐标下降引擎 → 梯度 AbsS 引擎；坐标下降版保留为端到端链验证器 |
| `analyze_voice_distance.py` + `dss_train.py::DSSTrainingLoss` | 损失项扩展（见 §3），不新建平行损失栈 |
| 消费端 | 产出**歌手源配置文件**（Layer 1/2），经 `differentiable/singer_source.py` seam（A2 arm B）进入运行时——学习器是离线拟合工具，非运行时节点（架构图无需改，DR 注记即可） |

## 1. 参数空间（B1 红线：语义物理量白名单）

```
θ = { rd, airflow, output_gain, aspiration }
rd        ∈ [0.8, 2.0]   # 全局波形参数（经 §2 映射到 Oq/tp/ta 三相）
airflow   ∈ [0.3, 0.7]   # 流量幅度
output_gain ∈ [0.5, 2.0] # 全局增益（不做频谱整形）
aspiration ∈ [0, 0.12]   # 声息电平（EMA 低通混合，复用 diff_glottal）
```
派生量（rd 的确定函数，非自由参数）：Oq = 1 − f(rd)、tp_frac、ta_frac（映射式见 `lf_flow_f0t_rd` docstring，方向经 2026-11-01 扫描实证）。
**冻结项（B2/B3/B4，构造保证）**：f0_t（相位积分器输入，`detach`）、ph_dur/syllable span（帧数由 .ds 预计算，不经梯度）、声调（= contour 本身）。计算图中不存在这三者的梯度路径。

## 2. 可微算子（A4：refactor diff_glottal）

`DifferentiableGlottalModelF0T(nn.Module)`：
- 输入：f0_t（固定 buffer，T 帧约束网格）+ θ
- 相位积分：`phase = cumsum(2π·interp(f0_t)/sr)`（torch，可微）
- 三相 LF 流（torch 重写今日 numpy 形态）：sin² 上升（tp）→ 指数保持/回收（ta）——**唯一有足够 H1–H2 权限的族**（Rosenberg ceiling 已严格存档 `lf_rd_scan_rosenberg_ceiling_out.json`）
- 声息：EMA 低通噪声混合（复用 diff_glottal `_breath_noise/_ema_filter`）
- 声道代理：`TractWaveguide`（torch 可微，认证 'a'-'i'-'u'-'e'-'o' 几何，稳定段逐字替换）+ 辐射微分（torch 一阶节）——**可微代理链**
- 精度边界（声明）：代理链 = 22.05 kHz torch interp；认证链 = 44.1 kHz resample_poly。**代理只产梯度；选择与验收在认证链**（authority/noise 比预检：θ 扰动 ±10% 必须移动主损失 >3 dB，否则该参数无权限、从 θ 中剔除——Phase 1 教训）

## 3. 损失设计（D1–D5；每项对应已诊断缺陷）

稳定浊音段掩码 M（A2 提案 Step 1：排除辅音/起音/鼻音长韵尾——恐 全字带旗标）：

| 项 | 定义（可微） | 对应缺陷 |
|:--|:--|:--|
| L_mrstft | 多分辨率 STFT（2048/1024/512）L1，逐帧 CMN（倒谱均值归一化，抗录音链） | 全局包络/亮度（"muffled"） |
| **L_h21env** | **包络参考 H2−H1**：1/3 倍频程包络在 2f0 vs f0 的 dB 差——**频带中心由冻结的 f0_t 已知（常量 bin mask），完全可微**；对齐真人参考值 | H1 独大（+18.2 vs +10.75）——**祖先文档定版观测量，逐点谐波 H1–H2 已废弃** |
| L_tilt | 500–4000 Hz 谱倾斜（log-f 线性拟合的斜率差） | 谱倾斜差（−4.7 vs −4.9，小项） |
| L_env + L_smooth | 50 ms RMS 包络 L1 + 一阶/二阶差分惩罚 | 平台化包络 / ON 式不连续（R7/R8 教训） |
| ~~L_clone~~ | **不引入**（D4/E4）：MFCC/说话人嵌入相似度仅作辅助感知参考，不入损失 | 防退化为克隆 |

权重：主次分明（L_mrstft 1.0 / L_h21env 0.5 / L_env 0.3 / L_smooth 0.1 / L_tilt 0.2），按祖先文档教训"损失幅度在 Adam+全局 clip 下非尺度不变"——主优化器用 L-BFGS（C4），Adam 仅作 warmup 且逐项归一。

## 4. 初始化（C1/C2/C3；A2 提案 Step 2）

1. **观测量提取**（real.wav）：f0_t（pyin/yin 注册表）、逐字稳定浊音段过滤、频谱包络/谐波衰减/周期形态
2. **逆滤波粗估**：LPC 白化 → 声门估计 → NAQ/H2−H1 粗 Rd + **置信分**（估计 HNR、稳定周期数）+ **逐字失败旗标**（恐 = 鼻音长韵尾，旗标置位）——逆滤波结果仅作起点，不做生理断言（宪法：Target Voice Fitting，非生理反演）
3. **回退先验**：置信不足的字段用今日扫描先验（`lf_rd_scan_out.json`，三相 LF 版；**R12 盲听 + owner 修正已裁定 rd=1.1 转正正典**——先验起点即盲听验证过的最优档）
4. 合法域：θ 全部带 clamp（C2）；Oq/tp/ta 为 rd 确定函数（C3 耦合显式受控）

## 5. 优化循环（C4 + 检查点纪律）

```
θ₀ ← 逆滤波粗估（带旗标回退）
for step in L-BFGS(θ):                    # 低维非凸，C4
    u  = DifferentiableGlottalModelF0T(f0_t frozen, θ)
    y  = proxy_chain(u, certified_geometry)   # torch 可微代理
    L  = L_mrstft + 0.5·L_h21env + 0.3·L_env + 0.1·L_smooth + 0.2·L_tilt
    θ  ← step(L)
每 K 步（监控，非损失）：
    certified render (kl_renderer) → 门(pitch/clicks/register) + voice_distance
checkpoint 选择：按定版观测量（envelope H2−H1 距真人、LTAS-L1），
    不信绝对损失（M2.1 教训：最低损失点常是塌缩最优）
终选：F2 听测 A/B（vs 人工基线 = 今日正典）
```

## 6. 产出物（含 B6）

- **歌手源配置 JSON**：Layer 1/2 参数 + 合法范围 + 条件覆盖度声明（泛化警告落档）+ 逐字置信/旗标
- `sample_learner_out.json`：收敛轨迹、逐项损失、检查点观测表
- 三态诊断保留：OFF（Rosenberg 正典）/ ON（变体）/ REAL 之外，新增 "FIT" 态 = 学习器输出——B6 满足
- 参数全部可导出为滑杆（F4）

## 7. Part B 自检表（逐项，含证据/计划）

**A1–A5**：已通过（见前置审计；收口 = 升级 existing）。
**B1** ✓ 白名单 θ 如 §1；无隐向量。**B2** ✓ f0_t = frozen buffer，梯度路径不存在（构造）。**B3** ✓ span 由 .ds 预计算。**B4** ✓ 声调 = contour 输入。**B5** ✓ 源 = LF 三相流（公式可溯 Fant 1995/LF 文献），无黑盒替代。**B6** ✓ 三态 + FIT 态。
**C1** ✓ 逆滤波粗估 + 置信旗标（§4.2）。**C2** ✓ rd∈[0.8,2.0] 等 clamp。**C3** ✓ Oq/tp/ta = rd 确定函数。**C4** ✓ L-BFGS 主优化（低维非凸），Adam 仅 warmup 且逐项归一（尺度不变教训）。
**D1** ✓ L_mrstft + L_tilt。**D2** ✓ 包络参考 H2−H1（定版观测量；f0 冻结 → bin mask 常量 → 可微）。**D3** ✓ L_env + 一阶/二阶平滑。**D4** ✓ 无克隆损失（D-A9 门作外部参考）。**D5** ✓ 每项映射已诊断缺陷（表列）。
**E1–E3** ✓（GOLF/Perrotin/AbsS 文献，见审计）。**E4** ✓ 分界引用 DDSP-SVC Competitive Analysis + D-A9 门。
**F1** ✓ 收敛后 clamp 校验。**F2** 计划：A/B ≥ 人工基线（听测裁决）。**F3** 计划：clicks 探测器 + L_smooth 双保险。**F4** ✓ 配置文件即滑杆。**F5** 计划：终稿逐项"损失↓但伪影↑"复核。

## 8. 风险登记

| 风险 | 缓解 |
|:--|:--|
| 代理链与认证链差异（22.05k/interp vs 44.1k/resample_poly） | 代理产梯度、认证链做选择与验收；authority/noise 比预检 |
| 单句拟合（条件覆盖薄） | 配置文件显式声明覆盖度；泛化验证列为后续（宪法警告已引） |
| 恐 类鼻音字污染拟合 | 稳定段掩码 + 逐字失败旗标（提案 Step 1/2 要求） |
| 损失各<Item>尺度漂移 | L-BFGS 主优化 + 逐项归一（祖先文档教训） |
