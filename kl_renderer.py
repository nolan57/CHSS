# -*- coding: utf-8 -*-
"""kl_renderer: PCA-R Renderer implementation (Kelly–Lochbaum continuous path).

Implements `dss_runtime.Renderer` exactly:

    prepare(ctx, state)
    render(trajectory, ctx, state) -> AudioBuffer   # continuous only
    finalize()

Hard rules (C++ Runtime object model):
  * Input is PhonemeTrajectory (never a phoneme WAV).
  * Output is a single continuous AudioBuffer (never per-phoneme wav concat).
  * Component identity is NOT defined here — Renderer realizes, does not
    redefine identity.
  * DSP backends (LF source, waveguide) stay behind this plugin boundary;
    Core object graph is only what C++ can express.

Run smoke:  python -X utf8 kl_renderer.py
"""
from __future__ import annotations

import os
import sys
from typing import Any, Mapping, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import (
    AudioBuffer,
    Renderer,
    RuntimeContext,
    RuntimeState,
)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN


# Calibrated realization params (rq_recal_loop; identity FROZEN).
# Track-A: implementation-only knobs — never geo-lib a44 / formants_meas.
# F0-regime aspiration map (DR DSS_Renderer_Production_Aspiration_DR_2026-10-04
# §5 rev 2): pass 1 (flat beta=-1.0) overshot at 120 Hz (HF +25.9 dB, L1
# worse) — the required aspiration is F0-dependent (RQD F0-strat: deficit
# worsens with F0). Anchors calibrated from the measured beta->HF slopes at
# both regimes (pass-1 evidence rq_g1c_c3new_prod_rerender_out.json);
# linear interpolation, clamped to [120, 500] Hz. Realization-only —
# identity (AcousticState/geometry/formants_meas) untouched by construction.
DEFAULT_PARAMS = {
    "loss_alpha": 0.15,
    "r_lip": -0.95,
    "a_glottis": 8e-6,
    "tract_len": 0.175,
    "noise_beta_120": -4.4,
    "noise_beta_350": -2.3,
}


