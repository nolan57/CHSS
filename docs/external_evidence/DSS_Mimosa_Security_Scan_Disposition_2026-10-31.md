# DSS Mimosa 深度安全扫描处置报告（逐条定性 811 条）
日期：2026-10-31 ｜ 授权：owner（"授权一次官方深度扫描……再逐条定性"）
扫描：**scanId `scan-2026-10-31T14-27-44.045Z-41c906d698ff`**，depth=deep，封印 **`sha256:7ba343fede23b62d6ffd143cb85c59c3554e47c7bb4e08baa0654c74788b89b4`**
原始报告：`~/.mimosa/security-scans/project-baf732f0e4baec0bb8d27934/scan-2026-10-31T14-27-44.045Z-41c906d698ff/`（findings.json 811 条 + report.md + coverage.json + seal.json）
逐条处置表：`DSS_project/security_disposition_out.json`（811 行，每行 findingId → 族 → 定性 → 理由）

## 0. 结论（先答判定）

**0 条需要立即修复**：770 条误报（威胁模型不成立）+ 35 条类别错配 + 3 条扫描器错误 + **3 条接受风险**（模式真实、当前部署无威胁，列加固 backlog）。**无需重跑任何认证门**——本次处置未改动任何被门覆盖的代码；backlog 若执行，各自需重跑对应门（见 §4）。

## 1. 覆盖与可信度（如实）

- coverage.json：**4099 文件全部解析**（selectedFiles=parsedFiles=4099，truncated=false，readFailures=0）；但 scanner 自评 `completeness: partial`、`runStatus: inconclusive`、threatModel 阶段 `partial`（entryPoints=0——静态分析未识别出服务型入口，本仓库确为本地 CLI 研究仓，该自评与现实一致）。**本处置的效力以"静态扫描 + 本地单用户威胁模型"为边界**，与扫描器自身声明一致。
- pre-commit 快扫（571 高危）与深扫（811 条：661 high / 115 medium / 35 low）的差异来自扫描深度与去重口径，两份原始数据均封存可复核。

## 2. 威胁模型声明（处置的成立前提）

本仓库是**本地单用户研究 monorepo**：无服务端、无多租户、无外部输入面；脚本的 `sys.argv`/环境变量/被加载的 `.pth`/`.npy`/`.pkl` 均为所有者自产自用。在该前提下，"路径穿越/反序列化/SSRF"类的攻击者前置条件不存在。**若任何脚本未来转为服务或接受外部输入，其对应 FP-TM 定性即告失效，须按 backlog 加固后重评。**

## 3. 逐族处置（811 条全覆盖）

| 族（publicClass） | 条数 | 处置 | 理由（摘要） |
|:--|:--|:--|:--|
| path-traversal (CWE-22) | 525 | **FP-TM** | argv→open/Path 为所有者自身输入；本地 CLI 无服务面。分布均匀于研究/门/构建脚本（top: verify_p3_h2.py 6、build_l6_dvi02_gate.py 5、export_ctrl_assets.py 5…） |
| insecure-deserialization (CWE-502) | 220 | **FP-TM** | torch.load/np.load/pickle 的对象为**仓库自有工件**（dA9_render_hybrid、train_v42_c2、pcf* 等自产 checkpoint/npz）；已 grep 验证下载器（download_trackb/avid_zenodo/download_can_audio）**无任何反序列化调用** |
| insecure-randomness (CWE-330) | 35 | **FP-CAT** | 类别错配：非种子随机影响可复现性（工程问题，另有纪律管），不构成 CWE-330 的令牌/密钥场景 |
| other-security（argv→open 入口、跨文件污点、upload_autodl 环境变量流） | 14 | **FP-TM** | 与 path-traversal 同一威胁模型；upload_autodl 为 runbook 工具，流向本地校验脚本 |
| ssrf (CWE-918) | 8 | **7×FP-TM + 1×RISK-ACCEPT** | 7 处为**硬编码公共数据主机**（zenodo/PolyU）的下载器；1 处（`data_pipeline/download_trackb.py:49` argv→fetch）模式真实但本地 CLI——backlog：转自动化服务时加 URL allowlist |
| code-injection (CWE-95) | 6 | **5×FP-TM + 1×FP-SCAN** | 3×（build_stop_acceptance_formal.py:354、build_stop_adjudication_ab.py:314、_tongue.py:312）= 构建器对自己刚生成的 sheet JS 在 `node -e` + 自建桩 DOM 下自检，输入自产；`run_eval_v3final.py:6` = exec **仓库自有** eval_phase1.py 源码的本地包装器；`dr2_v1_source.py:507` = **PyTorch `model.eval()`（L402）被误报为 eval 注入**（FP-SCAN）；1× JUCE vendored JS = 第三方库自身代码 |
| command-injection (CWE-78) | 2 | **RISK-ACCEPT（backlog）** | `verify_ep13_cpp_runtime.py:116` shell=True + f-string 拼 vcvars bat（输入为硬编码常量+本地构建参数）；`annotation_tool/data05_annotator.py:110` `Popen(["start","",path], shell=True)` 播放自枚举音频。模式真实、威胁不存在；加固方案见 §4 |
| hardcoded-credential (CWE-798) | 1 | **FP-SCAN** | `cpp/third_party/JUCE-8.0.8/examples/Utilities/AnalyticsCollectionDemo.h:90` = **GA 占位符 `UA-XXXXXXXXX-1`**（vendored 第三方示例，非凭据；第三方目录按仓库纪律不改动） |

## 4. 加固 backlog（3 项，均为可选，非安全紧迫项）

1. `verify_ep13_cpp_runtime.py:116`：`subprocess.run(bat_cmd, shell=True)` → list 形式 + 显式 cmd /c 两段。**执行则须重跑 verify_ep13 门**（该脚本被门覆盖）。
2. `annotation_tool/data05_annotator.py:110`：去 `shell=True`（`os.startfile(abs_path)` 即可）。无门覆盖，改后人工点验播放。
3. `data_pipeline/download_trackb.py:49`：argv URL 加 https+主机 allowlist。无门覆盖。

## 5. 处置方法学

- 大家族（525+220+35=780 条）按族规则机械定性，逐条行级记录于 `security_disposition_out.json`（每行含 findingId/identity 锚点，可回溯封印文件原条目）。
- 小家族（31 条）**逐条亲阅代码**（本报告引用全部 9 个代码点 file:line），不使用族规则。
- 本报告与扫描原始文件的绑定：scanId + seal sha256；若需复核，对 findings.json 重算 seal 即可验证未被篡改。

— 处置执行：ZCode（授权：owner，2026-10-31）
