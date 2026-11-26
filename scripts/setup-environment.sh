#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
env_root="${DAY14_ENV_ROOT:-$HOME/.venvs}"
python3 -m venv "$env_root/day14"
"$env_root/day14/bin/python" -m pip install --upgrade pip
"$env_root/day14/bin/python" -m pip install -r "$project_root/scripts/requirements-local.txt"
"$env_root/day14/bin/python" -m pip check
python3 -m venv "$env_root/day14-gateway"
"$env_root/day14-gateway/bin/python" -m pip install -r "$project_root/04-api-gateway/production/requirements.txt"
"$env_root/day14-gateway/bin/python" -m pip check
for folder in 01-localhost-vs-production/production 06-lab-complete 06-lab-complete/benchmark-observability/production; do
    if [[ ! -e "$project_root/$folder/.env" ]]; then
        cp -- "$project_root/$folder/.env.example" "$project_root/$folder/.env"
    fi
done
for folder in 02-docker/production 05-scaling-reliability/production; do
    if [[ ! -e "$project_root/$folder/.env.local" ]]; then
        touch -- "$project_root/$folder/.env.local"
    fi
done
echo "Installed. Activate: source $env_root/day14/bin/activate"
echo "Part 4 production: source $env_root/day14-gateway/bin/activate"
