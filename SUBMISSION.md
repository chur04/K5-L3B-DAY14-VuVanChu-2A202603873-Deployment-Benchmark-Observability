# Cách nộp bài — Day 14 (cá nhân)

> Mỗi học viên nộp **một** repo, **một** link trên LMS.
> Điểm: [RUBRIC.md](RUBRIC.md) · Luật: [RULES.md](RULES.md) · Lịch làm: [CHECKPOINTS.md](CHECKPOINTS.md).
> Nội dung từng file nộp (mẫu `MISSION_ANSWERS.md`, `DEPLOYMENT.md`, `BENCHMARK_REPORT.md`): [DAY14_DELIVERY_CHECKLIST.md](DAY14_DELIVERY_CHECKLIST.md).

## Tên repository

```text
K5-<L3A hoặc L3B>-DAY14-HoVaTen-MSSV-Deployment-Benchmark-Observability
```

Ví dụ: `K5-L3A-DAY14-NguyenVanA-2A2026xxxxx-Deployment-Benchmark-Observability`.
Họ tên viết liền, không dấu, viết hoa chữ cái đầu. Repo để **Public** để Lab Coach mở được.

### Tạo repo

1. Fork repo này về tài khoản GitHub cá nhân.
2. Vào **Settings → Repository name**, đổi tên theo mẫu trên.
3. Clone bản fork về máy và làm bài **trong bản fork**, không làm trên repo đề bài.

Làm Part 6 ngay trong `06-lab-complete/` của bản fork, không copy code ra thư mục khác: Lab Coach chạy `check_production_ready.py` và eval tại đúng các đường dẫn này. Cây thư mục `app/` ở gốc repo trong `DAY14_DELIVERY_CHECKLIST.md` mục 2 không áp dụng cho lớp K5.

## Cấu trúc phải nộp

```text
K5-L3A-DAY14-HoVaTen-MSSV-Deployment-Benchmark-Observability/
├── MISSION_ANSWERS.md          # Part 1–5 + output check_production_ready.py + AI log
├── DEPLOYMENT.md               # URL public, lệnh test, biến môi trường đã đặt
├── BENCHMARK_REPORT.md         # Part 7, copy từ BENCHMARK_REPORT_TEMPLATE.md rồi điền
├── reports/                    # Part 7 — JSON của load test và eval
│   ├── load_v2_c1.json … load_v2_c100.json
│   ├── load_v2_slow_0.json, load_v2_slow_0.03.json, load_v2_slow_0.1.json   # so sánh MOCK_SLOW_RATE
│   ├── eval_v1.json
│   ├── eval_v2.json
│   └── eval_v2_fixed.json
├── benchmark-results/          # Part 7 — CSV của Locust
│   ├── scale_1_stats.csv
│   └── scale_3_stats.csv
├── screenshots/
│   ├── dashboard.png  running.png  test.png             # Part 3 / 6 — deploy
│   └── grafana-dashboard.png  jaeger-slow-trace.png
│       jaeger-error-trace.png  prometheus-alert-firing.png   # Part 7
└── 06-lab-complete/            # Part 6 — code đã sửa hết TODO, PASS 12/12
```

`load_test.py`, `run_eval.py` (khi có `--out`) và Locust ghi file ở thư mục chạy lệnh. `BENCHMARK_REPORT.md` đã tạo ở đầu CP7, không copy lại template. Trước khi nộp, từ gốc repo copy JSON và CSV ra:

```bash
mkdir -p reports benchmark-results
cp -r 06-lab-complete/benchmark-observability/develop/reports/. reports/
cp -r 06-lab-complete/benchmark-observability/production/benchmark-results/. benchmark-results/
```

## Deadline

- **23h59 (GMT+7) ngày lab.** Lab Coach có thể thông báo deadline khác; thông báo của Lab Coach được ưu tiên.
- Nộp **link repo** trên LMS. Không nộp file zip. Commit cuối trước deadline là bản được chấm (xem [RULES.md](RULES.md)).

