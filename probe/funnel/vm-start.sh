#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
tmux has-session -t funnel 2>/dev/null && exit 0
tmux new-session -d -s funnel \
  "export PATH=$HOME/.local/bin:$PATH NECRO_CACHE=\$HOME/necro-cache NECRO_LEVELS=24,12,8,4,2,1 NECRO_TIGHT_LEVEL=12 NECRO_MIN_HOST_FREE_GB=4 NECRO_POOL_OFFSET=20395; exec bash probe/funnel/vm-batches.sh"
