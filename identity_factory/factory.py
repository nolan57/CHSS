# -*- coding: utf-8 -*-
"""IdentityFactory v1 — OFFLINE packaging of the measure→invert→verify chain.

Not a Runtime object. Does not re-run the hours-long inversion by default;
it packages already-committed window records (geo_library.npz) and the
frozen geo-lib anchors (dA9_vowel_geo_lib.npz) into MeasuredAcousticIdentity
+ ObservationContext + ProvenanceRecord.

Entry: IdentityFactory.build(...)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .aggregation import aggregate_formants, qg_roles
from .measurement import MeasuredAcousticIdentity, WindowMeasurement
from .observation import ObservationContext
from .provenance import ProvenanceRecord, file_shas, sha16_obj

DEFAULT_CORPUS = "OpenCPOP (data03_stg2_real_geo window records)"
DEFAULT_MEASURE = "LPC18-root-median (data03_stg2_real_geo.frame_formants/window_formants)"
DEFAULT_INVERT = "artic10-NelderMead-webster (data03_stg2_real_geo.invert_artic)"
DEFAULT_SOLVER = "validated lossy Webster chain (webster_lip_transfer / chain_transfer_np)"
DEFAULT_VALIDATE = "q_g gate + rel_err<=0.25 + a44_rt screen + PCF-1 freeze"


@dataclass
class IdentityPackage:
    """One phoneme's factory output (canonical row + windows + provenance)."""
    phoneme_id: str
    measured: MeasuredAcousticIdentity
    observation: ObservationContext
    provenance: ProvenanceRecord
    windows: List[WindowMeasurement]
    qg_roles: Dict[str, float]
    identity_set_stub: Dict[str, Any]   # EP-02 fills exemplars/clusters
    package_sha16: str

    def to_dict(self) -> dict:
        return {
            "phoneme_id": self.phoneme_id,
            "measured": self.measured.to_dict(),
            "observation": self.observation.to_dict(),
            "provenance": self.provenance.to_dict(),
            "qg_roles": dict(self.qg_roles),
            "identity_set_stub": self.identity_set_stub,
            "package_sha16": self.package_sha16,
            "n_windows": len(self.windows),
            "runtime_policy": {
                "offline_only": True,
                "runtime_may": ["READ frozen package"],
                "runtime_must_not": [
                    "LEARN identity", "INFER identity", "OPTIMIZE identity",
                    "MODIFY PCF", "MODIFY Registry", "CALL IdentityFactory",
                ],
            },
        }


