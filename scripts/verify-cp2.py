"""Collect CP2 image sizes, container HTTP responses and Compose evidence.

Build my-agent:develop and my-agent:advanced from the repository root first.
The script stops its own containers and stack after saving evidence; volumes remain.
"""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time
import uuid
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/cp2"
OUT.mkdir(parents=True, exist_ok=True)
COMPOSE = ["docker", "compose", "-p", "k5-day14-docker", "-f", "02-docker/production/docker-compose.yml"]


def command(args, name=None, timeout=120, check=True):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout)
    if name:
        (OUT / name).write_text("$ " + " ".join(args) + "\n" + result.stdout + result.stderr, encoding="utf-8")
    if check and result.returncode:
        raise RuntimeError(f'{" ".join(args)}: {result.stderr[-2000:]}')
    return result


def wait_health(base):
    with httpx.Client(base_url=base, timeout=3) as client:
        for _ in range(90):
            try:
                if client.get("/health").status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(.5)
    raise RuntimeError(f"Health timeout: {base}")


def request(base, method, path, body=None):
    with httpx.Client(base_url=base, timeout=10) as client:
        response = client.request(method, path, json=body) if body is not None else client.request(method, path)
    result = {"method": method, "url": base + path, "body": body,
              "status": response.status_code, "http_version": response.http_version,
              "headers": dict(response.headers), "response": response.json()}
    assert response.status_code == 200, result
    return result


def main():
    evidence = {"run_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(), "images": {}, "standalone": {}}
    command(["docker", "version"], "docker-version.txt")
    command(["docker", "images", "my-agent", "--no-trunc"], "docker-images.txt")
    for tag in ("develop", "advanced"):
        image = json.loads(command(["docker", "image", "inspect", f"my-agent:{tag}"]).stdout)[0]
        evidence["images"][tag] = {"id": image["Id"], "size_bytes": image["Size"],
                                   "size_mb": round(image["Size"] / 1_000_000, 3),
                                   "user": image["Config"].get("User", ""),
                                   "cmd": image["Config"]["Cmd"],
                                   "layers": len(image["RootFS"]["Layers"])}
        name = f"day14-cp2-{tag}-{uuid.uuid4().hex[:8]}"
        command(["docker", "run", "-d", "--name", name, "-p", "127.0.0.1::8000", f"my-agent:{tag}"])
        try:
            port = json.loads(command(["docker", "inspect", name]).stdout)[0]["NetworkSettings"]["Ports"]["8000/tcp"][0]["HostPort"]
            base = f"http://127.0.0.1:{port}"
            wait_health(base)
            evidence["standalone"][tag] = [request(base, "GET", "/health")]
            evidence["standalone"][tag].append(
                request(base, "POST", "/ask?question=What%20is%20Docker?") if tag == "develop" else
                request(base, "POST", "/ask", {"question": "What is Docker?"}))
            if tag == "advanced":
                evidence["standalone"][tag].append(request(base, "GET", "/ready"))
                identity = command(["docker", "exec", name, "id"]).stdout.strip()
                evidence["images"][tag]["runtime_identity"] = identity
                tools = command(["docker", "exec", name, "python", "-c",
                    "import json,shutil; print(json.dumps({k:shutil.which(k) for k in ['gcc','pip','uvicorn']}))"]).stdout
                evidence["images"][tag]["runtime_tools"] = json.loads(tools)
                assert evidence["images"][tag]["runtime_tools"]["gcc"] is None
        finally:
            command(["docker", "logs", name], f"{tag}-container.log", check=False)
            command(["docker", "rm", "-f", name], check=False)
    dev = evidence["images"]["develop"]["size_bytes"]
    advanced = evidence["images"]["advanced"]["size_bytes"]
    evidence["size_reduction_percent"] = round((dev - advanced) / dev * 100, 3)
    command(COMPOSE + ["config", "--quiet"], "compose-validation.txt")
    try:
        command(COMPOSE + ["up", "-d", "--build", "--scale", "agent=2", "--wait", "--wait-timeout", "180"], "compose-up.txt", timeout=300)
        command(COMPOSE + ["ps", "-a"], "compose-ps.txt")
        command(COMPOSE + ["exec", "-T", "nginx", "nginx", "-t"], "nginx-config-test.txt")
        wait_health("http://127.0.0.1")
        evidence["nginx"] = [request("http://127.0.0.1", "GET", "/health"),
                             request("http://127.0.0.1", "GET", "/ready"),
                             request("http://127.0.0.1", "POST", "/ask", {"question": "Explain microservices"})]
        evidence["redis_ping"] = command(COMPOSE + ["exec", "-T", "redis", "redis-cli", "ping"]).stdout.strip()
        assert evidence["redis_ping"] == "PONG"
        agent_ids = command(COMPOSE + ["ps", "-q", "agent"]).stdout.split()
        assert len(agent_ids) == 2
        evidence["agent_replicas"] = len(agent_ids)
        evidence["container_states"] = [{"name": x["Name"], "status": x["State"]["Status"],
            "health": x["State"].get("Health", {}).get("Status", "not-configured")}
            for x in json.loads(command(["docker", "inspect", *command(COMPOSE + ["ps", "-q"]).stdout.split()]).stdout)]
    finally:
        command(COMPOSE + ["logs", "--no-color"], "compose.log", check=False)
        command(COMPOSE + ["down"], "compose-down.txt", check=False)
    (OUT / "results.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = []
    responses = [r for group in evidence["standalone"].values() for r in group] + evidence["nginx"]
    for response in responses:
        lines += [f'{response["method"]} {response["url"]}',
                  f'{response["http_version"]} {response["status"]}',
                  *[f'{k}: {v}' for k, v in response["headers"].items()], "",
                  json.dumps(response["response"], ensure_ascii=False), ""]
    (OUT / "http-tests.txt").write_text("\n".join(lines), encoding="utf-8")
    # Keep console output ASCII-safe on Windows; evidence files stay UTF-8.
    print(f'CP2 OK: develop={dev / 1_000_000:.3f} MB; advanced={advanced / 1_000_000:.3f} MB; '
          f'reduction={evidence["size_reduction_percent"]:.3f}%; replicas={evidence["agent_replicas"]}')


if __name__ == "__main__":
    main()