## Tự kiểm tra trước khi nộp

- [ ] Tên repo đúng mẫu, repo Public, mở link ở cửa sổ ẩn danh không bị 404.
- [x] Trong `06-lab-complete/`: `python check_production_ready.py` báo `PASS 12/12` (bản đầy đủ, có Docker); đã chạy lại ngày 26/11/2026, đạt 43/43 checks.
- [x] `MISSION_ANSWERS.md` trả lời đủ Part 1–5, có dán output script chấm và mục AI log.
- [x] `DEPLOYMENT.md` có URL chạy được: `/health` và `/ready` trả 200, `/ask` không có key trả 401, có key trả 200 (4 lệnh ở CP6); bằng chứng tại reports/cp6/.
- [ ] `BENCHMARK_REPORT.md` điền đủ; `reports/`, `benchmark-results/` và 7 ảnh trong `screenshots/` có mặt.
- [ ] Số trong `BENCHMARK_REPORT.md` khớp file JSON/CSV.
- [ ] Không có `.env` hay secret trong repo và lịch sử commit (`git log --all --oneline -- '*.env' '.env'` không in gì).
- [ ] Không có email, số điện thoại trong bài.

## Xác nhận đã rà soát CP1–CP5

**Ngày kiểm tra lại: 26/11/2026 (GMT+7).**

> Tôi xác nhận nội dung CP1–CP5 và các câu trả lời tương ứng trong
> `MISSION_ANSWERS.md` đã được rà soát kỹ với sự hỗ trợ của AI, đối chiếu với
> yêu cầu bài lab, source code và kết quả kiểm thử thực tế trên máy của tôi.
> Các số đo được dẫn từ file bằng chứng; những giới hạn của code mẫu được
> ghi rõ trong câu trả lời. Các lệnh kiểm thử trong lần rà soát này do trợ lý
> AI thực hiện theo yêu cầu của tôi; chi tiết được ghi trong AI log.

| Checkpoint | Nội dung đã kiểm tra lại | Kết quả và bằng chứng |
|---|---|---|
| CP1 — Part 1 | Các anti-pattern, cách gọi query/JSON, bảng develop/production, health/readiness và shutdown | Đúng kỳ vọng: develop 404/404/200/422; production 200/200/200/422 và SIGTERM exit 0. [HTTP results](reports/recheck-cp1-cp5-20261126-160912/cp1/http-results.json). |
| CP2 — Part 2 | Bốn câu trả lời Dockerfile, image size, multi-stage, non-root, sơ đồ stack và HTTP qua Nginx | Image giữ nguyên ID và size: develop 1154.312 MB, advanced 162.882 MB, giảm 85.889%; 2 replica healthy và HTTP 200. [Kết quả](reports/recheck-cp1-cp5-20261126-160912/cp2/results.json). |
| CP3 — Part 4 | API key, JWT, phân quyền, rate limit và cost guard | 39 phép thử HTTP đạt kỳ vọng; burst 10 × 200 + 10 × 429; ngân sách user/global chặn bằng 402/503. [Kết quả](reports/recheck-cp1-cp5-20261126-160912/cp3/results.json). |
| CP4 — Part 5 | Health/readiness, SIGTERM khi đang có request, 3 replica, session Redis và failover | Request đang chạy trả 200, exit 0; sau dừng 1 agent history vẫn đủ 12 message; Redis down cho health 200/ready 503 và phục hồi thành công. [Local](reports/recheck-cp1-cp5-20261126-160912/cp4-local/local-results.json), [stack](reports/recheck-cp1-cp5-20261126-160912/cp4-stack/stack-results.json). |
| CP5 — Part 6 | Bộ chấm đầy đủ có Docker, kiểm thử đồng thời và Compose thực tế | PASS 12/12, 43/43 checks; 6 integration tests đạt; Compose kiểm tra auth, non-root, PORT và Redis outage/recovery thành công. [Bộ chấm](reports/recheck-cp1-cp5-20261126-160912/cp5-readiness.txt), [tests](reports/recheck-cp1-cp5-20261126-160912/cp5-controls.txt), [Compose](reports/recheck-cp1-cp5-20261126-160912/cp5-compose/compose-results.json). |