class IdentityFactory:
    """Offline identity construction (EP-01-1)."""

    def __init__(self, geo_library_path: str, geo_lib_path: str,
                 measurement_method: str = DEFAULT_MEASURE):
        self.geo_library_path = geo_library_path
        self.geo_lib_path = geo_lib_path
        self.measurement_method = measurement_method
        self._lib = None
        self._anchors = None
        self._n_win = None
        self._window_cache: Dict[str, List[WindowMeasurement]] = {}

    def _ensure_lib(self):
        if self._lib is None:
            self._lib = np.load(self.geo_library_path, allow_pickle=True)
        return self._lib

    def _ensure_anchors(self):
        if self._anchors is None:
            lib = np.load(self.geo_lib_path, allow_pickle=True)
            fm = lib["formants_meas"].item()
            self._anchors = {
                k: (float(v[0]), float(v[1]), float(v[2])) for k, v in fm.items()
            }
            nw = lib["n_windows"].item()
            self._n_win = {k: int(v) for k, v in nw.items()}
        return self._anchors

    # ---- load ----
    def load_windows(self, phoneme_id: str) -> List[WindowMeasurement]:
        if phoneme_id in self._window_cache:
            return self._window_cache[phoneme_id]
        lib = self._ensure_lib()
        finals = lib["rec_final"]
        # map canonical vowels onto geo-library final tokens (exact match only —
        # multi-char finals like "ai"/"an" are NOT the vowel nucleus identity)
        token_map = {
            "a": {"a"},
            "i": {"i"},
            "u": {"u"},
            "e": {"e"},
            "o": {"o"},
        }
        want = token_map.get(phoneme_id, {phoneme_id}) | {phoneme_id}
        idx = [i for i, f in enumerate(finals) if str(f) in want]
        formants = lib["rec_formants"]
        qgs = lib["rec_qg"]
        out: List[WindowMeasurement] = []
        for i in idx:
            qg = float(qgs[i])
            if qg <= 0:
                continue
            f = formants[i]
            out.append(WindowMeasurement(
                sample_id=str(lib["rec_utt"][i]),
                window_id=f"{lib['rec_utt'][i]}#{lib['rec_slot'][i]}",
                phoneme_id=phoneme_id,
                f1=float(f[0]), f2=float(f[1]), f3=float(f[2]),
                q_g=qg,
                n_frames=int(lib["rec_nfr"][i]),
                rel_err=float(lib["rec_rel_err"][i]),
                singer=int(lib["rec_singer"][i]),
                f0_bin=int(lib["rec_f0_bin"][i]),
                nasal=bool(lib["rec_nasal"][i]),
                slot=int(lib["rec_slot"][i]),
                quality=qg,
            ))
        self._window_cache[phoneme_id] = out
        return out

    def load_anchor_formants(self) -> Dict[str, Tuple[float, float, float]]:
        self._ensure_anchors()
        return dict(self._anchors)

    def load_n_windows(self) -> Dict[str, int]:
        self._ensure_anchors()
        return dict(self._n_win)

    # ---- build ----
    def build(self, phoneme_id: str,
              observation: Optional[ObservationContext] = None,
              use_window_aggregate: bool = True) -> IdentityPackage:
        """Package one phoneme. Deterministic. Offline."""
        anchors = self.load_anchor_formants()
        if phoneme_id not in anchors:
            raise KeyError(f"phoneme {phoneme_id!r} not in geo-lib anchors")
        windows = self.load_windows(phoneme_id)
        obs = observation or default_observation()

        if use_window_aggregate and windows:
            formants = [(w.f1, w.f2, w.f3) for w in windows]
            qg = [w.q_g for w in windows]
            agg = aggregate_formants(formants, qg)
            f1, f2, f3 = agg["f1"], agg["f2"], agg["f3"]
            f1_unc, f2_unc, f3_unc = agg["f1_unc"], agg["f2_unc"], agg["f3_unc"]
            quality = agg["quality"]
            n_win = agg["n_windows"]
        else:
            a = anchors[phoneme_id]
            f1, f2, f3 = a
            f1_unc = f2_unc = f3_unc = 0.0
            quality = 1.0
            n_win = 0

        # Frozen identity authority = geo-lib formants_meas (I3).
        # Window aggregate is measurement evidence; canonical identity row
        # records BOTH and never silently replaces the frozen target.
        anchor = anchors[phoneme_id]
        measured = MeasuredAcousticIdentity(
            phoneme_id=phoneme_id,
            f1=anchor[0], f2=anchor[1], f3=anchor[2],
            f1_unc=f1_unc, f2_unc=f2_unc, f3_unc=f3_unc,
            f0_context=obs.f0_regime,
            speaker_id=obs.speaker_id,
            speaker_class=obs.speaker_class,
            register=obs.register,
            sample_id="aggregate:" + phoneme_id,
            window_id="canonical",
            measurement_method=self.measurement_method,
            quality=quality,
            n_windows=n_win,
            role="canonical",
            extras={
                "identity_authority": "geo-lib formants_meas",
                "window_aggregate_hz": {"F1": f1, "F2": f2, "F3": f3},
                "anchor_vs_window_delta_hz": {
                    "F1": f1 - anchor[0], "F2": f2 - anchor[1], "F3": f3 - anchor[2],
                },
                "bw_q": "progressive/diagnostic (not identity hard gates yet)",
                "f4": "diagnostic/conditional (not primary)",
            },
        )

        src = file_shas({
            "geo_library.npz": self.geo_library_path,
            "dA9_vowel_geo_lib.npz": self.geo_lib_path,
        })
        n_lib = int(self.load_n_windows().get(phoneme_id, 0))
        prov = ProvenanceRecord(
            corpus=DEFAULT_CORPUS,
            audio_paths_note="data_pipeline/data02_out/real (OpenCPOP); windows via ann timeline",
            measurement_tool=self.measurement_method,
            windows_used=len(windows),
            windows_rejected=max(0, n_lib - len(windows)),
            aggregation="q_g-weighted median + IQR (identity_factory.aggregation)",
            inversion_version=DEFAULT_INVERT,
            solver=DEFAULT_SOLVER,
            validation=DEFAULT_VALIDATE,
            source_files=src,
            extra={
                "factory": "identity_factory v1",
                "ep": "EP-01",
                "offline_only": True,
            },
        )

        roles = qg_roles([w.q_g for w in windows]) if windows else qg_roles([])
        roles.update({
            "role_aggregation_weight": True,
            "role_inversion_confidence": True,
            "role_geometry_uncertainty_contribution": True,
        })

        identity_set_stub = {
            "canonical": measured.to_dict(),
            "exemplars": [],
            "clusters": [],
            "distribution": {
                "n_windows": len(windows),
                "window_f1_iqr": f1_unc,
                "window_f2_iqr": f2_unc,
                "window_f3_iqr": f3_unc,
            },
            "regimes": {"f0_context": obs.f0_regime},
            "provenance_ref": "provenance",
            "status": "EP-01 stub — exemplars/clusters filled in EP-02/A2",
        }

        body = {
            "measured": measured.to_dict(),
            "observation": obs.to_dict(),
            "windows": [w.to_dict() for w in windows[:50]],  # cap for package size
            "qg_roles": roles,
        }
        pkg = IdentityPackage(
            phoneme_id=phoneme_id,
            measured=measured,
            observation=obs,
            provenance=prov,
            windows=windows,
            qg_roles=roles,
            identity_set_stub=identity_set_stub,
            package_sha16=sha16_obj(body),
        )
        return pkg

    def build_all(self, phonemes: Sequence[str] = ("a", "i", "u", "e", "o"),
                  **kw) -> Dict[str, IdentityPackage]:
        return {p: self.build(p, **kw) for p in phonemes}


def default_observation() -> ObservationContext:
    return ObservationContext(
        f0_regime="opencpop-mixed (MIDI-sung; bins in geo_library)",
        measurement_method=DEFAULT_MEASURE,
        window_ms=(24.0, 24.0),
        snr_db=None,
        speaker_id="multi-opencpop",
        speaker_class="singer-mixed",
        register="modal-sung",
        recording_condition="OpenCPOP studio singing",
        sample_rate_hz=16000,
        extra={"f0_bins": ["<55", "55-67", ">=67"], "note": "F0 is context, not identity"},
    )
