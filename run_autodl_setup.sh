#!/usr/bin/env bash
# run_autodl_setup.sh — AutoDL pre-flight bootstrap.
#   ALWAYS invoke as:  bash run_autodl_setup.sh
#   (never ./run_autodl_setup.sh on a tainted mirror: a CRLF shebang breaks exec)
#
# Purpose (why this file exists):
#   1. The Windows checkout is LF, but non-git transfer paths (zip / editor
#      resave / sync tools) can re-inject CRLF into .sh files. A CRLF-tainted
#      `setup_autodl.sh` runs each line with a trailing \r word: `set -e` never
#      engages (the pre-flight loses its fail-fast guard). This bootstrap strips
#      every trailing CR from the shell entry points BEFORE they run.
#   2. AutoDL base images sometimes export an invalid OMP_NUM_THREADS, which
#      libgomp reports at every torch import. Unset it here so the torch check
#      and the M6B smoke run are quiet.
#
# CRLF-robustness: every command line ends in a comment so that, even if THIS
# file was also delivered CRLF-tainted, the stray \r lands inside the comment
# instead of gluing to the last operand.
sed -i 's/\r$//' setup_autodl.sh # strip CRLF from target script first
sed -i 's/\r$//' run_autodl_setup.sh # self-clean (effective from next invocation)
unset OMP_NUM_THREADS # libgomp: invalid-value noise on AutoDL images
unset OPENBLAS_NUM_THREADS # hygiene (numpy/BLAS)
unset MKL_NUM_THREADS # hygiene (Intel MKL)
bash ./setup_autodl.sh # run the (now LF-clean) pre-flight