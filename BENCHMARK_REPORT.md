# Benchmark & Observability Report — Day 14

> CP7 đã hoàn thành. Mục 4–5 thuộc CP8 chưa thực hiện; không điền số liệu giả.

**Họ tên:** Vu Van Chu
**Ngày chạy:** 26/11/2026

**Môi trường:** Ubuntu-24.04 trên WSL2/Windows; Python 3.12.3.
CPU: Intel(R) Core(TM) i5-10300H CPU @ 2.50GHz; 8 logical CPU nhìn thấy trong WSL.
Memory snapshot: `MemTotal:        3927700 kB; MemFree:           70452 kB; MemAvailable:    2550740 kB`.
Một process Uvicorn/agent; v1 port 8001, v2 port 8002. Load generator và server
cùng máy; các dịch vụ Docker local/observability vẫn đang chạy nền. Đây là phép đo
lab với 300 request mỗi lượt, không phải cam kết capacity/SLA hoặc benchmark Railway.

Metric độ dài câu hỏi của Exercise 7.1 được bổ sung sau khi thu các JSON load/eval;
các số đo dưới đây giữ nguyên theo lần chạy trước thay đổi instrumentation này.
Đã kiểm tra riêng histogram/bucket và cardinality qua HTTP trên code cuối;
xem [metric-check.json](reports/cp7/metric-check.json).

**Cấu hình:** mock-llm-small; MOCK_LATENCY_MS=120, MOCK_JITTER_MS=60,
MOCK_SLOW_MS=1500, MOCK_RETRIEVAL_MS=20, MOCK_ERROR_RATE=0.01.
Concurrency sweep dùng MOCK_SLOW_RATE=0.03. Ba lượt tail dùng 0/0.03/0.1,
cùng concurrency 20. Eval dùng mặc định slow 0.03/error 0.01, tối đa một retry.
Không đặt random seed: jitter, fault và câu hỏi load được lấy ngẫu nhiên.
[Manifest lệnh, thời gian và hash KB](reports/cp7/run-manifest.json).

## 1. SLO của agent

| SLI | SLO | Lý do chọn |
|---|---|---|
| p95 latency /ask | ≤ 500 ms | Giới hạn thời gian chờ của phần lớn request tương tác; theo threshold của load_test.py. |
| Error rate /ask | ≤ 2% | Cho phép mức fault 1% được cấu hình và một phần dao động mẫu; vẫn phát hiện suy giảm. |
| Accuracy golden dataset | 100% sau sửa KB | Yêu cầu CP7: 23/23 câu đạt rubric keyword, không regression. |

Ngưỡng latency/error dùng phép so sánh ≤ đúng implementation. Accuracy ở đây
là tỷ lệ câu có ≥60% keyword kỳ vọng, không phải mọi câu đều khớp 100% keyword
hay chứng minh chất lượng ngôn ngữ tổng quát. Bộ eval chỉ có 23 câu.

## 2. Benchmark hiệu năng (develop, load_test.py)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.86 | 190.0 | 274.9 | 1695.8 | 0.67% | PASS |
| 10 | 36.13 | 195.3 | 224.2 | 1698.5 | 2.00% | PASS |
| 50 | 87.6 | 255.7 | 444.7 | 1731.5 | 1.00% | PASS |
| 100 | 31.8 | 2633.8 | 5744.4 | 6008.9 | 1.67% | FAIL |

Concurrency tăng 100 lần nhưng RPS chỉ tăng **8.24 lần** trong đợt đo này.
Async I/O cho phép chồng các khoảng chờ mock, nhưng chi phí HTTP/client/event loop,
jitter và thời gian chờ khi tải tăng làm quan hệ không tuyến tính. Với 300 request
ở concurrency 100 chỉ có ít vòng hoàn tất; không suy ra capacity dài hạn hoặc
kết luận nút thắt CPU nếu chưa có profile. RPS đếm mọi response, kể cả lỗi.

Latency trong report chỉ tính request HTTP 200; error rate tính toàn bộ request.
Warm-up bị loại khỏi 300 request. Mọi phép đo ở bảng này dùng KB trước sửa.

- [load_v2_c1.json](reports/load_v2_c1.json): 300 request, status counts `{'200': 298, '503': 2}`, duration 77.73 s.
- [load_v2_c10.json](reports/load_v2_c10.json): 300 request, status counts `{'200': 294, '503': 6}`, duration 8.3 s.
- [load_v2_c50.json](reports/load_v2_c50.json): 300 request, status counts `{'200': 297, '503': 3}`, duration 3.42 s.
- [load_v2_c100.json](reports/load_v2_c100.json): 300 request, status counts `{'200': 295, '503': 5}`, duration 9.43 s.

### 2.2 Tail latency

