"""Fill the lab report's CP7 sections exclusively from measured JSON files."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "reports" / (name + ".json")).read_text(encoding="utf8"))


def main():
    target = ROOT / "BENCHMARK_REPORT.md"
    text = target.read_text(encoding="utf8")
    manifest = read("cp7/run-manifest")
    loads = [read("load_v2_c" + str(c)) for c in (1, 10, 50, 100)]
    tails = [read("load_v2_slow_" + s) for s in ("0", "0.03", "0.1")]
    evals = [read(name) for name in ("eval_v1", "eval_v2", "eval_v2_fixed")]
    assert evals[-1]["passed"] == 23 and evals[-1]["quality_gate"]["passed"]
    sections = text.split("## 4. Observability stack (production)", 1)
    assert len(sections) == 2
    lines = ["# Benchmark & Observability Report — Day 14", "",
        "> CP7 đã hoàn thành. Mục 4–5 thuộc CP8 chưa thực hiện; không điền số liệu giả.", "",
        "**Họ tên:** Vu Van Chu", "**Ngày chạy:** 26/11/2026", "",
        "**Môi trường:** Ubuntu-24.04 trên WSL2/Windows; Python " + manifest["python"].split()[0] + ".",
        f"CPU: {manifest['cpuinfo'].lstrip(': ')}; {manifest['cpu_count']} logical CPU nhìn thấy trong WSL.",
        "Memory snapshot: `" + "; ".join(manifest["meminfo"]) + "`.",
        "Một process Uvicorn/agent; v1 port 8001, v2 port 8002. Load generator và server",
        "cùng máy; các dịch vụ Docker local/observability vẫn đang chạy nền. Đây là phép đo",
        "lab với 300 request mỗi lượt, không phải cam kết capacity/SLA hoặc benchmark Railway.", "",
        "Metric độ dài câu hỏi của Exercise 7.1 được bổ sung sau khi thu các JSON load/eval;",
        "các số đo dưới đây giữ nguyên theo lần chạy trước thay đổi instrumentation này.",
        "Đã kiểm tra riêng histogram/bucket và cardinality qua HTTP trên code cuối;",
        "xem [metric-check.json](reports/cp7/metric-check.json).", "",
        "**Cấu hình:** mock-llm-small; MOCK_LATENCY_MS=120, MOCK_JITTER_MS=60,",
        "MOCK_SLOW_MS=1500, MOCK_RETRIEVAL_MS=20, MOCK_ERROR_RATE=0.01.",
        "Concurrency sweep dùng MOCK_SLOW_RATE=0.03. Ba lượt tail dùng 0/0.03/0.1,",
        "cùng concurrency 20. Eval dùng mặc định slow 0.03/error 0.01, tối đa một retry.",
        "Không đặt random seed: jitter, fault và câu hỏi load được lấy ngẫu nhiên.",
        "[Manifest lệnh, thời gian và hash KB](reports/cp7/run-manifest.json).", "",
        "## 1. SLO của agent", "",
        "| SLI | SLO | Lý do chọn |", "|---|---|---|",
        "| p95 latency /ask | ≤ 500 ms | Giới hạn thời gian chờ của phần lớn request tương tác; theo threshold của load_test.py. |",
        "| Error rate /ask | ≤ 2% | Cho phép mức fault 1% được cấu hình và một phần dao động mẫu; vẫn phát hiện suy giảm. |",
        "| Accuracy golden dataset | 100% sau sửa KB | Yêu cầu CP7: 23/23 câu đạt rubric keyword, không regression. |", "",
        "Ngưỡng latency/error dùng phép so sánh ≤ đúng implementation. Accuracy ở đây",
        "là tỷ lệ câu có ≥60% keyword kỳ vọng, không phải mọi câu đều khớp 100% keyword",
        "hay chứng minh chất lượng ngôn ngữ tổng quát. Bộ eval chỉ có 23 câu.", "",
        "## 2. Benchmark hiệu năng (develop, load_test.py)", "",
        "### 2.1 Concurrency vs latency (agent v2)", "",
        "| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |",
        "|---|---|---|---|---|---|---|"]
    for report in loads:
        lat = report["latency_ms"]
        gate = "PASS" if report["slo"]["passed"] else "FAIL"
        lines.append(f"| {report['concurrency']} | {report['rps']} | {lat['p50']} | {lat['p95']} | {lat['p99']} | {report['error_rate'] * 100:.2f}% | {gate} |")
    factor = loads[-1]["rps"] / loads[0]["rps"]
    lines += ["", f"Concurrency tăng 100 lần nhưng RPS chỉ tăng **{factor:.2f} lần** trong đợt đo này.",
        "Async I/O cho phép chồng các khoảng chờ mock, nhưng chi phí HTTP/client/event loop,",
        "jitter và thời gian chờ khi tải tăng làm quan hệ không tuyến tính. Với 300 request",
        "ở concurrency 100 chỉ có ít vòng hoàn tất; không suy ra capacity dài hạn hoặc",
        "kết luận nút thắt CPU nếu chưa có profile. RPS đếm mọi response, kể cả lỗi.", "",
        "Latency trong report chỉ tính request HTTP 200; error rate tính toàn bộ request.",
        "Warm-up bị loại khỏi 300 request. Mọi phép đo ở bảng này dùng KB trước sửa.", ""]
    for r in loads:
        lines.append(f"- [load_v2_c{r['concurrency']}.json](reports/load_v2_c{r['concurrency']}.json): {r['total_requests']} request, status counts `{r['status_codes']}`, duration {r['duration_s']} s.")
    lines += ["", "### 2.2 Tail latency", "",
        "| MOCK_SLOW_RATE | avg (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |",
        "|---|---|---|---|---|---|"]
    for slow, report in zip(("0", "0.03", "0.1"), tails):
        lat = report["latency_ms"]
        lines.append(f"| {slow} | {lat['avg']} | {lat['p95']} | {lat['p99']} | {report['error_rate'] * 100:.2f}% | {'PASS' if report['slo']['passed'] else 'FAIL'} |")
    changes = {p: tails[-1]["latency_ms"][p] - tails[0]["latency_ms"][p] for p in ("avg", "p95", "p99")}
    lines += ["", "So với slow rate 0, ở 0.1: " + ", ".join(f"{p} thay đổi {delta:+.1f} ms" for p, delta in changes.items()) + ".",
        "p99 quan sát phần đuôi nhỏ nhất; khi chỉ khoảng 3% request chậm, p95 có thể vẫn",
        "thấp trong khi p99 tăng. Khi slow rate lên 10%, p95 cũng rơi vào nhóm chậm.",
        "Average trộn phần lớn request nhanh với số ít request chậm nên dễ che giấu",
        "trải nghiệm xấu. Mức nhạy thực tế được thể hiện trong bảng, có dao động lấy mẫu.", "",
        "Ngay cả cấu hình slow rate 0.03 ở lượt này cũng có p95 1659.1 ms và FAIL;",
        "xác suất cấu hình không bảo đảm tỷ lệ chậm đúng 3% trong mỗi mẫu hữu hạn.",
        "Số đo còn bao gồm overhead/queuing của client và server cùng chạy trên WSL.", "",
        "Nguồn: [slow 0](reports/load_v2_slow_0.json),",
        "[slow 0.03](reports/load_v2_slow_0.03.json), [slow 0.1](reports/load_v2_slow_0.1.json).",
        "Các FAIL SLO được giữ nguyên, không chạy lại để chọn số đẹp.", "",
        "## 3. Benchmark chất lượng (develop, eval/run_eval.py)", "",
        "| Chỉ số | Agent v1 | Agent v2 | Agent v2 sau sửa KB |", "|---|---|---|---|"]
    rows = [
        ("Accuracy", [f"{r['passed']}/{r['total']} ({r['accuracy'] * 100:.2f}%)" for r in evals]),
        ("Avg tokens / câu", [str(r["avg_tokens"]) for r in evals]),
        ("Tổng cost USD", [str(r["total_cost_usd"]) for r in evals]),
        ("Cost / câu đúng USD", [str(r["cost_per_correct_usd"]) if r["cost_per_correct_usd"] is not None else "n/a" for r in evals]),
        ("Latency p95 ms (mẫu nhỏ)", [str(r["latency_ms"]["p95"]) for r in evals]),
        ("HTTP errors sau retry", [str(r["errors"]) for r in evals]),
        ("Quality gate", [("PASS" if r["quality_gate"]["passed"] else "FAIL") + f" (accuracy ≥ {r['quality_gate']['min_accuracy'] * 100:.0f}%)" for r in evals])]
    lines.extend("| " + name + " | " + " | ".join(values) + " |" for name, values in rows)
    lines += ["", "**Các câu v2 sai ban đầu và cách sửa:**", "",
        "| ID | Keyword thiếu trong baseline | Thay đổi |", "|---|---|---|"]
    fixes = {"security-02": "Thêm entry JWT/API key: token có chữ ký, hết hạn và đối chiếu với secret phía server.",
             "scaling-03": "Thêm entry HPA: CPU, memory và custom metrics, kèm yêu cầu target/metrics adapter."}
    for item in evals[1]["results"]:
        if not item["passed"]:
            lines.append(f"| {item['id']} | {', '.join(item.get('missing_keywords', []))} | {fixes.get(item['id'], 'Xem diff KB và report chi tiết.')} |")
    lines += ["", "Chỉ thêm dữ liệu vào KNOWLEDGE_BASE trong develop/utils/mock_llm.py, giữ nguyên",
        "retrieval/scorer và golden dataset; restart v2 trước eval cuối.",
        "KB trước sửa được giữ tại [mock_llm-before.py](reports/cp7/mock_llm-before.py).",
        "Nội dung bổ sung đối chiếu [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)",
        "và [Kubernetes HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/).",
        f"Eval cuối không regression so với baseline v2: `{evals[-1]['quality_gate']['regressions']}`.", "",
        "V2 thêm retrieval/context nên có thể tăng token và tổng cost mỗi câu, đổi lại",
        "có nhiều câu đúng hơn. Cost/câu đúng chia tổng cost của mọi câu cho số câu đúng,",
        "tính cả chi phí đã bỏ vào câu sai, nên phản ánh giá trị nhận được tốt hơn cost/câu.",
        "Nếu không có câu đúng thì chỉ số này không xác định (n/a). Token và giá là mock,",
        "không có hóa đơn LLM. 23 câu không đủ để so sánh latency; dùng load test ở mục 2.", "",
        "Nguồn: [eval_v1](reports/eval_v1.json), [eval_v2](reports/eval_v2.json),",
        "[eval_v2_fixed](reports/eval_v2_fixed.json); stdout quality gate tại",
        "[eval_v2_fixed.txt](reports/cp7/eval_v2_fixed.txt).", "",
        "### Quality gate trong CI — Exercise 7.3", "",
        "CI cài requirements, khởi động v2, đợi /health trả 200 rồi chạy trong develop:", "",
        "```bash",
        "python eval/run_eval.py --url http://localhost:8002 --min-accuracy 1.0 \\",
        "  --baseline reports/eval_v2_fixed.json --out reports/eval_ci.json",
        "```", "",
        "Dùng bản eval_v2_fixed.json đã được review từ nhánh chính làm baseline tin cậy,",
        "không tạo baseline từ chính candidate đang được chấm. Cấu hình required status",
        "check cho job eval để chặn merge: exit 1 khi accuracy thiếu hoặc có regression,",
        "exit 0 mới được thông qua. Không dùng continue-on-error hoặc shell bỏ qua exit code.",
        "Trong CI có thể đặt MOCK_ERROR_RATE=0 và MOCK_SLOW_RATE=0 cho cả baseline/candidate",
        "để tách lỗi kiến thức khỏi fault ngẫu nhiên; bộ benchmark đã nộp vẫn giữ fault mặc định.",
        "Luôn lưu JSON/log làm artifact khi job thất bại, dọn process server khi kết thúc.", "", "---", ""]
    # Keep the CP8 template sections so future work fills the established report.
    pending = "## 4. Observability stack (production)" + sections[1]
    pending = pending.replace("\n\n**Chưa thực hiện CP8: bảng, ảnh, trace và thời gian alert dưới đây chưa có số đo.**", "")
    pending = pending.replace("ít nhất 1 alert", "ít nhất 2 alert")
    pending = pending.replace("## 4. Observability stack (production)",
        "## 4. Observability stack (production)\n\n**Chưa thực hiện CP8: bảng, ảnh, trace và thời gian alert dưới đây chưa có số đo.**", 1)
    target.write_text("\n".join(lines) + pending, encoding="utf8")
    print("Updated CP7 report from measured JSON; CP8 remains pending")


if __name__ == "__main__":
    main()
