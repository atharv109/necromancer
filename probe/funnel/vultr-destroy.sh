#!/usr/bin/env bash
# Destroy the necromancer-funnel Vultr VM. DO NOT run until the user says so.
# Reads the API key from $VULTR_API_KEY (or the Windows user env var); never prints it.
set -euo pipefail
ID=c603136c-138a-4a35-ace0-b20e1e0b7a21   # label necromancer-funnel, plan voc-c-32c-64gb-500s-amd, region ord
if [ -z "${VULTR_API_KEY:-}" ] && command -v powershell >/dev/null; then
  VULTR_API_KEY=$(powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('VULTR_API_KEY','User')" | tr -d '\r')
fi
[ -n "${VULTR_API_KEY:-}" ] || { echo "VULTR_API_KEY not set" >&2; exit 1; }
A="Authorization: Bearer $VULTR_API_KEY"
label=$(curl -s -H "$A" "https://api.vultr.com/v2/instances/$ID" | python -c "import json,sys;print(json.load(sys.stdin).get('instance',{}).get('label',''))")
[ "$label" = "necromancer-funnel" ] || { echo "instance $ID not found or label is '$label'; refusing" >&2; exit 1; }
code=$(curl -s -o /dev/null -w "%{http_code}" -H "$A" -X DELETE "https://api.vultr.com/v2/instances/$ID")
[ "$code" = 204 ] && echo "destroyed $ID" || { echo "delete returned HTTP $code" >&2; exit 1; }
