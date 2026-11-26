"""Check real exported histogram buckets and unknown-route label cardinality."""
import importlib.util
import json
from pathlib import Path

import httpx
from prometheus_client.parser import text_string_to_metric_families

spec = importlib.util.spec_from_file_location("cp7_runner", Path(__file__).with_name("run-cp7.py"))
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

with runner.server("v2", 8002, 0, "metrics-check"):
    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=20) as client:
        statuses = [client.post("/ask", json={"question": text}).status_code for text in ("a" * 20, "b" * 51)]
        assert all(status in (200, 503) for status in statuses)
        assert client.post("/ask", json={"question": ""}).status_code == 422
        for index in range(20):
            assert client.get("/unknown-" + str(index)).status_code == 404
        metrics = client.get("/metrics").text
    samples = [sample for family in text_string_to_metric_families(metrics) for sample in family.samples]

    def value(name, labels):
        return next(sample.value for sample in samples if sample.name == name and sample.labels == labels)

    assert value("agent_question_length_chars_count", {}) == 2
    assert value("agent_question_length_chars_sum", {}) == 71
    for bucket, expected in (("20.0", 1), ("50.0", 1), ("100.0", 2)):
        assert value("agent_question_length_chars_bucket", {"le": bucket}) == expected
    assert value("http_requests_total", {"method": "GET", "route": "unmatched", "status": "404"}) == 20
    assert "unknown-" not in metrics
    runner.OUT.joinpath("question-length-metrics.txt").write_text(metrics, encoding="utf8")
    runner.OUT.joinpath("metric-check.json").write_text(json.dumps({
        "passed": True, "lengths": [20, 51], "ask_statuses": statuses,
        "count": 2, "sum": 71, "unknown_routes_grouped": 20,
    }, indent=2), encoding="utf8")
print("Metrics checks passed: histogram count=2, sum=71; 20 unknown URLs share one route label")
