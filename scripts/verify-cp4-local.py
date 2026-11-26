"""Exercise the unchanged Part 5 develop app with a real in-flight SIGTERM on Linux."""
from datetime import datetime
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/cp4"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    if os.name != "posix":
        raise SystemExit("Run with Python in WSL/Linux: SIGTERM is required.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    folder = ROOT / "05-scaling-reliability/develop"
    env = {**os.environ, "PORT": str(port), "PYTHONPATH": str(folder), "PYTHONUNBUFFERED": "1"}
    data = {"run_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(), "os_name": os.name,
            "python": sys.version.split()[0], "port": port, "command": "python app.py", "checks": []}
    with (OUT / "develop-shutdown.log").open("wb") as log:
        process = subprocess.Popen([sys.executable, "app.py"], cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("Develop server exited before startup")
                    try:
                        if client.get("/health").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError("Develop startup timeout")
                for path in ("/health", "/ready"):
                    response = client.get(path)
                    assert response.status_code == 200
                    data["checks"].append({"path": path, "status": response.status_code, "body": response.json()})
                started = threading.Event()
                result = {}

                def request():
                    begin = time.perf_counter()
                    started.set()
                    try:
                        response = client.post("/ask", params={"question": "Graceful shutdown test"})
                        result.update(status=response.status_code, body=response.json())
                    except Exception as error:
                        result["error"] = type(error).__name__
                    result["duration_s"] = round(time.perf_counter() - begin, 4)

                worker = threading.Thread(target=request)
                worker.start()
                assert started.wait(5)
                time.sleep(.5)
                assert worker.is_alive(), "Request finished before SIGTERM; not an in-flight test"
                signal_at = time.perf_counter()
                process.send_signal(signal.SIGTERM)
                process.wait(timeout=15)
                worker.join(timeout=5)
                data["shutdown"] = {"signal": "SIGTERM", "request_in_flight_when_signalled": True,
                    "delay_before_signal_s": .5, "exit_code": process.returncode,
                    "signal_to_exit_s": round(time.perf_counter() - signal_at, 4), "request": result}
                assert not worker.is_alive()
                assert result.get("status") == 200, result
                assert process.returncode == 0, process.returncode
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    data["passed"] = True
    (OUT / "local-results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f'CP4 local OK: health/ready=200; in-flight request=200; SIGTERM exit={data["shutdown"]["exit_code"]}')


if __name__ == "__main__":
    main()
