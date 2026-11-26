"""Verify the four public deployment checks without persisting credentials."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from dotenv import dotenv_values
import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not base.startswith("https://"):
        parser.error("Use the public HTTPS URL")
    key = dotenv_values(ROOT / "06-lab-complete/.env").get("AGENT_API_KEY")
    if not key:
        raise SystemExit("Prepare AGENT_API_KEY in the ignored Part 6 .env")
    out = ROOT / "reports/cp6"
    out.mkdir(parents=True, exist_ok=True)
    evidence = {"checked_at": datetime.now().astimezone().isoformat(), "base_url": base, "checks": []}
    with httpx.Client(base_url=base, timeout=60, follow_redirects=False) as client:
        for name, method, path, expected, authorized in (
            ("health", "GET", "/health", 200, False),
            ("ready", "GET", "/ready", 200, False),
            ("ask_without_key", "POST", "/ask", 401, False),
            ("ask_with_key", "POST", "/ask", 200, True),
        ):
            response = client.request(method, path,
                headers={"X-API-Key": key} if authorized else {},
                **({"json": {"question": "Hello"}} if method == "POST" else {}))
            safe_body = response.text.replace(key, "<redacted>")
            evidence["checks"].append({"name": name, "method": method, "path": path,
                "expected": expected, "status": response.status_code,
                "request_id": response.headers.get("x-request-id"),
                "body": safe_body, "passed": response.status_code == expected})
            print(f"{method} {path} ({name}): {response.status_code}")
    evidence["passed"] = all(check["passed"] for check in evidence["checks"])
    output = json.dumps(evidence, ensure_ascii=False, indent=2)
    assert key not in output
    (out / "public-http-results.json").write_text(output, encoding="utf8")
    lines = [f"Checked: {evidence['checked_at']}", f"URL: {base}"]
    for check in evidence["checks"]:
        lines.extend([f"{check['name']}: {check['method']} {check['path']} -> HTTP {check['status']}", check["body"], ""])
    (out / "public-http-results.txt").write_text("\n".join(lines), encoding="utf8")
    raise SystemExit(0 if evidence["passed"] else 1)


if __name__ == "__main__":
    main()
