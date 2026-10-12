"""M5.5.11 pseudo-style discovery — speaker-normalized GMM soft clustering.

Replaces the speaker-ID-as-style supervision that collapsed the style axis
(verify 20/23, C-category FAILs). Per the approved plan
(`docs/design/Solutions for Unverified Bio Latent Checks.md` + user decision log):

  1. Extract per-sequence style features from the measured corpus
     (bio/aco/control statistics — the pragmatic subset of the doc's feature
     set that the corpus already carries).
  2. Speaker-normalize every feature (z-score within speaker): the clusters
     must capture HOW the voice is produced, not WHO produced it.
  3. GMM (K=8, diagonal covariance — 240 samples) → SOFT posterior per
     sequence (vocal styles blur; soft assignments feed a KL-style loss).

Speaker-leakage audit: NMI(cluster, speaker) vs a permutation chance level
(the permutation-baseline methodology already used by the G-gates).

Output: data_pipeline/style_clusters.npz
  posterior [240,K]  GMM soft assignments (rows sum to 1)
  cluster    [240]   argmax hard IDs (analysis only — training uses soft)
  feats      [240,D] speaker-normalized feature matrix
  feat_names [D]     feature names
  speaker/split      copied from the measured corpus
  nmi, nmi_chance_mean, nmi_chance_p95, k

Usage:
  python extract_style_clusters.py            # K=8 default
  python extract_style_clusters.py --k 8 --seed 0
"""
import os
import argparse

import numpy as np
from sklearn.mixture import GaussianMixture
from sklearn.metrics import normalized_mutual_info_score

BASE = os.path.dirname(os.path.abspath(__file__))


def sequence_features(ctl, bio, aco):
    """Per-sequence style statistics. ctl [T,6], bio [T,4], aco [T,5].

    Feature families (doc §3 pragmatic subset): pitch dynamics (cents),
    energy/airflow dynamics, H1-H2, CPP, spectral tilt, jitter, shimmer,
    glottal state statistics (CQ/collision/turbulence/posture), control
    posture statistics. Levels AND variabilities — style is both.
    """
    f0 = ctl[:, 0]
    f0_cents = 1200.0 * np.log2(f0 / 440.0 + 1e-9)
    d_f0 = np.abs(np.diff(f0_cents))

    af = ctl[:, 2]
    tn = ctl[:, 1]
    lr = ctl[:, 3]
    om = ctl[:, 4]
    atk = ctl[:, 5]

    feats = {
        # pitch dynamics ("how the melody is delivered")
        "f0_range_cents": float(f0_cents.max() - f0_cents.min()),
        "f0_std_cents": float(f0_cents.std()),
        "f0_delta_mean": float(d_f0.mean()),
        # energy / breath dynamics
        "airflow_std": float(af.std()),
        "airflow_delta": float(np.abs(np.diff(af)).mean()),
        "turbulence_mean": float(bio[:, 2].mean()),
        "turbulence_std": float(bio[:, 2].std()),
        # glottal registration (the core "how it is phonated" signature)
        "cq_mean": float(bio[:, 0].mean()),
        "cq_std": float(bio[:, 0].std()),
        "collision_mean": float(bio[:, 1].mean()),
        # resonance posture
        "posture_mean": float(bio[:, 3].mean()),
        "posture_std": float(bio[:, 3].std()),
        "tilt_mean": float(aco[:, 0].mean()),
        "tilt_std": float(aco[:, 0].std()),
        # acoustic texture
        "h1h2_mean": float(aco[:, 1].mean()),
        "h1h2_std": float(aco[:, 1].std()),
        "cpp_mean": float(aco[:, 2].mean()),
        "cpp_std": float(aco[:, 2].std()),
        "jitter_mean": float(aco[:, 3].mean()),
        "shimmer_mean": float(aco[:, 4].mean()),
        # control usage statistics (postural habits)
        "tension_mean": float(tn.mean()),
        "tension_std": float(tn.std()),
        "larynx_mean": float(lr.mean()),
        "omega_mean": float(om.mean()),
        "attack_mean": float(atk.mean()),
    }
    return feats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--corpus", type=str,
                    default=os.path.join(BASE, "measured_corpus.npz"))
    ap.add_argument("--out", type=str,
                    default=os.path.join(BASE, "style_clusters.npz"))
    args = ap.parse_args()

    mc = np.load(args.corpus, allow_pickle=True)
    ctl, bio, aco = mc["controls"], mc["bio"], mc["aco"]
    spk = mc["speaker"].astype(int)
    split = mc["split"]
    N = ctl.shape[0]

    # 1. per-sequence features
    rows = [sequence_features(ctl[i], bio[i], aco[i]) for i in range(N)]
    names = list(rows[0].keys())
    X = np.array([[r[k] for k in names] for r in rows], dtype=np.float64)

    # 2. speaker normalization (z-score within speaker; zero-std -> 0)
    Xn = np.zeros_like(X)
    for s in np.unique(spk):
        m = spk == s
        mu = X[m].mean(axis=0)
        sd = X[m].std(axis=0)
        sd[sd < 1e-9] = 1.0
        Xn[m] = (X[m] - mu) / sd
    Xn = np.nan_to_num(Xn)

    # 3. GMM soft clustering
    gmm = GaussianMixture(n_components=args.k, covariance_type="diag",
                          n_init=10, reg_covar=1e-3, random_state=args.seed)
    cl = gmm.fit_predict(Xn)
    post = gmm.predict_proba(Xn)

    # 4. speaker-leakage audit vs permutation chance
    nmi = normalized_mutual_info_score(spk, cl)
    rng = np.random.RandomState(args.seed)
    chance = [normalized_mutual_info_score(spk, rng.permutation(cl))
              for _ in range(200)]
    c_mean, c_p95 = float(np.mean(chance)), float(np.percentile(chance, 95))

    sizes = np.bincount(cl, minlength=args.k)
    print(f"[style] K={args.k} | features D={len(names)} | seqs N={N}")
    print(f"[style] cluster sizes: {sizes.tolist()} "
          f"(min {sizes.min()}, imbalance {sizes.max()/max(sizes.min(),1):.1f}x)")
    print(f"[style] NMI(cluster, speaker) = {nmi:.3f} | "
          f"chance mean {c_mean:.3f}, p95 {c_p95:.3f} "
          f"-> {'LOW leakage' if nmi <= c_p95 else 'SPEAKER LEAKAGE WARNING'}")
    if sizes.min() < 8:
        print(f"[style] WARN: smallest cluster has {sizes.min()} seqs "
              f"(< 8) — soft posteriors still usable, note in report")

    np.savez(args.out, posterior=post, cluster=cl, feats=Xn,
             feat_names=np.array(names), speaker=spk, split=split,
             k=args.k, nmi=nmi, nmi_chance_mean=c_mean,
             nmi_chance_p95=c_p95, gmm_means=gmm.means_,
             gmm_weights=gmm.weights_)
    print(f"[style] saved {args.out}")


if __name__ == "__main__":
    main()
