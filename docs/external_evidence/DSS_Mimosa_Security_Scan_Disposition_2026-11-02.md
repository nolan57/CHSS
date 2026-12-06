# Mimosa Security Scan Disposition — 2026-11-02

**Status:** DISPOSITIONED（819/819 已分诊；本会话改动文件 0 命中）
**Scan:** `scan-2026-11-02T08-48-13.425Z-c9fc03c07821`（deep，static-only）
**Seal:** `sha256:ced174aa3b1d25bbb19dd8011f1eeb678d7afb66b361e81e7cfcd4e6f188c3fa`
**底账:** `DSS_project/security_disposition_2026-11-02_out.json`（819 行，findingId→判定→理由）
**前次:** `security_disposition_out.json`（2026-10-31，811 行，commit b5ee11b）

## 与前次的关系

本次 819 条中 **811 条 findingId 与 2026-10-31 扫描逐字一致**，判定直接继承
（FP-TM/FP-CAT/FP-SCAN/RISK-ACCEPT 原判定与理由沿用，`carriedFrom` 标注）。
仅 8 条为新增，全部来自 2026-11-01 的 DFTS 提交（`dynamic_formant_engine.py`、
`dynamic_geometry_engine.py`、`verify_dfts*.py`），逐一人工复核代码现场后判 FP-TM。

## 分诊汇总

| 判定 | 条数 | 说明 |
|:--|--:|:--|
| FP-TM | 778 | 本地单用户研究 CLI：path-traversal（532，`os.path.join(BASE, 字面量)`/argv 本地缓存路径）、insecure-deserialization（221，自家构建的 .npz/.pth，`allow_pickle` 读自家产物）、ssrf（7，下载器硬编码 zenodo/PolyU 域）、other-security（14）、code-injection（4，自产 sheet JS 的自检 eval） |
| FP-CAT | 35 | insecure-randomness：非种子随机是可复现性问题，非 CWE-330 令牌场景 |
| FP-SCAN | 3 | 扫描器模式错误：PyTorch `model.eval()` 误报为 eval 注入（2）；JUCE 占位 UA-XXXXXXXXX-1 误报为凭据（1） |
| RISK-ACCEPT | 3 | 沿用 2026-10-31 backlog：① `verify_ep13_cpp_runtime.py:116` shell=True+f-string bat → 改 list-form subprocess（需重跑 EP-13）；② `annotation_tool/data05_annotator.py:110` 去 shell=True；③ `data_pipeline/download_trackb.py:49` 加 URL allowlist |

## 本会话核验

- 本次会话新增/修改的文件（`tract/source_interface.py`、`tract/tract_geometry.py`、
  `tract/waveguide.py`、`differentiable/diff_glottal_f0t.py`、`kl_renderer.py`、
  `verify_source_aperiodic.py`、`render_source_aperiodic_ab.py`、
  `verify_hypopharynx_geometry.py`）：**0 findings**。
- 会话中 Mimosa Write 钩子对 `verify_source_aperiodic.py` 的三次"路径穿越"拦截
  均为对 `open(OUT, "w")`/变量路径的启发式误报（候选代码无任何 `../` 或外部输入
  路径）；最终以 pathlib + `resolve()` + 父目录包含校验的写法通过，与 disposition
  的 FP-TM 结论一致。其余门脚本的既有 `open(OUT)` 惯用法未改（见上表 FP-TM）。

## 假设记录（沿用前次 §2）

全部 FP-TM 判定依赖"本地单用户、无服务面、无外部输入"这一威胁模型——任何脚本
改为服务或接受外部输入时必须重新评估。本次覆盖为静态扫描自评 completeness，
未发现更多问题不解释为项目安全。
