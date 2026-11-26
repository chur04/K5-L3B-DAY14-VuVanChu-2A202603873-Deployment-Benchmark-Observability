"""Rerun CP1-5 while keeping the original measurements and artifacts intact."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / ("recheck-cp1-cp5-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
WSL_ROOT = "/mnt/" + ROOT.drive[0].lower() + ROOT.as_posix()[2:]
LINUX_PYTHON = "/home/day14/.venvs/day14/bin/python"


def main():
    OUT.mkdir(parents=True)
    summary = {"started_at": datetime.now().astimezone().isoformat(), "performed_by": "AI assistant on the user's workspace", "checks": []}

    def run(name, command, cwd=ROOT, env=None):
        print("Checking " + name, flush=True)
        with (OUT / (name + ".txt")).open("wb") as log:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=600)
        summary["checks"].append({"name": name, "exit_code": result.returncode})
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
        if result.returncode:
            raise RuntimeError(f"{name} failed; see {OUT / (name + '.txt')}")

    def script(name, path, linux=False):
        destination = OUT / name
        destination.mkdir()
        # Redirect only the evidence directory in memory. No source files change.
        old = next(line for line in (ROOT / path).read_text(encoding="utf8").splitlines() if line.startswith("OUT = "))
        new = f"OUT = Path({str(destination)!r})"
        source_path = str(ROOT / path)
        if linux:
            source_path = WSL_ROOT + "/" + path
            target = WSL_ROOT + "/" + destination.relative_to(ROOT).as_posix()
            new = f"OUT = Path({target!r})"
        code = ("from pathlib import Path; "
                f"p=Path({source_path!r}); source=p.read_text(encoding='utf8'); "
                f"assert source.count({old!r}) == 1; "
                f"source=source.replace({old!r}, {new!r}, 1); "
                "exec(compile(source,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})")
        command = (["wsl", "-d", "Ubuntu-24.04", "-u", "day14", "--cd", WSL_ROOT, "--", LINUX_PYTHON, "-c", code]
                   if linux else [sys.executable, "-X", "utf8", "-c", code])
        run(name, command)

    script("cp1", "scripts/verify-cp1.py", linux=True)
    script("cp2", "scripts/verify-cp2.py")
    script("cp3", "scripts/verify-cp3.py")
    script("cp4-local", "scripts/verify-cp4-local.py", linux=True)
    script("cp4-stack", "scripts/verify-cp4-stack.py")
    run("cp5-readiness", ["wsl", "-d", "Ubuntu-24.04", "-u", "day14", "--cd", WSL_ROOT + "/06-lab-complete",
                          "--", "env", "REDIS_KEY_PREFIX=cp5-audit-" + uuid.uuid4().hex, LINUX_PYTHON,
                          "check_production_ready.py", "--redis-url", "redis://127.0.0.1:6379/0"])
    env = {**os.environ, "PYTHONPATH": str(ROOT / "06-lab-complete")}
    run("cp5-controls", [sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "06-lab-complete/tests", "-v"], env=env)
    script("cp5-compose", "scripts/verify-cp5.py")
    summary.update(passed=True, finished_at=datetime.now().astimezone().isoformat())
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print("All checks passed. Evidence: " + str(OUT), flush=True)


if __name__ == "__main__":
    main()
