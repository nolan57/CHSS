# -*- coding: utf-8 -*-
"""geometry_recertification — Stage-1 offline normative closed-loop package.

Implements DR docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md
Stage 1 ONLY: offline multi-start 19-dof B-spline re-derivation of geometry
values against the fixed normative identity (geo-lib formants_meas), plus
C1-C5 certification and the CertifiedRealizationSet artifact.

HARD BOUNDARIES (DR §1/§2):
- PCF-1 is READ-ONLY here; nothing in this package is imported by any
  runtime module (verify_ep12 RUNTIME_MODULES / ALLOWED_RUNTIME_IMPORTS
  deliberately exclude it).
- Ratio-class objectives only: absolute H(dB)/envelope targets stay
  excluded (Master Plan §1.2 #1 falsified path).
- Identity is never modified; the loop re-derives geometry values only
  (EP-00 reverse-write prohibition; EP2-I04).
"""