class KLRenderer(Renderer):
    """Continuous KL waveguide renderer (44.1 kHz default).

    Realization path (Runtime object model):
        PhonemeTrajectory → geometry series + f0 series
            → one continuous LF source
            → TractWaveguide (lattice rate)
            → resample to ctx.sample_rate
            → AudioBuffer
    """
    renderer_id = "kl44"

    def __init__(self, params: Optional[Mapping[str, float]] = None,
                 lf_controls: Optional[Mapping[str, float]] = None,
                 source_config: Optional[Mapping[str, Any]] = None):
        self.params = dict(DEFAULT_PARAMS)
        if params:
            # numeric params keep the historical float() coercion; the
            # DFTS seam payloads (params["dfts"], params["dfts_geometry"],
            # dicts/True) are non-numeric seam values and pass through
            # untouched.
            for k, v in params.items():
                if k in ("dfts", "dfts_geometry"):
                    self.params[k] = v      # dict or True — never float()
                    continue
                try:
                    self.params[k] = float(v)
                except (TypeError, ValueError):
                    self.params[k] = v
        self.lf_controls = {
            "tension": 0.5, "airflow": 0.4, "omega": 0.5,
            "larynx_r": 0.5, "attack": 0.3,
        }
        if lf_controls:
            self.lf_controls.update({k: float(v) for k, v in lf_controls.items()})
        # A2 arm B seam (Study DR s11.3, DR-1 authorized, source module ONLY):
        # a singer source configuration replaces the fixed-LF source output
        # on the constant-F0 path ONLY when explicitly loaded here. With
        # source_config=None the code path below is byte-identical to the
        # pre-seam renderer (verified by verify_a2_arm_b_gate.py against the
        # FE-W1R-01 prefix reference hashes). The glide path (lf_flow_f0t)
        # is NOT routed through the configuration — registered deferral.
        self.source_config = dict(source_config) if source_config else None
        self._wg: Optional[TractWaveguide] = None

    def prepare(self, ctx: RuntimeContext, state: RuntimeState) -> None:
        self._wg = TractWaveguide(
            loss_alpha=float(self.params["loss_alpha"]),
            r_lip=float(self.params["r_lip"]),
            a_glottis=float(self.params["a_glottis"]),
            tract_len=float(self.params.get("tract_len", 0.175)),
        )

    def _noise_bias(self, f0_hz: float) -> float:
        """F0-regime aspiration level (DR §5 rev 2): linear between the two
        calibrated anchors, clamped to [120, 500] Hz. Optional flat override
        via params["noise_bias"] (diagnostic sweeps)."""
        flat = self.params.get("noise_bias")
        if flat is not None:
            return float(flat)
        f0 = min(max(float(f0_hz), 120.0), 500.0)
        f_lo = 120.0
        f_hi = 350.0
        b_lo = float(self.params["noise_beta_120"])
        b_hi = float(self.params["noise_beta_350"])
        if f0 <= f_lo:
            return b_lo
        if f0 >= f_hi:
            return b_hi
        return b_lo + (b_hi - b_lo) * (f0 - f_lo) / (f_hi - f_lo)

    @staticmethod
    def _meta_controls(trajectory):
        """rd/asp/f0 control trajectories shared by the DFTS filter seam
        and the D6/D7 geometry seam (one extraction, one semantics)."""
        meta = (trajectory.meta or {}) if getattr(
            trajectory, "meta", None) else {}
        return meta

    def render(self, trajectory, ctx: RuntimeContext,
               state: RuntimeState) -> AudioBuffer:
        if self._wg is None:
            self.prepare(ctx, state)
        wg = self._wg
        assert wg is not None

        geoms = trajectory.geometry_series()          # (T, N_SEG) m^2
        f0s = trajectory.f0_series()
        if geoms.size == 0:
            return AudioBuffer(sample_rate=ctx.sample_rate)

        f0 = float(np.median(f0s)) if f0s.size else 120.0
        duration_s = max(0.02, float(trajectory.duration_ms) / 1000.0)
        n_src = int(round(duration_s * int(ctx.sample_rate)))
        ctrl = self.lf_controls
        # Continuous F0(t): if trajectory f0 varies, use phase-continuous source
        use_f0t = (
            f0s.size >= 2
            and float(np.max(f0s) - np.min(f0s)) > 1e-3
            or bool(getattr(trajectory, "meta", None) and
                    (trajectory.meta or {}).get("f0_t_hz"))
        )
        if use_f0t:
            from tract.source_interface import lf_flow_f0t, lf_flow_f0t_rd
            # lf_rd seam (2026-11-01, LF-RD source round): >0 routes the
            # F0(t) song source through lf_flow_f0t_rd (LF-family flow
            # keyed to the global waveshape parameter Rd — the pressed/
            # breathy axis, the 声带发紧 counter-knob). Default 0.0 keeps
            # the Rosenberg path byte-identical for every gated render.
            rd_key = float(self.params.get("lf_rd", 0.0))
            meta_rd_t = None
            if getattr(trajectory, "meta", None):
                meta_rd_t = (trajectory.meta or {}).get("rd_t")
            if rd_key > 0.0 or meta_rd_t is not None:
                if getattr(trajectory, "meta", None) and (trajectory.meta or {}).get("f0_t_hz"):
                    f0_traj = np.asarray(trajectory.meta["f0_t_hz"], dtype=np.float64)
                else:
                    f0_traj = f0s.astype(np.float64)
                rd_val = (np.asarray(meta_rd_t, dtype=np.float64)
                          if meta_rd_t is not None else rd_key)
                meta_asp_t = (trajectory.meta or {}).get("asp_t") \
                    if getattr(trajectory, "meta", None) else None
                u_g = lf_flow_f0t_rd(
                    f0_traj, n_src, sample_rate=int(ctx.sample_rate),
                    airflow=ctrl["airflow"], rd=rd_val,
                    aspiration=(np.asarray(meta_asp_t, dtype=np.float64)
                                if meta_asp_t is not None else None),
                    # Phase A aperiodic seams (2026-11-02, Hypopharynx +
                    # Aperiodic Source DR): per-cycle OQ-gated aspiration
                    # + jitter/shimmer. All default 0.0/absent -> the
                    # call is byte-identical to the pre-Phase-A renderer
                    # (enforced by verify_source_aperiodic.py G1).
                    asp_oq_mod=float(self.params.get("lf_asp_oq_mod", 0.0)),
                    asp_gate_peak=float(self.params.get(
                        "lf_asp_gate_peak", 1.0)),
                    asp_gate_width=float(self.params.get(
                        "lf_asp_gate_width", 0.30)),
                    jitter=float(self.params.get("lf_jitter", 0.0)),
                    shimmer=float(self.params.get("lf_shimmer", 0.0)),
                    # pressed-axis A/B arm switch (DR §9; removed after
                    # the blind ruling): True renders the PRE-repair flow
                    te_step_legacy=bool(self.params.get(
                        "lf_te_step_legacy", False)),
                )
            else:
                if getattr(trajectory, "meta", None) and (trajectory.meta or {}).get("f0_t_hz"):
                    f0_traj = np.asarray(trajectory.meta["f0_t_hz"], dtype=np.float64)
                else:
                    # expand frame f0 series to sample rate (linear)
                    f0_traj = f0s.astype(np.float64)
                # f0t_aspiration seam (2026-10-31, female-song A/B R6): the F0(t)
            # song path had ZERO breath noise — at F0 ~340 Hz the voiced
            # render carried no aperiodic energy at all, so the 2-8 kHz band
            # (28% of the real singer's LTAS, 4% ours) had nothing to lift:
            # both the loudness gap and the variant's F2/F3 formant shifts
            # were masked (female_layer_ab R5 numeric forensics).
            # lf_flow_f0t already owns the `aspiration` parameter (registered
            # open item "F0(t) glide noise parameter"); default 0.0 keeps
            # every gated path byte-identical.
                u_g = lf_flow_f0t(
                    f0_traj, n_src, sample_rate=int(ctx.sample_rate),
                    tension=ctrl["tension"], airflow=ctrl["airflow"],
                    omega=ctrl["omega"], larynx_r=ctrl["larynx_r"],
                    attack=ctrl["attack"],
                    aspiration=float(self.params.get("f0t_aspiration", 0.0)),
                    tp=float(self.params.get("lf_tp", 0.55)),
                    tn=float(self.params.get("lf_tn", 0.15)),
                    shimmer=float(self.params.get("lf_shimmer", 0.0)),
                )
        elif self.source_config is not None:
            # A2 arm B seam: fitted singer source (LF pulse + cycle variation
            # + band-aware aspiration) from the loaded configuration. Source
            # module ONLY — geometry/F0/duration targets and everything
            # downstream are untouched (Study DR s11.3).
            from differentiable.singer_source import singer_source_u16k
            u_np = singer_source_u16k(
                f0, n_src, int(ctx.sample_rate), self.source_config)
            u_g = torch.from_numpy(
                np.asarray(u_np, dtype=np.float32)).unsqueeze(0)
        else:
            u_g, _ = lf_flow(
                f0, ctrl["tension"], ctrl["airflow"], ctrl["omega"],
                ctrl["larynx_r"], ctrl["attack"], n_src,
                sample_rate=int(ctx.sample_rate),
                noise_bias=self._noise_bias(f0),
            )
        # DFTS seam (2026-11-01, Dynamic Formant Towing System technical
        # directive): opt-in time-varying SOS formant bank applied to the
        # glottal SOURCE as it enters the tract — the vocal-tract transfer
        # function is modulated (F1 towing / bandwidth narrowing /
        # singer's-formant cluster / breathiness compensation per
        # dynamic_formant_engine.py literature config) BEFORE the frozen
        # KL waveguide, not as a post-lip EQ. Controls come from the
        # trajectory meta (rd_t / asp_t — the G3 per-word fitted curves)
        # or the params fallbacks. Absent/False `params["dfts"]` -> this
        # block never executes -> byte-identical default path (enforced
        # by verify_a2_arm_b_gate.py G1 prefix-hash reference).
        dfts_cfg = self.params.get("dfts")
        if dfts_cfg is None or dfts_cfg is False:
            dfts_cfg = None
        elif dfts_cfg is True:
            dfts_cfg = {}
        # D6/D7 geometry modulation flag (dynamic_geometry_engine): opt-in
        # tract reshaping driven by the SAME rd/asp/f0 controls; normalized
        # here because the two seams interact (no double-applied F1).
        geo_cfg = self.params.get("dfts_geometry")
        if geo_cfg is None or geo_cfg is False:
            geo_cfg = None
        elif geo_cfg is True:
            geo_cfg = {}
        if dfts_cfg is not None:
            from dynamic_formant_engine import (
                DynamicFormantBank, DynamicTractConfig)
            meta = self._meta_controls(trajectory)
            rd_d = meta.get("rd_t", self.params.get("lf_rd", 1.1))
            asp_d = meta.get("asp_t", self.params.get("dfts_aspiration", 0.0))
            f0_d = meta.get("f0_t_hz", f0)
            overrides = {k: v for k, v in dfts_cfg.items()
                         if k not in ("debug_csv", "formants_base_hz")}
            if geo_cfg is not None and "f1_drop_frac_at_rd08" not in overrides:
                # coupling rule (directive 3): geometry carries the F1
                # movement when active — the filter bank keeps bandwidth /
                # singer's-formant / breathiness only (no double tow).
                overrides["f1_drop_frac_at_rd08"] = 0.0
            dyn = DynamicTractConfig(
                rd=rd_d, aspiration=asp_d, f0=f0_d,
                sample_rate=int(ctx.sample_rate),
                overrides=overrides,
                debug_csv=dfts_cfg.get("debug_csv"))
            if dfts_cfg.get("formants_base_hz") is not None:
                dyn.formants_base_hz = tuple(dfts_cfg["formants_base_hz"])
            bank = DynamicFormantBank(dyn)
            u_np = u_g.squeeze(0).detach().cpu().numpy().astype(np.float64)
            u_g = torch.from_numpy(
                bank.process(u_np).astype(np.float32)).unsqueeze(0)
            if dfts_cfg.get("debug_csv"):
                bank.write_debug_csv(dfts_cfg["debug_csv"])
        n_lat = int(round(duration_s * wg.sample_rate))
        u_lat = F.interpolate(
            u_g.unsqueeze(1), size=n_lat, mode="linear", align_corners=False
        ).squeeze(1) * GLOTTAL_FLOW_GAIN

        # FE-AE-01 (DR docs/design/
        # DSS_Renderer_Freeze_Exception_Amplitude_Envelope_DR_2026-10-06.md):
        # the ONLY seam of the amplitude-envelope Freeze Exception --
        # optional trajectory-level source attenuation. If the trajectory
        # carries meta["source_gain_t"], it multiplies the glottal source;
        # it is NOT a global energy/output control and nothing else here
        # changes. Absent key -> gain 1.0 -> byte-identical to the
        # pre-seam path (strictly additive seam; enforced by the
        # verify_render_envelope_gate.py reconstruction check).
        sg_meta = (trajectory.meta or {}).get("source_gain_t") \
            if getattr(trajectory, "meta", None) else None
        if sg_meta is not None:
            sg = np.asarray(sg_meta, dtype=np.float32).reshape(-1)
            if sg.size != n_lat:
                sg = np.interp(np.linspace(0, 1, n_lat),
                               np.linspace(0, 1, max(sg.size, 1)),
                               sg).astype(np.float32)
            u_lat = u_lat * torch.from_numpy(sg)[None, :]

        # Trajectory-faithful: expand frame geometries to lattice length
        # and run time-varying WG (no phoneme wav concat).
        T = geoms.shape[0]
        if T == 1:
            areas_lat = np.repeat(geoms, n_lat, axis=0)
        else:
            idx = np.linspace(0, T - 1, n_lat)
            i0 = np.floor(idx).astype(int)
            i1 = np.minimum(i0 + 1, T - 1)
            w = (idx - i0)[:, None]
            areas_lat = geoms[i0] * (1.0 - w) + geoms[i1] * w
        areas_lat = np.clip(areas_lat.astype(np.float32), 0.3e-4, None)

        # D6/D7 geometry modulation seam (2026-11-01, DFTS phase 2): opt-in
        # two-mode log-area warp of the NEUTRAL frame geometry driven by the
        # shared rd/asp/f0 controls (dynamic_geometry_engine.py). The frozen
        # 19-node -> B-spline -> 44-seg adapter contract is untouched — this
        # is a downstream realization warp; hop=64 in the engine matches the
        # forward_varying update_every=64 cadence below (keep in sync).
        # Absent/False `params["dfts_geometry"]` -> byte-identical path.
        if geo_cfg is not None:
            from dynamic_geometry_engine import (
                DynamicGeometryModulator, GeometryModConfig)
            meta_g = self._meta_controls(trajectory)
            rd_g = meta_g.get("rd_t", self.params.get("lf_rd", 1.1))
            asp_g = meta_g.get("asp_t",
                               self.params.get("dfts_aspiration", 0.0))
            f0_g = meta_g.get("f0_t_hz", f0)
            gcfg = GeometryModConfig(
                rd=rd_g, aspiration=asp_g, f0=f0_g,
                sample_rate=int(ctx.sample_rate),
                overrides={k: v for k, v in geo_cfg.items()
                           if not k.startswith("debug_")})
            mod = DynamicGeometryModulator(gcfg)
            areas_lat, _geo_trace = mod.modulate(areas_lat, wg.sample_rate)
            if any(geo_cfg.get(k) for k in ("debug_trace_csv",
                                            "debug_areas_csv",
                                            "debug_k_csv")):
                mod.write_debug_csvs(geo_cfg.get("debug_trace_csv"),
                                     geo_cfg.get("debug_areas_csv"),
                                     geo_cfg.get("debug_k_csv"))

        # Nasal branch (DR DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30
        # §3.2): optional trajectory-level nasal profile series. Frame-rate
        # (T, N_NASAL) rows expanded to lattice length with the same linear
        # interpolation as the oral geometry; row 0 is the velar-port area.
        # Absent key -> no nasal argument -> byte-identical renderer.
        nasal_lat = None
        nasal_meta = (trajectory.meta or {}).get("nasal_areas_t") \
            if getattr(trajectory, "meta", None) else None
        if nasal_meta is not None:
            nasal_frames = np.asarray(nasal_meta, dtype=np.float32)
            if nasal_frames.ndim != 2 or nasal_frames.shape[0] != T:
                raise ValueError(
                    f"nasal_areas_t must be (T={T}, N_NASAL), got "
                    f"{nasal_frames.shape}")
            if T == 1:
                nasal_lat = np.repeat(nasal_frames, n_lat, axis=0)
            else:
                nasal_lat = (nasal_frames[i0] * (1.0 - w)
                             + nasal_frames[i1] * w)
            nasal_lat = np.clip(nasal_lat.astype(np.float32), 0.0, None)

        # Hypopharynx seams (DR DSS_Hypopharynx_Aperiodic_Source_DR_
        # 2026-11-02), both opt-in and byte-identical when absent:
        # (a) epilarynx tube warp — plateau narrowing of the FINAL lattice
        #     geometry (downstream of the frozen adapter, DFTS-phase-2
        #     precedent; DR-calibrated segs 1..5 @ 0.25 cm^2). Absent/0.0
        #     "epilarynx_gain" -> untouched areas_lat.
        # (b) piriform fossa side branch — constant lumped-branch profile
        #     rows fed to forward_varying. Absent/0.0 "piriform_port_cm2"
        #     -> no piriform argument -> bit-identical renderer.
        epi_gain = float(self.params.get("epilarynx_gain", 0.0))
        if epi_gain > 0.0:
            from tract.tract_geometry import epilarynx_warp
            areas_lat = epilarynx_warp(
                torch.from_numpy(areas_lat), gain=epi_gain,
                seg_lo=int(self.params.get("epilarynx_lo", 1)),
                seg_hi=int(self.params.get("epilarynx_hi", 5)),
                a_epi_cm2=float(self.params.get("epilarynx_area_cm2", 0.25)),
                ramp=int(self.params.get("epilarynx_ramp", 1))).numpy()
        pir_port = float(self.params.get("piriform_port_cm2", 0.0))
        pir_areas_t = None
        if pir_port > 0.0:
            from tract.tract_geometry import piriform_branch_areas
            pir_prof = piriform_branch_areas(
                port_area_cm2=pir_port).astype(np.float32)
            pir_areas_t = torch.from_numpy(
                np.tile(pir_prof, (n_lat, 1)))

        # optional event source from trajectory meta (consonant bursts)
        ev_lat = trajectory.meta.get("event_source") if getattr(trajectory, "meta", None) else None
        ev_node = trajectory.meta.get("event_node") if getattr(trajectory, "meta", None) else None
        ev_node_t = trajectory.meta.get("event_node_t") if getattr(trajectory, "meta", None) else None
        ev_t = None
        if ev_lat is not None:
            ev = np.asarray(ev_lat, dtype=np.float32).reshape(-1)
            if ev.size != n_lat:
                ev = np.interp(np.linspace(0, 1, n_lat),
                               np.linspace(0, 1, max(ev.size, 1)), ev).astype(np.float32)
            ev_t = torch.from_numpy(ev)[None, :]
        # multi-stop sentences: per-sample junction index (-1 = silent)
        ev_node_arg = None
        if ev_node_t is not None:
            ev_node_arg = np.asarray(ev_node_t, dtype=np.int64).reshape(-1)
            if ev_node_arg.size != n_lat:
                raise ValueError(
                    f"event_node_t size {ev_node_arg.size} != lattice {n_lat}")
        elif ev_node is not None:
            ev_node_arg = int(ev_node)

        with torch.no_grad():
            p_lat = wg.forward_varying(
                torch.from_numpy(areas_lat),
                u_lat,
                update_every=64,
                event_source=ev_t,
                event_node=ev_node_arg,
                nasal_areas_t=(torch.from_numpy(nasal_lat)
                               if nasal_lat is not None else None),
                piriform_areas_t=pir_areas_t,
                piriform_idx=int(self.params.get("piriform_idx", 4)),
            )
            # anti-aliased downsample 86.5 kHz -> ctx rate (2026-10-31
            # crackle fix): linear interpolation aliased the lattice's
            # broadband closure-excitation (everything above Nyquist) into
            # the audible band — periodic per-period ticks ("噼啪/嘀嗒").
            # Polyphase resampling with a proper anti-alias filter.
            from scipy.signal import resample_poly
            import math as _math
            _g = _math.gcd(int(ctx.sample_rate), int(round(wg.sample_rate)))
            p_np = p_lat.squeeze(0).detach().cpu().numpy().astype(np.float64)
            p_out_np = resample_poly(p_np,
                                     int(ctx.sample_rate) // _g,
                                     int(round(wg.sample_rate)) // _g)
            if p_out_np.size < n_src:
                p_out_np = np.pad(p_out_np, (0, n_src - p_out_np.size))
            p_out = torch.from_numpy(
                p_out_np[:n_src].astype(np.float32))
        y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
        # radiation_diff seam (2026-10-31, female-song A/B R6): the waveguide
        # output `rad = (1 + r_lip) * f_plus` is lip VOLUME VELOCITY; far-field
        # radiated pressure is its time derivative (~+6 dB/oct). Without the
        # differentiation every render is one octave dark at the top —
        # measured R5: render centroid 841-910 Hz vs real 3023 Hz, 2-8 kHz
        # energy 3.7-5.1% vs 28.1%. First-order section y[n] = x[n] - a x[n-1]
        # (a=0 -> skip -> byte-identical default; 0.93 = physical +6 dB/oct
        # shelf). Realization-only: geometry, source, waveguide untouched.
        a_rad = float(self.params.get("radiation_diff", 0.0))
        if a_rad > 0.0:
            y = np.diff(y, prepend=y[:1] * 0.0, n=1) if a_rad >= 1.0 else \
                y - a_rad * np.concatenate(([0.0], y[:-1]))
        peak = float(np.abs(y).max()) if y.size else 0.0
        if peak > 1e-9:
            y = y / peak * 0.8

        buf = AudioBuffer(sample_rate=int(ctx.sample_rate))
        buf.append(y.astype(np.float32))
        # continuity bookkeeping (RuntimeState, not configuration)
        state.continuity.f0 = f0
        state.continuity.energy = float(np.sqrt(np.mean(y * y) + 1e-18)) if y.size else 0.0
        state.continuity.last_component_id = str(getattr(trajectory, "component_id", ""))
        state.global_f0 = f0
        return buf

    def finalize(self) -> None:
        self._wg = None


def smoke() -> int:
    """Minimal Runtime-object-model smoke (PCA-3 path)."""
    import json
    from phoneme_executable import ExecutionContext, ExecutablePhoneme
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=120.0, duration_ms=200.0))

    rctx = RuntimeContext(sample_rate=44100, renderer_id="kl44")
    rstate = RuntimeState()
    renderer = KLRenderer()
    renderer.prepare(rctx, rstate)
    buf = renderer.render(traj, rctx, rstate)
    renderer.finalize()

    ok = (
        isinstance(buf, AudioBuffer)
        and buf.data.size > 1000
        and np.isfinite(buf.data).all()
        and buf.duration_s() > 0.05
    )
    print("KLRenderer smoke", "PASS" if ok else "FAIL",
          "samples", int(buf.data.size), "dur_s", round(buf.duration_s(), 3),
          "sha16", buf.sha16())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(smoke())
