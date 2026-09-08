"""
M6.0-08 Anti-Shortcut Validation - Custom Run Script
Tests the actual ResidualRenderer model with real data pairs
"""
import sys, json, time, torch, numpy as np, glob
from pathlib import Path
from scipy.io import wavfile
from scipy.signal import resample_poly

sys.path.insert(0, '.')
sys.path.insert(0, 'data_pipeline')

from m6_resnet import ResidualRenderer
from data02_singing import score_f0_track, extract_controls_v0
from bio_latent import BioLatentVAE

print('=' * 60)
print('M6.0-08 ANTI-SHORTCUT VALIDATION (Actual Model)')
print('=' * 60)

# Load model
ckpt = torch.load('checkpoints/m6_final.pth', map_location='cpu', weights_only=False)
model = ResidualRenderer(channels=48)
model.load_state_dict(ckpt['model'])
model.eval()
print(f'Loaded ResidualRenderer (channels=48) from smoke test checkpoint')
print(f'M5 checkpoint reference: {ckpt["m5_ckpt"]}')

# Load M5 for Zbio generation
m5_ck = torch.load('checkpoints/bio_latent_final.pth', map_location='cpu', weights_only=False)
m5 = BioLatentVAE(hidden_dim=m5_ck['args'].get('hidden', 64),
                   n_styles=m5_ck['model']['style_bank.weight'].shape[0],
                   n_speakers=m5_ck['model']['speaker_bank.weight'].shape[0])
m5.load_state_dict(m5_ck['model'], strict=False)
m5.eval()
for p in m5.parameters():
    p.requires_grad_(False)
print('Loaded M5 BioLatentVAE')

