"""Exercise Part 6 Compose on an isolated port; preserve only redacted evidence."""
import json
import os
from pathlib import Path
import socket
import subprocess
import time

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
PART = ROOT / "06-lab-complete"
OUT = ROOT / "reports/cp5"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = os.environ.copy()
    env.update(PORT=str(port), REDIS_KEY_PREFIX="cp5-compose")
    key = env.get("AGENT_API_KEY") or dotenv_values(PART / ".env")["AGENT_API_KEY"]
    assert key, "Prepare the ignored Part 6 .env first"
    compose = ["docker", "compose", "-p", "k5-day14-final", "-f", str(PART / "docker-compose.yml")]

    def command(args, name=None):
        result = subprocess.run(args, cwd=PART, env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
        if name:
            (OUT / name).write_text((result.stdout + result.stderr).replace(key, "<redacted>"), encoding="utf8")
        if result.returncode:
            raise RuntimeError(f"Command failed ({result.returncode}); see {name}")
        return result.stdout.strip()

    results = {"port": port, "project": "k5-day14-final", "checks": {}}
    try:
        command(compose + ["up", "-d", "--build", "--wait", "--wait-timeout", "120"], "compose-build.txt")
        base = f"http://127.0.0.1:{port}"
        with httpx.Client(base_url=base, timeout=10) as client:
            for path in ("/health", "/ready"):
                response = client.get(path)
                assert response.status_code == 200
                results["checks"][path] = response.status_code
            response = client.post("/ask", json={"question": "What is deployment?"})
            assert response.status_code == 401
            results["checks"]["missing_key"] = response.status_code
            response = client.post("/ask", json={"question": "What is deployment?"}, headers={"X-API-Key": key})
            assert response.status_code == 200, response.text
            results["checks"]["authorized"] = {"status": response.status_code, "body": response.json()}
            uid = command(compose + ["exec", "-T", "agent", "id", "-u"])
            assert uid != "0"
            results["checks"]["non_root_uid"] = uid
            results["checks"]["pid1"] = command(compose + ["exec", "-T", "agent", "python", "-c", "print(open('/proc/1/cmdline').read().replace(chr(0), ' '))"])
            command(compose + ["stop", "redis"], "redis-stop.txt")
            for path, status in (("/health", 200), ("/ready", 503)):
                response = client.get(path)
                assert response.status_code == status
                results["checks"]["redis_down_" + path] = status
            response = client.post("/ask", json={"question": "Hello"}, headers={"X-API-Key": key})
            assert response.status_code == 503
            results["checks"]["redis_down_ask"] = response.status_code
            command(compose + ["start", "redis"], "redis-start.txt")
            for attempt in range(40):
                if client.get("/ready").status_code == 200:
                    break
                time.sleep(0.25)
            else:
                raise AssertionError("Readiness did not recover")
            results["checks"]["redis_recovery"] = 200
        image = command(compose + ["images", "-q", "agent"])
        results["image_bytes"] = int(command(["docker", "image", "inspect", image, "--format", "{{.Size}} "]))
        command(compose + ["ps"], "compose-ps.txt")
        command(compose + ["logs", "--no-color", "agent"], "compose-agent.log")
        results["passed"] = True
    finally:
        command(compose + ["down"], "compose-cleanup.txt")
        (OUT / "compose-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(results, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
