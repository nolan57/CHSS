"""
DSS (Differentiable Singing Synthesizer) - Configuration

All hyperparameters and architecture constants for the DSS project.
Phase 0: Updated with pole parameterization and softplus outputs.
"""

# ============================================================
# Sample Rate
# ============================================================
SAMPLE_RATE = 16000

# ============================================================
# Control Dimensions (6D semantic parameters)
# ============================================================
CONTROL_DIMS = ['F0', 'Tension', 'Airflow', 'Larynx', 'Resonance', 'Attack']
CONTROL_DIM = len(CONTROL_DIMS)  # 6

# DSP parameter dimensions (same as control dim)
DSP_DIM = CONTROL_DIM

# ============================================================
# Control Adapter Architecture
# ============================================================
ADAPTER_HIDDEN_DIM = 128
ADAPTER_NUM_LAYERS = 2  # Two hidden layers

# ============================================================
# F0 Parameters
# ============================================================
F0_MIN = 60.0       # Hz (low A2)
F0_MAX = 1200.0     # Hz (high F6)
F0_REF = 440.0      # A4 reference

# ============================================================
# Biquad Pole Parameters (Phase 0: pole parameterization)
# ============================================================
R_MAX = 0.99         # Pole radius upper bound (stability: r < 1)
R_MIN = 0.0          # Pole radius lower bound
OMEGA_MAX = 3.14159  # π (pole angle upper bound)
OMEGA_MIN = 0.01     # Pole angle lower bound (avoid DC singularity)

# ============================================================
# Tension (Harmonic Decay Slope)
# ============================================================
TENSION_MAX = 20.0

# ============================================================
# Airflow (Gain Multiplier)
# ============================================================
AIRFLOW_MAX = 2.0

# ============================================================
# Attack (Envelope Slope)
# ============================================================
ATTACK_MAX = 1.0

# ============================================================
# Training Hyperparameters
# ============================================================
LEARNING_RATE = 1e-3
BATCH_SIZE = 32
NUM_EPOCHS = 100
WARMUP_STEPS = 1000
GRADIENT_CLIP = 1.0

# Loss weights
LOSS_F0 = 1.0
LOSS_SPECTRAL = 1.0
LOSS_JACOBIAN_SENS = 0.1
LOSS_JACOBIAN_DECOUPLE = 0.01

# Jacobian computation
JACOBIAN_BATCH_SIZE = 16
JACOBIAN_EPS = 1e-4  # Finite difference step size

# ============================================================
# Neuron Activity Monitoring (Phase 0)
# ============================================================
NEURON_ACTIVE_THRESHOLD = 0.10   # 10% minimum activation ratio
NEURON_CHECK_EVERY = 100         # Check every N steps
NEURON_BIAS_REINIT_STD = 0.1     # Standard deviation for bias reinitialization

# ============================================================
# Mel Spectrogram (Spectral Loss)
# ============================================================
MEL_N_MELS = 80
MEL_N_FFT = 512
MEL_HOP_LENGTH = 128
MEL_WIN_LENGTH = 512
MEL_FMIN = 0
MEL_FMAX = SAMPLE_RATE // 2

# ============================================================
# Checkpointing
# ============================================================
CHECKPOINT_DIR = './checkpoints'
CHECKPOINT_EVERY = 500  # steps
BEST_CHECKPOINT_METRIC = 'jacobian_rank'  # metric to track for best model

# ============================================================
# Evaluation
# ============================================================
EVAL_BATCH_SIZE = 1
JACOBIAN_NUM_SAMPLES = 32  # samples for Jacobian estimation
ABX_TEST_LENGTH = 4096     # samples for ABX listening test
