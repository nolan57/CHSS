#!/usr/bin/env bash
# Chained driver: after the OpenCPOP full build completes, run the
# OpenSinger pilot (76 speakers x top-4 coverage utts), then run the gate
# suites on both corpora. Idempotent per-stage (per-utt caches; gate JSONs
# are evidence files regenerated fresh each run).
set -u
cd "$(dirname "$0")"
LOG=stg2_real_full_run.log
OS_LOG=stg2_os_pilot_run.log

echo "[driver] waiting for OpenCPOP full build ($LOG)..."
while ! grep -q "window records" "$LOG" 2>/dev/null; do
  sleep 300
done
echo "[driver] OpenCPOP full done: $(grep 'window records' "$LOG" | tail -1)"

echo "[driver] launching OpenSinger pilot (76x4)..."
python -X utf8 data_pipeline/data03_stg2_real_geo_os.py \
  --per-speaker 4 --workers 10 > "$OS_LOG" 2>&1
tail -1 "$OS_LOG"

echo "[driver] gate suite: OpenCPOP full (tier full)"
python -X utf8 verify_stg2_real_geo.py --tier full \
  > stg2_real_gate_full_run.log 2>&1
tail -2 stg2_real_gate_full_run.log

echo "[driver] gate suite: OpenSinger pilot (tier pilot)"
python -X utf8 verify_stg2_real_geo.py \
  --lib-dir data_pipeline/data03_stg2_real_geo_os \
  --out stg2_os_pilot_out.json --tier pilot \
  > stg2_os_gate_run.log 2>&1
tail -2 stg2_os_gate_run.log

echo "[driver] ALL STAGES COMPLETE $(date)"