# Load test pairs
ann_files = sorted(glob.glob('data_pipeline/data02_out/ann/*.json'))[:100]
test_pairs = []
for af in ann_files[:100]:
    uid = Path(af).stem
    real_p = f'data_pipeline/data02_out/real/{uid}.wav'
    dss_p = f'data_pipeline/data02_out/dss/{uid}_dss.wav'
    if not (Path(real_p).exists() and Path(dss_p).exists()):
        continue
    ann = json.load(open(af, encoding='utf-8'))
    sr_r, y_r = wavfile.read(real_p)
    y_r = y_r.astype(np.float64)
    if y_r.ndim > 1: y_r = y_r.mean(axis=1)
    from math import gcd
    g = gcd(16000, sr_r)
    y16 = resample_poly(y_r, 16000 // g, sr_r // g)
    sr_d, y_d = wavfile.read(dss_p)
    y_d = y_d.astype(np.float64)
    if y_d.ndim > 1: y_d = y_d.mean(axis=1)
    y16 = y16 / (np.sqrt((y16 ** 2).mean()) + 1e-9)
    y_d = y_d / (np.sqrt((y_d ** 2).mean()) + 1e-9)
    dur = len(y_r) / sr_r
    f0t = score_f0_track(ann, dur)
    ctl = extract_controls_v0(real_p, f0t)
    T = min(len(ctl), len(y_d) * 100 // 16000, len(y16) * 100 // 16000)
    N = T * 160
    y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
    # Zbio
    K = m5.n_styles
    c = torch.from_numpy(ctl[None, ...].astype(np.float32))
    post = torch.full((1, K), 1.0 / K)
    spk = torch.zeros(1, dtype=torch.long)
    with torch.no_grad():
        zbio_tensor = m5(c, style_probs=post, speaker=spk)['mu'][0].float()  # [T, 32] tensor, force float32
    # Create segment - 1 second (16000 samples)
    f0 = np.random.randint(0, max(1, T - 100))
    s, e = f0 * 160, (f0 + 100) * 160
    N_seg = e - s
    # zbio [T,32] -> upsample to audio rate [N_seg, 32]
    zbio_seg = zbio_tensor[f0:f0+100].unsqueeze(1).expand(100, 160, 32).reshape(N_seg, 32).float()
    ctl_seg = torch.from_numpy(ctl[f0:f0+100]).unsqueeze(1).expand(100, 160, 6).reshape(N_seg, 6).float()
    
    # Shape: y_dsp [B,1,N], zbio [B,N,32], controls [B,N,6]
    test_pairs.append({
        'dss': torch.from_numpy(y_d[s:e].astype(np.float32)).unsqueeze(0).unsqueeze(0).float(),  # [1,1,N]
        'gt': torch.from_numpy(y16[s:e].astype(np.float32)).unsqueeze(0).unsqueeze(0).float(),  # [1,1,N]
        'zbio': zbio_seg.unsqueeze(0).float(),  # [1,N,32]
        'ctl': ctl_seg.unsqueeze(0).float()  # [1,N,6]
    })
    if len(test_pairs) >= 50:
        break

print(f'Loaded {len(test_pairs)} test pairs')

# Run anti-shortcut tests
print()
print('Running anti-shortcut tests...')

# Test 1: Identity collapse
print('\n1. Identity Collapse Test...')
corrs_input = []
corrs_residual = []
for p in test_pairs:
    with torch.no_grad():
        out = model(p['dss'], p['zbio'], p['ctl'])
    dss_flat = p['dss'].flatten()
    gt_flat = p['gt'].flatten()
    corr_flat = out['y_final'].flatten()
    # Correlation with input (should be low if not identity collapse)
    if dss_flat.std() > 1e-8 and corr_flat.std() > 1e-8:
        cov = ((dss_flat - dss_flat.mean()) * (corr_flat - corr_flat.mean())).mean()
        corrs_input.append(abs((cov / (dss_flat.std() * corr_flat.std())).item()))
    # Correlation of correction with expected residual
    exp_res = gt_flat - dss_flat
    if exp_res.std() > 1e-8 and corr_flat.std() > 1e-8:
        cov2 = ((exp_res - exp_res.mean()) * (corr_flat - corr_flat.mean())).mean()
        corrs_residual.append((cov2 / (exp_res.std() * corr_flat.std())).item())

mean_corr_input = np.mean(corrs_input) if corrs_input else 0.0
mean_corr_residual = np.mean(corrs_residual) if corrs_residual else 0.0
print(f'  Mean |correlation with input|: {mean_corr_input:.4f} (threshold: < 0.95)')
print(f'  Mean correction-residual correlation: {mean_corr_residual:.4f} (higher = better)')
identity_pass = mean_corr_input < 0.95
print(f'  PASS: {identity_pass}')

# Test 2: Zbio sensitivity
print('\n2. Zbio Sensitivity Test...')
sensitivities = []
for p in test_pairs[:20]:
    with torch.no_grad():
        base = model(p['dss'], p['zbio'], p['ctl'])['dy']
    # Perturb Zbio
    zbio_pert = p['zbio'] + torch.randn_like(p['zbio']) * 0.3
    with torch.no_grad():
        pert = model(p['dss'], zbio_pert, p['ctl'])['dy']
    base_norm = base.norm().item()
    if base_norm > 1e-8:
        diff_norm = (pert - base).norm().item()
        sensitivities.append(diff_norm / base_norm)

mean_sens = np.mean(sensitivities) if sensitivities else 0.0
print(f'  Mean sensitivity: {mean_sens:.4f} (threshold: > 0.1)')
zbio_pass = mean_sens > 0.1
print(f'  PASS: {zbio_pass}')

# Test 3: Residual magnitude
print('\n3. Residual Magnitude Test...')
magnitudes = []
for p in test_pairs:
    with torch.no_grad():
        dy = model(p['dss'], p['zbio'], p['ctl'])['dy']
    magnitudes.append(dy.abs().mean().item())

mean_mag = np.mean(magnitudes) if magnitudes else 0.0
print(f'  Mean |dy|: {mean_mag:.4f} (threshold: 0.01 < x < 2.0)')
mag_pass = 0.01 <= mean_mag <= 2.0
print(f'  PASS: {mag_pass}')

# Test 4: Conditional independence (simplified)
print('\n4. Conditional Independence (simplified CMI)...')
# Compute correlation between dy and zbio (should be non-zero)
corrs_zbio = []
for p in test_pairs:
    with torch.no_grad():
        dy = model(p['dss'], p['zbio'], p['ctl'])['dy']
    # Average zbio over time to get [32]
    zbio_flat = p['zbio'].mean(dim=1).flatten()  # [32]
    # Average dy over time to get scalar per sample
    dy_mean = dy.mean()  # scalar
    if zbio_flat.std() > 1e-8 and dy.std() > 1e-8:
        # Expand dy to match zbio size for correlation
        zbio_mean = zbio_flat - zbio_flat.mean()
        dy_expanded = dy.flatten() - dy.flatten().mean()
        # Take first 32 elements for correlation
        min_len = min(len(zbio_mean), len(dy_expanded))
        cov = (zbio_mean[:min_len] * dy_expanded[:min_len]).mean()
        corrs_zbio.append((cov / (zbio_flat.std() * dy.flatten().std())).item())

cmi_proxy = abs(np.mean(corrs_zbio)) if corrs_zbio else 0.0
print(f'  |Correlation(dy, zbio)|: {cmi_proxy:.4f} (threshold: > 0.01)')
cmi_pass = cmi_proxy > 0.01
print(f'  PASS: {cmi_pass}')

# Summary
print()
print('=' * 60)
print('SUMMARY')
print('=' * 60)
all_pass = identity_pass and zbio_pass and mag_pass and cmi_pass
print(f'Identity Collapse: {"PASS" if identity_pass else "FAIL"} (corr={mean_corr_input:.4f} < 0.95)')
print(f'Zbio Sensitivity: {"PASS" if zbio_pass else "FAIL"} (sens={mean_sens:.4f} > 0.1)')
print(f'Residual Magnitude: {"PASS" if mag_pass else "FAIL"} (|dy|={mean_mag:.4f})')
print(f'Conditional Independence: {"PASS" if cmi_pass else "FAIL"} (|corr|={cmi_proxy:.4f} > 0.01)')
print()
print(f'OVERALL: {"ALL PASS" if all_pass else "SOME FAILURES"}')

# Save results
results = {
    'timestamp': '2026-09-09',
    'model': 'checkpoints/m6_final.pth (smoke test)',
    'n_test_pairs': len(test_pairs),
    'tests': {
        'identity_collapse': {'passed': bool(identity_pass), 'score': float(mean_corr_input), 'threshold': 0.95},
        'zbio_sensitivity': {'passed': bool(zbio_pass), 'score': float(mean_sens), 'threshold': 0.1},
        'residual_magnitude': {'passed': bool(mag_pass), 'score': float(mean_mag), 'threshold': (0.01, 2.0)},
        'conditional_independence': {'passed': bool(cmi_pass), 'score': float(cmi_proxy), 'threshold': 0.01}
    },
    'overall_pass': bool(all_pass)
}
with open('D:/Docs/SS/docs/reports/antisht_baseline_2026-09-09.json', 'w') as f:
    json.dump(results, f, indent=2)
print('\nResults saved to: D:/Docs/SS/docs/reports/antisht_baseline_2026-09-09.json')
