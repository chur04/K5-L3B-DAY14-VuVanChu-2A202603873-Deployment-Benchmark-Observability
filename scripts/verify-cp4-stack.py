"""Run Part 5's original scaling demo, plus session failover and Redis outage checks."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/cp4"
OUT.mkdir(parents=True, exist_ok=True)
COMPOSE = ["docker", "compose", "-p", "k5-day14-scaling", "-f", "05-scaling-reliability/production/docker-compose.yml"]
BASE = "http://127.0.0.1:8080"


def command(args, name=None, timeout=120, check=True):
    result = subprocess.run(args, cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if name:
        (OUT / name).write_text("$ " + " ".join(args) + "\n" + result.stdout + result.stderr, encoding="utf-8")
    if check and result.returncode:
        raise RuntimeError(f'{" ".join(args)}: {result.stderr[-1500:]}')
    return result


def request(method, path, body=None):
    with httpx.Client(base_url=BASE, timeout=20, trust_env=False) as client:
        response = client.request(method, path, json=body) if body is not None else client.request(method, path)
    assert response.status_code == 200, (path, response.status_code, response.text)
    return {"method": method, "path": path, "status": response.status_code,
            "upstream": response.headers.get("X-Served-By"), "body": response.json()}


def wait_ready():
    for _ in range(60):
        try:
            if request("GET", "/ready")["body"].get("ready"):
                return
        except (httpx.HTTPError, AssertionError):
            pass
        time.sleep(.5)
    raise RuntimeError("Scaling stack readiness timeout")


def main():
    data = {"run_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(), "project": "k5-day14-scaling"}
    previous = command(["docker", "inspect", "day14-observability-nginx-1"], check=False)
    restore_nginx = previous.returncode == 0 and json.loads(previous.stdout)[0]["State"]["Running"]
    if restore_nginx:
        command(["docker", "stop", "day14-observability-nginx-1"], "observability-nginx-stop.txt")
    try:
        command(COMPOSE + ["up", "-d", "--build", "--scale", "agent=3", "--wait", "--wait-timeout", "180"],
                "compose-up.txt", timeout=300)
        command(COMPOSE + ["ps", "-a"], "compose-ps.txt")
        wait_ready()
        data["health"] = request("GET", "/health")
        data["ready"] = request("GET", "/ready")
        assert data["health"]["body"]["storage"] == "redis"
        agents = command(COMPOSE + ["ps", "-q", "agent"]).stdout.split()
        assert len(agents) == 3
        inspected = json.loads(command(["docker", "inspect", *agents]).stdout)
        data["agents"] = [{"name": node["Name"].lstrip("/"), "id": node["Id"],
            "health": node["State"]["Health"]["Status"],
            "ip": next(iter(node["NetworkSettings"]["Networks"].values()))["IPAddress"]} for node in inspected]
        assert all(node["health"] == "healthy" for node in data["agents"])
        command(COMPOSE + ["exec", "-T", "nginx", "nginx", "-t"], "nginx-config-test.txt")

        original = subprocess.run(
            [sys.executable, "test_stateless.py"], cwd=ROOT / "05-scaling-reliability/production",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60)
        (OUT / "original-test-stateless.txt").write_text(original.stdout + original.stderr, encoding="utf-8")
        assert original.returncode == 0
        session = re.search(r"Session ID:\s*([^\s]+)", original.stdout).group(1)
        history = request("GET", f"/chat/{session}/history")
        assert history["body"]["count"] == 10
        original_instances = sorted(set(re.findall(r"Request \d+: \[([^\]]+)\]", original.stdout)))
        assert len(original_instances) > 1
        data["original_script"] = {"exit_code": original.returncode, "session_id": session,
                                   "instances_seen": original_instances, "history": history}

        turns = []
        session = None
        questions = [f"CP4 turn {i}: What is Docker?" for i in range(1, 6)]
        for question in questions:
            response = request("POST", "/chat", {"question": question, "session_id": session})
            assert response["body"]["storage"] == "redis"
            session = response["body"]["session_id"]
            turns.append(response)
        history = request("GET", f"/chat/{session}/history")
        assert history["body"]["count"] == 10
        assert [m["content"] for m in history["body"]["messages"] if m["role"] == "user"] == questions
        data["session_test"] = {"session_id": session, "turns": turns, "history_before_stop": history}
        ttl = command(COMPOSE + ["exec", "-T", "redis", "redis-cli", "TTL", f"session:{session}"]).stdout.strip()
        data["session_test"]["redis_ttl_seconds"] = int(ttl)
        assert 0 < int(ttl) <= 3600
        first_ip = turns[0]["upstream"].split(":")[0]
        victim = next(node for node in data["agents"] if node["ip"] == first_ip)
        command(["docker", "stop", victim["name"]], "stop-one-agent.txt")
        command(COMPOSE + ["ps", "-a"], "compose-after-agent-stop.txt")
        question = "CP4 turn 6: session after stopping an agent"
        continuation = request("POST", "/chat", {"question": question, "session_id": session})
        assert continuation["body"]["session_id"] == session
        assert continuation["body"]["served_by"] != turns[0]["body"]["served_by"]
        history = request("GET", f"/chat/{session}/history")
        assert history["body"]["count"] == 12
        assert [m["content"] for m in history["body"]["messages"] if m["role"] == "user"] == questions + [question]
        data["failover"] = {"stopped_agent": victim["name"], "stopped_instance": turns[0]["body"]["served_by"],
                            "response": continuation, "history_after_stop": history}
        command(["docker", "start", victim["name"]], "restart-agent.txt")
        for _ in range(30):
            status = command(["docker", "inspect", "--format", "{{.State.Health.Status}}", victim["name"]]).stdout.strip()
            if status == "healthy":
                break
            time.sleep(.5)
        else:
            raise RuntimeError("Restarted agent did not become healthy before Redis outage test")
        data["restarted_agent_health"] = status

        redis_id = command(COMPOSE + ["ps", "-q", "redis"]).stdout.strip()
        command(["docker", "stop", redis_id], "redis-stop.txt")
        try:
            # Probe the already-running agent directly, bypassing Nginx's passive failure cache.
            probe = """import json, urllib.request, urllib.error