- [x] Đối chiếu câu trả lời CP1–CP5 với CHECKPOINTS.md, RUBRIC.md và code thực tế.
- [x] Chạy lại đủ các kiểm tra CP1–CP5; [8 bước kiểm tra đều exit 0](reports/recheck-cp1-cp5-20261126-160912/summary.json).
- [x] Kiểm tra 74 liên kết của MISSION_ANSWERS.md tại thời điểm rà soát: không thiếu file.
- [x] SHA-256 script chấm và golden dataset không đổi; file .env Part 6 không được Git theo dõi; secret Part 6 không xuất hiện trong bằng chứng chạy lại. [Đối chiếu](reports/recheck-cp1-cp5-20261126-160912/document-audit.json).
- [x] Giữ các kết quả đo ban đầu; kết quả chạy lại lưu riêng để truy xuất được từng lần.

**Phạm vi xác nhận:** CP1–CP5 tương ứng Part 1, 2, 4, 5, 6 theo lộ trình K5.
Tại thời điểm xác nhận CP1–CP5, Part 3 thuộc CP6 chưa hoàn thành. Cập nhật sau đó:
agent Part 6 đã deploy Railway, URL public đạt đủ 200/200/401/200; Part 3 và
DEPLOYMENT.md đã bổ sung. **CP6 đã đủ ba file ảnh và hoàn thành; CP7–CP8 chưa
hoàn thành.** Các ô về báo cáo benchmark, đủ bảy ảnh và công khai repo vẫn chưa đánh dấu.

## Cập nhật CP6 — 26/11/2026

- URL: https://day14-agent-production-e06a647b.up.railway.app
- [x] Bốn phép thử public đạt: [bằng chứng](reports/cp6/public-http-results.json).
- [x] Có DEPLOYMENT.md và câu trả lời Part 3 (Railway/Render, pipeline Cloud Run).
- [x] Lưu [screenshots/dashboard.png](screenshots/dashboard.png).
- [x] Lưu [screenshots/running.png](screenshots/running.png).
- [x] Lưu [screenshots/test.png](screenshots/test.png).

Người học thao tác Railway Dashboard, cung cấp URL, tự chạy lại script public
và lưu ba ảnh. Trợ lý AI đã mở kiểm tra nội dung cả ba ảnh, kiểm tra HTTP và
cập nhật hồ sơ. **Xác nhận CP6 hoàn thành trong workspace**; chưa thay thế thao tác
commit/push và nộp LMS. CP7–CP8 vẫn chưa hoàn thành.

## Cập nhật CP7 — 26/11/2026

- [x] Histogram agent_question_length_chars và kiểm tra metric thực tế.
- [x] Bốn mức concurrency 1/10/50/100, mỗi lượt 300 request, lưu đủ JSON.
- [x] Ba mức slow rate 0/0.03/0.1 ở concurrency 20, mỗi lượt 300 request.
- [x] Eval v1, v2 baseline và v2 fixed; cuối cùng 23/23, không regression, gate PASS.
- [x] Giải thích dùng exit code/required CI check để chặn merge.
- [x] BENCHMARK_REPORT.md đã điền phần CP7 từ JSON thật; mười JSON có tại root reports.

Bằng chứng và lệnh trong [manifest](reports/cp7/run-manifest.json), kết quả cuối
tại [eval_v2_fixed.json](reports/eval_v2_fixed.json). Các FAIL hiệu năng được giữ
nguyên và phân tích, không phải điều kiện CP7 buộc mọi tải đều PASS SLO.
CP7 đã hoàn thành tại workspace; **CP8 và hồ sơ nộp cuối vẫn chưa hoàn thành**.
