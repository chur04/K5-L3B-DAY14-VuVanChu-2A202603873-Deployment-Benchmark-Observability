# Source from WSL: source scripts/activate-environment.sh
day14_project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "${DAY14_ENV_ROOT:-$HOME/.venvs}/day14/bin/activate"
export PYTHONPATH="$day14_project_root"
export REDIS_URL=redis://127.0.0.1:6379/0
export PYTHONUTF8=1