results = []
for path in ('/health', '/ready'):
    try:
        response = urllib.request.urlopen('http://127.0.0.1:8000'+path, timeout=20)
        results.append({'path':path,'status':response.status,'body':json.loads(response.read())})
    except urllib.error.HTTPError as error:
        results.append({'path':path,'status':error.code,'body':json.loads(error.read())})
print(json.dumps(results))
"""
            surviving = next(node for node in data["agents"] if node["name"] != victim["name"])
            outage = json.loads(command(["docker", "exec", surviving["name"], "python", "-c", probe],
                                        "redis-outage-probes.txt", timeout=90).stdout)
            assert [r["status"] for r in outage] == [200, 503], outage
            assert outage[0]["body"]["status"] == "degraded"
            data["redis_outage"] = outage
        finally:
            command(["docker", "start", redis_id], "redis-start.txt")
        wait_ready()
        data["redis_recovered"] = request("GET", "/ready")
        data["passed"] = True
        (OUT / "stack-results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as error:
        data["passed"] = False
        data["error"] = type(error).__name__
        (OUT / "failed-stack-results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    finally:
        command(COMPOSE + ["logs", "--no-color"], "compose.log", check=False)
        command(COMPOSE + ["down"], "compose-down.txt", check=False)
        if restore_nginx:
            command(["docker", "start", "day14-observability-nginx-1"], "observability-nginx-restore.txt")
    print("CP4 stack OK: 3 healthy agents; original demo passed; failover history=12; Redis outage health=200/ready=503")


if __name__ == "__main__":
    main()
