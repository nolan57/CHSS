"""DSS API Metadata hardening (P0-01 / P0-02 of Project Causality).

Additive metadata layer on top of the FROZEN v1.0 control-stream schema
(dss_control_stream.py is hash-bound in v1.0-Control-Core; this module wraps
its output instead of modifying it — branch protection honored):

  P0-01  `cross_talk_matrix` — 6x6 leakage matrix in stream metadata,
         measured by the M3.2 verification (cross_talk_matrix.json):
         row 0 = f0 drift in CENTS per scanned source control,
         rows 1-5 = drift as FRACTION OF RANGE. M[i][j] = leakage of
         control j on output i.
  P0-02  `param_independence_flag` —
         "DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY"
         (A6 holds in the DSP engine; the adapter's parameter output space
         is numerically coupled — M3-001.)

  + `pre_decouple()` — rendering-layer protocol (D-06, R-04):
         params_decoupled = M^(-1) x params_raw, computed with diagonal
         regularization (M + eps*I)^(-1) so a singular M cannot break the
         renderer; falls back to the pseudo-inverse when needed.

The published schema becomes v1.1 (additive metadata only; v1.0 consumers
ignore unknown meta keys).
"""
import json
import os

import numpy as np

SCHEMA_VERSION = "v1.1"
PARAM_INDEPENDENCE_FLAG = "DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY"
PARAM_INDEPENDENCE_ENUM = [
    "DECOUPLED",                                # target state (post-CGA)
    "COUPLED_NUMERICALLY",                      # shared-backbone v6 adapter
    "DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY",  # current v1.0-Control-Core
]
PRE_DECOUPLING_PROTOCOL = (
    "params_decoupled = M^(-1) x params_raw with M = cross_talk_matrix; "
    "compute as (M + eps*I)^(-1), eps=1e-3 default (R-04 singular-M guard). "
    "Apply BEFORE rendering-layer monotonicity testing.")

BASE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_XTALK_PATH = os.path.join(BASE, "cross_talk_matrix.json")


def load_cross_talk_matrix(path: str = DEFAULT_XTALK_PATH) -> np.ndarray:
    """M3.2 measurement (cross_talk_matrix.json) -> 6x6 matrix
    M[i][j] = leakage of control j on output i (f0 row in cents, others
    fraction of range; units documented separately in meta)."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    M = np.zeros((6, 6))
    M[0] = d["f0_cents_row"]
    M[1:] = d["rel_matrix_rows_tension_onward"]
    return M


def pre_decouple(params, M, eps: float = 1e-3) -> np.ndarray:
    """params_decoupled = (M + eps*I)^(-1) x params_raw  (R-04 safe).

    params: (..., 6) numpy array of RAW adapter outputs; M: 6x6.
    Falls back to pinv(M + eps*I) if the solve fails."""
    params = np.asarray(params, dtype=np.float64)
    M = np.asarray(M, dtype=np.float64)
    Mr = M + eps * np.eye(M.shape[0])
    try:
        return np.linalg.solve(Mr, params.T).T if params.ndim > 1 \
            else np.linalg.solve(Mr, params)
    except np.linalg.LinAlgError:
        return params @ np.linalg.pinv(Mr).T


def augment_stream(doc: dict, cross_talk_matrix=None,
                   flag: str = PARAM_INDEPENDENCE_FLAG,
                   xtalk_path: str = DEFAULT_XTALK_PATH) -> dict:
    """Return `doc` with P0-01/P0-02 metadata added to meta (in place)."""
    if cross_talk_matrix is None:
        cross_talk_matrix = load_cross_talk_matrix(xtalk_path)
    M = np.asarray(cross_talk_matrix, dtype=float)
    assert M.shape == (6, 6), "cross_talk_matrix must be 6x6"
    meta = doc.setdefault("meta", {})
    meta["schema_version"] = SCHEMA_VERSION
    meta["param_independence_flag"] = flag
    meta["param_independence_enum"] = PARAM_INDEPENDENCE_ENUM
    meta["cross_talk_matrix"] = M.tolist()
    meta["cross_talk_units"] = {"row_0_f0": "cents",
                                "rows_1_5": "fraction_of_range",
                                "indexing": "M[i][j] = leakage of control j on output i"}
    meta["pre_decoupling"] = PRE_DECOUPLING_PROTOCOL
    meta["known_issue"] = "M3-001"
    return doc


def augment_stream_file(src: str, dst: str,
                        xtalk_path: str = DEFAULT_XTALK_PATH) -> dict:
    with open(src, encoding="utf-8") as f:
        doc = json.load(f)
    augment_stream(doc, xtalk_path=xtalk_path)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    return doc


if __name__ == "__main__":
    src = os.path.join(BASE, "control_stream_sample.json")
    dst = os.path.join(BASE, "control_stream_sample_v1.1.json")
    doc = augment_stream_file(src, dst)
    m = doc["meta"]
    print(f"[API] {os.path.basename(dst)} written:")
    print(f"  schema_version          = {m['schema_version']}")
    print(f"  param_independence_flag = {m['param_independence_flag']}")
    print(f"  cross_talk_matrix       = 6x6 (f0 row in cents: "
          f"{[round(v, 1) for v in m['cross_talk_matrix'][0]]})")
    print(f"  pre_decoupling          = {m['pre_decoupling'][:60]}...")
