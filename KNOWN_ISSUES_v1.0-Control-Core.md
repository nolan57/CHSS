# Known Issues — v1.0-Control-Core

## M3-001: Adapter Parameter Cross-Talk (Numerical Coupling)

- **Severity**: Medium (workaround available)
- **Component**: Adapter Network (6-head MLP, shared 2x128 backbone)
- **Quantified leakage** (cross_talk_matrix.json, 4-context max):
  - ->f0 row (cents): tension 31.7, airflow 51.3, larynx 46.8, omega 84.9, attack 55.4
  - non-f0 dims: 1.1%-8.2% of range (minor)
- **Root cause**: shared backbone -> hidden representation leakage across heads
- **Workaround**: rendering layer applies inverse cross_talk_matrix pre-decoupling
- **Root-cause fix**: Phase 1 per-dim encoder (shared shallow + 6 independent deep heads) with L_ortho/L_jac penalties
- **Acceptance targets**: tension->f0 < 5 cents; larynx->f0 < 30 cents

## M3-002: F0 Identity Calibration Band

- **Severity**: Low (documented boundary)
- **Detail**: f0 param identity holds within +-2% only on [~425, 600] Hz (training f0 coverage = clamp(randn*50+440)); outside, extrapolation error up to 3.7x at 60 Hz
- **Workaround**: keep commanded f0 inside the calibrated band, or widen the training f0 distribution (Phase 2 config change)