| MOCK_SLOW_RATE | avg (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|
| 0 | 193.1 | 223.9 | 240.3 | 1.00% | PASS |
| 0.03 | 275.6 | 1659.1 | 1715.2 | 1.67% | FAIL |
| 0.1 | 803.9 | 2245.8 | 2578.2 | 1.00% | FAIL |

So với slow rate 0, ở 0.1: avg thay đổi +610.8 ms, p95 thay đổi +2021.9 ms, p99 thay đổi +2337.9 ms.
p99 quan sát phần đuôi nhỏ nhất; khi chỉ khoảng 3% request chậm, p95 có thể vẫn
thấp trong khi p99 tăng. Khi slow rate lên 10%, p95 cũng rơi vào nhóm chậm.
Average trộn phần lớn request nhanh với số ít request chậm nên dễ che giấu
trải nghiệm xấu. Mức nhạy thực tế được thể hiện trong bảng, có dao động lấy mẫu.

Ngay cả cấu hình slow rate 0.03 ở lượt này cũng có p95 1659.1 ms và FAIL;
xác suất cấu hình không bảo đảm tỷ lệ chậm đúng 3% trong mỗi mẫu hữu hạn.
Số đo còn bao gồm overhead/queuing của client và server cùng chạy trên WSL.

Nguồn: [slow 0](reports/load_v2_slow_0.json),
[slow 0.03](reports/load_v2_slow_0.03.json), [slow 0.1](reports/load_v2_slow_0.1.json).
Các FAIL SLO được giữ nguyên, không chạy lại để chọn số đẹp.

## 3. Benchmark chất lượng (develop, eval/run_eval.py)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 sau sửa KB |
|---|---|---|---|
| Accuracy | 1/23 (4.35%) | 21/23 (91.30%) | 23/23 (100.00%) |
| Avg tokens / câu | 57.1 | 108.7 | 119.7 |
| Tổng cost USD | 0.000405 | 0.000756 | 0.000842 |
| Cost / câu đúng USD | 0.00040455 | 3.599e-05 | 3.661e-05 |
| Latency p95 ms (mẫu nhỏ) | 195.0 | 300.4 | 1677.4 |
| HTTP errors sau retry | 0 | 0 | 0 |
| Quality gate | FAIL (accuracy ≥ 80%) | PASS (accuracy ≥ 80%) | PASS (accuracy ≥ 100%) |

**Các câu v2 sai ban đầu và cách sửa:**

| ID | Keyword thiếu trong baseline | Thay đổi |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm entry JWT/API key: token có chữ ký, hết hạn và đối chiếu với secret phía server. |
| scaling-03 | cpu, memory, custom metrics | Thêm entry HPA: CPU, memory và custom metrics, kèm yêu cầu target/metrics adapter. |

Chỉ thêm dữ liệu vào KNOWLEDGE_BASE trong develop/utils/mock_llm.py, giữ nguyên
retrieval/scorer và golden dataset; restart v2 trước eval cuối.
KB trước sửa được giữ tại [mock_llm-before.py](reports/cp7/mock_llm-before.py).
Nội dung bổ sung đối chiếu [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)
và [Kubernetes HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/).
Eval cuối không regression so với baseline v2: `[]`.

V2 thêm retrieval/context nên có thể tăng token và tổng cost mỗi câu, đổi lại
có nhiều câu đúng hơn. Cost/câu đúng chia tổng cost của mọi câu cho số câu đúng,
tính cả chi phí đã bỏ vào câu sai, nên phản ánh giá trị nhận được tốt hơn cost/câu.
Nếu không có câu đúng thì chỉ số này không xác định (n/a). Token và giá là mock,
không có hóa đơn LLM. 23 câu không đủ để so sánh latency; dùng load test ở mục 2.

Nguồn: [eval_v1](reports/eval_v1.json), [eval_v2](reports/eval_v2.json),
[eval_v2_fixed](reports/eval_v2_fixed.json); stdout quality gate tại
[eval_v2_fixed.txt](reports/cp7/eval_v2_fixed.txt).

### Quality gate trong CI — Exercise 7.3

CI cài requirements, khởi động v2, đợi /health trả 200 rồi chạy trong develop:

```bash
python eval/run_eval.py --url http://localhost:8002 --min-accuracy 1.0 \
  --baseline reports/eval_v2_fixed.json --out reports/eval_ci.json
```

Dùng bản eval_v2_fixed.json đã được review từ nhánh chính làm baseline tin cậy,
không tạo baseline từ chính candidate đang được chấm. Cấu hình required status
check cho job eval để chặn merge: exit 1 khi accuracy thiếu hoặc có regression,
exit 0 mới được thông qua. Không dùng continue-on-error hoặc shell bỏ qua exit code.
Trong CI có thể đặt MOCK_ERROR_RATE=0 và MOCK_SLOW_RATE=0 cho cả baseline/candidate
để tách lỗi kiến thức khỏi fault ngẫu nhiên; bộ benchmark đã nộp vẫn giữ fault mặc định.
Luôn lưu JSON/log làm artifact khi job thất bại, dọn process server khi kết thúc.

---
## 4. Observability stack (production)

**Chưa thực hiện CP8: bảng, ảnh, trace và thời gian alert dưới đây chưa có số đo.**

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 2 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. ...
  2. ...
  3. ...
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

...
