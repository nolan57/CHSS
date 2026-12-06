
```mermaid
flowchart TB
  subgraph CPP["Already C++-integrated (SynthesizerVoice)"]
    MAP["DirectMap / B1"]
    WG["KL waveguide + stability gate"]
    BIO["bio ONNX → Zbio"]
    FLOW["flow enc + 8-step + A12"]
    STR["10ms stream + PHN1 consumption"]
    MAP --> WG --> FLOW
    BIO --> FLOW
    STR --> MAP
  end

  subgraph SHOULD["Should be C++-integrated ASAP (P0)"]
    EV["event_source P3-H1"]
    PLAN["Planner: phoneme → geometry/gesture"]
    NAS["nasal_weight scheduling"]
  end

  subgraph SOFT["Keep Python / offline"]
    SCORE["Score Interpreter"]
    KAN["KAN inversion / PINN"]
    TRAIN["Training / gate suite"]
  end

  subgraph LATER["P1/P2 later additions"]
    LF["real LF source"]
    W["production M6 weights"]
    M32["M3.2 sender side"]
    STUD["SYS-02 distillation"]
  end

  %% ===== original edges =====
  SCORE --> STR
  PLAN --> EV
  EV --> WG
  NAS --> WG
  W -.->|"hot-swap"| FLOW
  M32 -.->|"M3.3 stream"| STR
  LF -.->|"replace"| WG

  %% ===== proposed additions (confirmed before converting to solid lines) =====
  STR -.->|"PHN1 phoneme"| PLAN
  PLAN -.->|"target nasal weight"| NAS
  PLAN -.->|"geometry/gesture state"| BIO
  FLOW -.->|"10ms waveform"| STR
  KAN -.->|"inversion target"| TRAIN
  TRAIN -->|"training output"| W
  STUD -.->|"distillation"| W
```
