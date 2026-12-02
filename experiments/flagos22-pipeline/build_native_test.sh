#!/usr/bin/env bash
set -euo pipefail
g++ -std=c++17 -DOMPI_SKIP_MPICXX /work/scripts/test_allreduce.cpp \
  -I/work/sources/FlagCX/flagcx/include -I/opt/maca/ompi/include \
  -L/opt/maca/ompi/lib -lmpi -L/work/wheels/FlagCX -lflagcx \
  -o /work/scripts/test_allreduce
