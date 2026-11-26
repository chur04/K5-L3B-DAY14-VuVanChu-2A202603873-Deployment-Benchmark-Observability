"""Run CP3 security examples and collect redacted, actual curl -i evidence."""
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import httpx
import jwt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/cp3"
OUT.mkdir(parents=True, exist_ok=True)
CURL = shutil.which("curl.exe") or shutil.which("curl")
GATEWAY_PYTHON = (ROOT / "04-api-gateway/production/.venv/Scripts/python.exe" if os.name == "nt"
                  else Path.home() / ".venvs/day14-gateway/bin/python")
API_KEY = secrets.token_hex(32)
JWT_SECRET = secrets.token_hex(32)
SECRET_VALUES = [API_KEY, JWT_SECRET]
RESULTS = {"run_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(), "requests": []}


def redact_text(text):
    for value in SECRET_VALUES:
        text = text.replace(value, "[REDACTED]")
    return text


def sanitize(value):
    if isinstance(value, dict):
        return {k: "[REDACTED]" if k.lower() in {"password", "access_token", "hint", "authorization", "x-api-key"}
                else sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    return redact_text(value) if isinstance(value, str) else value


@contextmanager
def server(label, variant, budget=None):
    folder = ROOT / "04-api-gateway" / variant
    python = Path(sys.executable) if variant == "develop" else GATEWAY_PYTHON
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "AGENT_API_KEY": API_KEY, "JWT_SECRET": JWT_SECRET,
           "ENVIRONMENT": "development", "PYTHONPATH": str(folder), "PYTHONUNBUFFERED": "1",
           "PYTHONIOENCODING": "utf-8"}
    if budget is None:
        args = [str(python), "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)]
    else:
        # Test-only injection into this isolated process. No sample source is edited.
        field, amount = budget
        bootstrap = (f"from app import app, cost_guard; import uvicorn; cost_guard.{field}={amount!r}; "
                     f"uvicorn.run(app, host='127.0.0.1', port={port})")
        args = [str(python), "-c", bootstrap]
    log_path = OUT / f"{label}-server.log"
    with log_path.open("wb") as log:
        process = subprocess.Popen(args, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(timeout=2, trust_env=False) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError(f"{label} exited during startup")
                    try:
                        if client.get(base + "/health").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError(f"{label} startup timeout")
            yield base
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
    log_path.write_text(redact_text(log_path.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")


def curl(label, base, method, path, expected, body=None, headers=None):
    args = [CURL, "-sS", "-i", "--noproxy", "127.0.0.1,localhost", "--max-time", "10", "-X", method, base + path]
    for key, value in (headers or {}).items():
        args += ["-H", f"{key}: {value}"]
    data = None
    if body is not None:
        args += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    result = subprocess.run(args, input=data, capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError(redact_text(result.stderr.decode("utf-8", errors="replace")))
    raw = result.stdout.decode("utf-8").replace("\r\n", "\n")
    head, _, raw_body = raw.partition("\n\n")
    status = int(head.splitlines()[0].split()[1])
    payload = json.loads(raw_body)
    response_headers = dict(line.split(": ", 1) for line in head.splitlines()[1:] if ": " in line)
    safe_payload = sanitize(payload)
    safe_body = raw_body.strip() if safe_payload == payload else json.dumps(safe_payload, ensure_ascii=False)
    safe_output = redact_text(head) + "\n\n" + safe_body + "\n"
    (OUT / f"{label}.txt").write_text(safe_output, encoding="utf-8")
    RESULTS["requests"].append({"label": label, "method": method, "url": base + path,
        "request_body": sanitize(body), "request_headers": sanitize(headers or {}), "status": status,
        "response_headers": sanitize(response_headers), "response": safe_payload})
    assert status == expected, f"{label}: expected {expected}, got {status}"
    return payload, response_headers


def login(base, label, username="student", password="demo123"):
    payload, _ = curl(label, base, "POST", "/auth/token", 200, {"username": username, "password": password})
    token = payload["access_token"]
    SECRET_VALUES.append(token)
    return {"Authorization": f"Bearer {token}"}


def main():
    body = {"question": "What is Docker?"}
    with server("api-key", "develop") as base:
        curl("api-key-missing-401", base, "POST", "/ask", 401, body)
        curl("api-key-wrong-403", base, "POST", "/ask", 403, body, {"X-API-Key": "invalid-key"})
        curl("api-key-valid-200", base, "POST", "/ask", 200, body, {"X-API-Key": API_KEY})
    with server("jwt", "production") as base:
        curl("jwt-missing-401", base, "POST", "/ask", 401, body)
        curl("jwt-invalid-403", base, "POST", "/ask", 403, body, {"Authorization": "Bearer invalid-token"})
        expired = jwt.encode({"sub": "student", "role": "user", "iat": int(time.time()) - 120,
                              "exp": int(time.time()) - 60}, JWT_SECRET, algorithm="HS256")
        SECRET_VALUES.append(expired)
        curl("jwt-expired-401", base, "POST", "/ask", 401, body, {"Authorization": f"Bearer {expired}"})
        curl("login-invalid-401", base, "POST", "/auth/token", 401, {"username": "student", "password": "invalid-password"})
        headers = login(base, "student-login-200")
        curl("student-admin-forbidden-403", base, "GET", "/admin/stats", 403, headers=headers)
        codes = []
        for index in range(1, 21):
            expected = 200 if index <= 10 else 429
            _, response_headers = curl(f"student-burst-{index:02d}-{expected}", base, "POST", "/ask", expected, body, headers)
            codes.append(expected)
            if expected == 429:
                assert int(response_headers["retry-after"]) >= 1
        usage, _ = curl("student-usage-200", base, "GET", "/me/usage", 200, headers=headers)
        assert usage["requests"] == 10
        RESULTS["rate_limit"] = {"window_seconds": 60, "requests": len(codes), "statuses": codes,
                                  "successful": codes.count(200), "limited": codes.count(429)}
        admin = login(base, "teacher-login-200", "teacher", "teach456")
        payload, _ = curl("teacher-ask-200", base, "POST", "/ask", 200, body, admin)
        assert payload["usage"]["requests_remaining"] == 99
        curl("teacher-stats-200", base, "GET", "/admin/stats", 200, headers=admin)
    for label, field, expected in (("user-budget", "daily_budget_usd", 402),
                                   ("global-budget", "global_daily_budget_usd", 503)):
        with server(label, "production", (field, 0.000001)) as base:
            headers = login(base, f"{label}-login-200")
            curl(f"{label}-first-200", base, "POST", "/ask", 200, body, headers)
            curl(f"{label}-exhausted-{expected}", base, "POST", "/ask", expected, body, headers)
    RESULTS["sample_source_modified"] = False
    RESULTS["budget_experiments"] = {"test_only_budget_usd": 0.000001, "per_user_status": 402, "global_status": 503}
    RESULTS["passed"] = True
    (OUT / "results.json").write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    output = "\n".join(f"{i:02d}: HTTP {code}" for i, code in enumerate(RESULTS["rate_limit"]["statuses"], 1)) + "\n"
    (OUT / "rate-limit-summary.txt").write_text(output, encoding="utf-8")
    # Check persisted evidence, including accidental fragments of login hints.
    for path in OUT.iterdir():
        text = path.read_text(encoding="utf-8")
        assert all(value not in text for value in SECRET_VALUES), f"Secret in {path.name}"
        assert "eyJ" not in text, f"JWT fragment in {path.name}"
    print(f'CP3 OK: {len(RESULTS["requests"])} HTTP checks; burst=10x200+10x429; budgets=402/503; secrets redacted')


if __name__ == "__main__":
    main()
