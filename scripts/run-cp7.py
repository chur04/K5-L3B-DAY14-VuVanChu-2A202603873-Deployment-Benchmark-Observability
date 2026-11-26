"""Run the lab's original load/eval tools on Linux and preserve real evidence."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEVELOP = ROOT / "06-lab-complete/benchmark-observability/develop"
REPORTS = DEVELOP / "reports"
OUT = ROOT / "reports/cp7"
KB = DEVELOP / "utils/mock_llm.py"
GOLDEN = DEVELOP / "eval/golden_dataset.jsonl"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def server(version, port, slow, label):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))
    env = {**os.environ, "AGENT_VERSION": version, "PORT": str(port),
           "LLM_MODEL": "mock-llm-small", "AGENT_API_KEY": "",
           "MOCK_LATENCY_MS": "120", "MOCK_JITTER_MS": "60", "MOCK_SLOW_RATE": str(slow),
           "MOCK_SLOW_MS": "1500", "MOCK_ERROR_RATE": "0.01", "MOCK_RETRIEVAL_MS": "20",
           "PYTHONPATH": str(DEVELOP), "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    with (OUT / (label + "-server.log")).open("ab") as log:
        process = subprocess.Popen([sys.executable, "app.py"], cwd=DEVELOP, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(timeout=2, trust_env=False) as client:
                for attempt in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("Server exited: " + label)
                    try:
                        response = client.get(f"http://127.0.0.1:{port}/health")
                        if response.status_code == 200 and response.json()["agent_version"] == version:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Server startup timeout: " + label)
            yield env
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def tool(name, args, env, manifest):
    print("Running " + name, flush=True)
    destination = REPORTS / (name + ".json")
    if destination.exists():
        if manifest.get("resume"):
            recorded = [run for run in manifest["runs"] if run["name"] == name]
            assert len(recorded) == 1 and recorded[0]["kb_sha256"] == sha(KB)
            assert sha(destination) == sha(ROOT / "reports" / destination.name)
            print("Keeping completed measurement: " + name, flush=True)
            return json.loads(destination.read_text(encoding="utf8"))
        raise RuntimeError("Refusing to overwrite existing evidence: " + str(destination))
    command = [sys.executable, *args, "--out", "reports/" + destination.name]
    started = datetime.now().astimezone().isoformat()
    with (OUT / (name + ".txt")).open("wb") as log:
        result = subprocess.run(command, cwd=DEVELOP, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240)
    assert result.returncode in (0, 1), name
    assert destination.exists(), name
    report = json.loads(destination.read_text(encoding="utf8"))
    if name.startswith("load_"):
        assert report["total_requests"] == 300
        assert set(report["status_codes"]).issubset({"200", "503"}), report["status_codes"]
        expected_exit = 0 if report["slo"]["passed"] else 1
    else:
        assert report["total"] == 23
        expected_exit = 0 if report["quality_gate"]["passed"] else 1
    assert result.returncode == expected_exit
    shutil.copyfile(destination, ROOT / "reports" / destination.name)
    manifest["runs"].append({"name": name, "started_at": started,
        "finished_at": datetime.now().astimezone().isoformat(), "exit_code": result.returncode,
        "command": command[1:], "kb_sha256": sha(KB),
        "agent_version": env["AGENT_VERSION"], "slow_rate": env["MOCK_SLOW_RATE"]})
    (OUT / "run-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("baseline", "fixed"))
    parser.add_argument("--resume", action="store_true", help="Continue baseline without overwriting completed runs")
    args = parser.parse_args()
    if os.name != "posix":
        raise SystemExit("Run in WSL/Linux")
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    golden_sha = sha(GOLDEN)
    if args.phase == "baseline":
        report_path = ROOT / "BENCHMARK_REPORT.md"
        if not report_path.exists():
            shutil.copyfile(ROOT / "06-lab-complete/benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md", report_path)
        if not args.resume:
            assert not (OUT / "mock_llm-before.py").exists(), "Use --resume to preserve baseline evidence"
            shutil.copyfile(KB, OUT / "mock_llm-before.py")
        manifest = {"python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
            "cpuinfo": Path("/proc/cpuinfo").read_text().split("model name", 1)[-1].splitlines()[0].strip(),
            "meminfo": Path("/proc/meminfo").read_text().splitlines()[:3],
            "golden_sha256": golden_sha, "model": "mock-llm-small", "mock_error_rate": 0.01,
            "mock_latency_ms": 120, "mock_jitter_ms": 60, "mock_slow_ms": 1500,
            "mock_retrieval_ms": 20, "server_workers": 1, "runs": []}
        if args.resume:
            manifest = json.loads((OUT / "run-manifest.json").read_text(encoding="utf8"))
            assert manifest["golden_sha256"] == golden_sha
            assert sha(KB) == sha(OUT / "mock_llm-before.py")
            manifest["resume"] = True
        with server("v2", 8002, 0.03, "v2-default") as env:
            for concurrency in (1, 10, 50, 100):
                tool("load_v2_c" + str(concurrency), ["load_test.py", "--url", "http://localhost:8002",
                     "--requests", "300", "--concurrency", str(concurrency)], env, manifest)
        for slow in ("0", "0.03", "0.1"):
            with server("v2", 8002, slow, "v2-slow-" + slow) as env:
                tool("load_v2_slow_" + slow, ["load_test.py", "--url", "http://localhost:8002",
                     "--requests", "300", "--concurrency", "20"], env, manifest)
        with server("v1", 8001, 0.03, "eval-v1") as env:
            tool("eval_v1", ["eval/run_eval.py", "--url", "http://localhost:8001"], env, manifest)
        with server("v2", 8002, 0.03, "eval-v2-before") as env:
            tool("eval_v2", ["eval/run_eval.py", "--url", "http://localhost:8002",
                 "--baseline", "reports/eval_v1.json"], env, manifest)
    else:
        manifest = json.loads((OUT / "run-manifest.json").read_text(encoding="utf8"))
        assert manifest["golden_sha256"] == golden_sha
        assert sha(KB) != sha(OUT / "mock_llm-before.py"), "Fix the KB before the final evaluation"
        with server("v2", 8002, 0.03, "eval-v2-fixed") as env:
            report = tool("eval_v2_fixed", ["eval/run_eval.py", "--url", "http://localhost:8002",
                "--min-accuracy", "1.0", "--baseline", "reports/eval_v2.json"], env, manifest)
            assert report["passed"] == 23 and report["errors"] == 0 and report["quality_gate"]["passed"]
            with httpx.Client(timeout=5) as client:
                metrics = client.get("http://127.0.0.1:8002/metrics")
                assert metrics.status_code == 200
                (OUT / "metrics-after-fixed.txt").write_text(metrics.text, encoding="utf8")
    assert sha(GOLDEN) == golden_sha, "Golden dataset must remain unchanged"
    print("Completed phase: " + args.phase, flush=True)


if __name__ == "__main__":
    main()
