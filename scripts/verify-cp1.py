"""Run CP1 examples in isolated processes and save actual HTTP evidence."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "cp1"
OUT.mkdir(parents=True, exist_ok=True)
results = {"run_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(),
           "python": sys.version.split()[0], "os_name": os.name, "examples": {}}

for variant in ("develop", "production"):
    folder = ROOT / "01-localhost-vs-production" / variant
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1",
           "DEBUG": "false", "ENVIRONMENT": "development", "PYTHONUNBUFFERED": "1",
           "PYTHONPATH": str(folder), "PYTHONIOENCODING": "utf-8"}
    # Develop's teaching example fixes port 8000 in __main__. Import its app
    # through uvicorn so the student's running server on 8000 stays available.
    command = ([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)]
               if variant == "develop" else [sys.executable, "app.py"])
    with tempfile.TemporaryFile(mode="w+b") as log:
        process = subprocess.Popen(command, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT)
        example = {"command": command[1:], "port": port, "requests": []}
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError(f"{variant} exited before startup")
                    try:
                        client.get("/").raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(.1)
                else:
                    raise RuntimeError(f"{variant} startup timeout")
                cases = [("GET", "/health", None), ("GET", "/ready", None)]
                cases += ([("POST", "/ask?question=Hello", None), ("POST", "/ask", {"question": "Hello"})]
                          if variant == "develop" else
                          [("POST", "/ask", {"question": "Hello"}), ("POST", "/ask", {})])
                for method, path, body in cases:
                    response = client.request(method, path, json=body) if body is not None else client.request(method, path)
                    example["requests"].append({"method": method, "path": path, "body": body,
                                                "status": response.status_code, "response": response.json()})
                expected = [404, 404, 200, 422] if variant == "develop" else [200, 200, 200, 422]
                assert [r["status"] for r in example["requests"]] == expected
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM) if os.name == "posix" else process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            example["shutdown_signal"] = "SIGTERM" if os.name == "posix" else "TerminateProcess"
            example["exit_code"] = process.returncode
            log.seek(0)
            text = log.read().decode("utf-8", errors="replace")
            text = text.replace("sk-hardcoded-fake-key-never-do-this", "[REDACTED_DEMO_KEY]")
            (OUT / f"{variant}.log").write_text(text, encoding="utf-8")
            invalid = 0
            for line in text.splitlines():
                if line.startswith("{"):
                    try:
                        json.loads(line)
                    except json.JSONDecodeError:
                        invalid += 1
            example["invalid_json_log_lines"] = invalid
        results["examples"][variant] = example

(OUT / "http-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(results, ensure_ascii=False, indent=2))
