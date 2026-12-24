#!/bin/zsh
set -eu
cd -- "${0:A:h}"
python3 -B -S run.py --enable-codex --open
