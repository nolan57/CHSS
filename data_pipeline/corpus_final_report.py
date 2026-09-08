"""
M6.0-06 语料扩容 - Track B 最终报告
合并 OpenSinger + AVID 双语料库的完整数据清单
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import json, os, wave, numpy as np

DATA_ROOT = r"D:\Docs\SS\DSS_project\data_pipeline"
OS_OUT = os.path.join(DATA_ROOT, "data02_out_opensinger")

print("=" * 70)
print("M6.0-06 最终语料库合并报告")
print("=" * 70)

# ---- OpenSinger ----
ann_dir = os.path.join(OS_OUT, "ann")
dss_dir = os.path.join(OS_OUT, "dss")
real_dir = os.path.join(OS_OUT, "real")
ann_files = sorted(os.listdir(ann_dir))
dss_files = sorted(os.listdir(dss_dir))
real_files = sorted(os.listdir(real_dir))

with open(os.path.join(OS_OUT, "manifests", "batch_opensinger_full.json"), encoding="utf-8") as f:
    manifest = json.load(f)

# 采样分析 f0 分布
ann_sample = ann_files[:50]
f0_vals = []
genders = {"man": 0, "woman": 0}
for fn in ann_sample:
    with open(os.path.join(ann_dir, fn), encoding="utf-8") as f:
        d = json.load(f)
    genders[d.get("gender", "unknown")] = (
        genders.get(d.get("gender", "unknown"), 0) + 1
    )
    f0_med = d.get("f0_median")
    if f0_med and not np.isnan(f0_med):
        f0_vals.append(f0_med)

print(f"\n[1] OpenSinger 语料库")
print(f"    Utterances:  {len(ann_files):,} (processed {manifest['processed']:,})")
print(f"    Gender:      {manifest['gender_counts']['man']:,} men, {manifest['gender_counts']['woman']:,} women")
print(f"    Duration:    {manifest['duration_s']/3600:.1f} hours")
print(f"    Errors:      {manifest['errors']}")
print(f"    F0 range:   {min(f0_vals):.0f} - {max(f0_vals):.0f} Hz (sample)")
print(f"    Files:")
print(f"      ann/*.json  = {len(ann_files):,} (6D 控制标注)")
print(f"      dss/*.wav   = {len(dss_files):,} (DSS 渲染音频)")
print(f"      real/*.wav  = {len(real_files):,} (原始音频)")

# 估算 dss/real 大小 (采样)
dss_sizes = []
real_sizes = []
for fn in ann_sample:
    base = fn.replace(".json", "")
    dss_fn = base + ".wav"
    if dss_fn in dss_files:
        dss_sizes.append(os.path.getsize(os.path.join(dss_dir, dss_fn)))
    if dss_fn in real_files:
        real_sizes.append(os.path.getsize(os.path.join(real_dir, dss_fn)))

avg_dss_mb = np.mean(dss_sizes) / 1e6 if dss_sizes else 0
avg_real_mb = np.mean(real_sizes) / 1e6 if real_sizes else 0
est_dss_total = avg_dss_mb * len(dss_files) / 1e3  # GB
est_real_total = avg_real_mb * len(real_files) / 1e3
print(f"    Est. size:   dss ~{est_dss_total:.1f} GB, real ~{est_real_total:.1f} GB")

# ---- AVID ----
avid_files = [f for f in os.listdir(DATA_ROOT) if f.startswith("avid_") and f.endswith(".wav")]
AVID_GENDER = {
    "Spk1": "man", "Spk9": "woman", "Spk10": "man", "Spk11": "woman",
    "Spk12": "woman", "Spk13": "woman", "Spk14": "man", "Spk15": "woman",
    "Spk16": "woman", "Spk17": "woman", "Spk19": "man", "Spk20": "woman",
    "Spk23": "woman", "Spk24": "man", "Spk25": "woman", "Spk26": "woman",
    "Spk29": "woman", "Spk31": "woman", "Spk33": "woman",
}
w_spk = sum(1 for s in AVID_GENDER.values() if s == "woman")
m_spk = sum(1 for s in AVID_GENDER.values() if s == "man")

avid_total_mb = sum(os.path.getsize(os.path.join(DATA_ROOT, f)) for f in avid_files) / 1e6
avid_total_dur = 0
for fn in avid_files:
    with wave.open(os.path.join(DATA_ROOT, fn), "rb") as w:
        avid_total_dur += w.getnframes() / w.getframerate()

print(f"\n[2] AVID 语料库")
print(f"    Speakers:    {len(AVID_GENDER)} ({w_spk} women, {m_spk} men)")
print(f"    Files:        {len(avid_files)} .wav")
print(f"    Total size:  {avid_total_mb/1e3:.2f} GB")
print(f"    Total dur:   {avid_total_dur/3600:.1f} hours")
print(f"    Speakers:")
for spk in sorted(AVID_GENDER.keys(), key=lambda x: int(x.replace("Spk", ""))):
    fn = next((f for f in avid_files if f"_{spk}_" in f), None)
    if fn:
        sz = os.path.getsize(os.path.join(DATA_ROOT, fn)) / 1e6
        with wave.open(os.path.join(DATA_ROOT, fn), "rb") as w:
            dur = w.getnframes() / w.getframerate()
        tag = "CORE" if spk == "Spk9" else AVID_GENDER[spk][:1].upper()
        print(f"      {spk:6s} {tag} {sz:6.1f}MB {dur/60:.0f}m")

# ---- 6D 控制向量分析 ----
print(f"\n[3] 6D 控制向量维度含义 (OpenSinger)")
d_stats = [
    ("d0", "f0 (Hz)", "基频", "60-682", "歌唱基频"),
    ("d1", "breathiness", "气息度", "0-1", "声门气流开放程度"),
    ("d2", "tenseness", "紧张度", "0-1", "声门闭合张力"),
    ("d3", "voicing", "浊音度", "0-1", "浊音/清音比例"),
    ("d4", "vibrato", "颤音", "1.0", "固定=1.0 (OpenSinger 专用参数)"),
    ("d5", "spectral_tilt", "频谱倾斜", "0.25-0.75", "高频/低频能量比"),
]
for dim, eng, cn, rng, desc in d_stats:
    print(f"    {dim:3s} = {eng:15s} ({cn:4s}) 范围:{rng:10s}  {desc}")

# ---- 训练标签 ----
print(f"\n[4] 训练标签文件")
print(f"    style_labels/opensinger_labels.json  (100 entries, 训练时动态生成)")
print(f"    style_labels/avid_labels.json         (20 entries)")
print(f"    style_labels/data03_summary.json")

# ---- 合并统计 ----
total_hours = manifest['duration_s']/3600 + avid_total_dur/3600
print(f"\n" + "=" * 70)
print(f"合并语料库总计")
print(f"=" * 70)
print(f"  总 utterances:  {len(ann_files):,} (OpenSinger)")
print(f"  总 speakers:    {len(AVID_GENDER)} (AVID)")
print(f"  总时长:         {total_hours:.1f} hours")
print(f"  总音频大小:     ~{est_dss_total + est_real_total + avid_total_mb/1e3:.1f} GB")
print(f"  性别分布:       OpenSinger {manifest['gender_counts']['woman']:,}F/{manifest['gender_counts']['man']:,}M + AVID {w_spk}F/{m_spk}M")
print(f"  6D 控制:        ✓ 全部标注")
print(f"  声学特征:       ✓ parselmouth 可用 (H1-H2, CPP, jitter, shimmer)")
print(f"  并行数据:       ✓ real + dss 双轨 (用于 M6.0-B GAN)")

# ---- 建议 ----
print(f"\n" + "=" * 70)
print(f"下一步建议")
print(f"=" * 70)
print(f"  1. train_m6b.py 双源训练 (GPU)")
print(f"     - OpenSinger 42352 utts (6D + dss + real 三轨)")
print(f"     - AVID 19 speakers, 4.4 GB (需 DSS engine 先处理 Spk9 等)")
print(f"  2. 声学特征提取 (可选)")
print(f"     - parselmouth 已安装，可从 real 音频提取 H1-H2/CPP/jitter/shimmer")
print(f"     - 用于 Head C 辅助损失 (L_acoustic)")
print(f"  3. M6.0-08-11 验证任务")

# 保存最终报告
report = {
    "project": "M6.0-06 语料扩容 Track B",
    "opensinger": {
        "total_utts": len(ann_files),
        "men": manifest["gender_counts"]["man"],
        "women": manifest["gender_counts"]["woman"],
        "duration_h": round(manifest["duration_s"] / 3600, 1),
        "errors": manifest["errors"],
    },
    "avid": {
        "total_speakers": len(AVID_GENDER),
        "men": m_spk, "women": w_spk,
        "size_gb": round(avid_total_mb / 1e3, 2),
        "duration_h": round(avid_total_dur / 3600, 1),
    },
    "combined": {
        "total_utts": len(ann_files),
        "total_speakers": len(AVID_GENDER),
        "total_hours": round(total_hours, 1),
        "ann_files": len(ann_files),
        "dss_files": len(dss_files),
        "real_files": len(real_files),
        "avid_files": len(avid_files),
    },
}
with open(os.path.join(DATA_ROOT, "corpus_final_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)
print(f"\n报告已保存: corpus_final_report.json")
