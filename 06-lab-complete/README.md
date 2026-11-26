# Part 6 — Final Project: Production-ready AI Agent

CP5 đã hoàn thành: **PASS 12/12 · 43/43 checks passed** trên WSL2 với Redis thật và Docker.
Output đầy đủ: [readiness-full.txt](../reports/cp5/readiness-full.txt).
Đây là kết quả kiểm tra local; CP6 sau đó đã deploy thật, đạt bốn phép thử public
và lưu đủ ba ảnh, xem [DEPLOYMENT.md](../DEPLOYMENT.md).

## Cài đặt và chạy

Từ thư mục `06-lab-complete/`, cài `requirements.txt` vào venv và chuẩn bị
`.env` từ `.env.example` nếu chưa có. Điền `AGENT_API_KEY` ngẫu nhiên của riêng bạn;
không commit `.env`. Máy hiện tại đã có file local này.

```powershell
docker compose -p k5-day14-final up -d --build --wait
curl.exe -i http://localhost:8000/health
curl.exe -i http://localhost:8000/ready
```

Gọi `POST /ask` với JSON `{"question":"What is deployment?"}`,
header `Content-Type: application/json` và `X-API-Key` bằng key trong file local.
Thiếu/sai key nhận 401. Muốn chạy ngoài Docker, bật Redis và chạy
`python -m uvicorn app.main:app --workers 2` từ thư mục Part 6.
Trên Windows dùng WSL2 để kiểm tra SIGTERM đúng chuẩn Linux.

Dừng stack bằng `docker compose -p k5-day14-final down`.
Redis Compose dùng AOF và named volume, không publish cổng ra host.
Chỉ thêm `-v` nếu muốn xóa dữ liệu lab của stack này.
Có thể đổi cổng bằng biến `PORT`; Docker healthcheck cũng đọc biến này.

## Cách triển khai các tiêu chí

- `config.py`: env ưu tiên hơn `.env`, kiểm tra giá trị port/quota/budget; không nhúng secret.
- `auth.py`: so sánh key bằng `hmac.compare_digest`; key rỗng không cấp quyền.
- `rate_limiter.py`: Lua atomic, sliding window 60 giây, thời gian lấy từ Redis;
  key credential được SHA-256 trước khi dùng làm tên Redis key. Vượt quota trả 429 và Retry-After.
- `cost_guard.py`: ngân sách **toàn dịch vụ theo ngày UTC**, dùng integer nanodollars.
  Reserve mức tối đa trước khi gọi mock, settle theo usage sau khi thành công,
  refund nếu mock thất bại. Lua bảo vệ ngân sách khi nhiều worker gọi đồng thời.
- `main.py`: endpoint sync chạy trong thread pool; JSON log dùng serializer,
  có request ID và thời gian xử lý, không ghi câu hỏi hay header credential.
  Redis lỗi chặn /ask bằng 503; /health vẫn 200 và /ready trả 503.
- Uvicorn quản lý SIGTERM, hoàn thành request trước khi cleanup Redis.
  Docker chạy 2 worker mặc định, non-root, multi-stage, timeout graceful 8 giây.
- Compose chờ Redis healthy; `railway.toml` và `render.yaml` đã có cấu hình triển khai.

Giới hạn: mock ước lượng token bằng số ký tự/4; chi phí chỉ là phép tính minh họa,
không có hóa đơn LLM thật. Khi thay provider cần dùng tokenizer/usage và enforce
output-token limit phù hợp mức reserve. Process chết sau reserve có thể giữ phần
reserve đến hết ngày, khiến quota bị tính dư theo hướng thận trọng. Redis cần
được vận hành có persistence và backup phù hợp nếu dùng ngoài phạm vi lab.

---

## Script chấm dựa vào những tiêu chí dưới đây

Script tự khởi động agent của bạn, gọi API thật, build và chạy Docker image. Để chấm được, agent phải tuân theo các quy ước sau:

| Hạng mục | Yêu cầu |
|----------|---------|
| Điểm vào | `app/main.py` có biến `app` (FastAPI), chạy được bằng `uvicorn app.main:app --workers 2` từ thư mục này |
| `GET /health` | Luôn trả **200** khi process còn chạy, kể cả khi Redis chưa kết nối được |
| `GET /ready` | **200** khi sẵn sàng; **503** khi Redis (`REDIS_URL`) không kết nối được |
| `POST /ask` | Body JSON `{"question": "..."}` (được phép có thêm `user_id`) → **200** |
| API key | Header `X-API-Key` phải trùng biến `AGENT_API_KEY`; thiếu hoặc sai → **401** |
| Rate limit | Tối đa `RATE_LIMIT_PER_MINUTE` request / 60 giây cho mỗi API key; vượt → **429** (nên có header `Retry-After`). State lưu trong **Redis**, vẫn còn sau khi restart agent |
| Cost guard | Tổng chi phí vượt `DAILY_BUDGET_USD` (hoặc `MONTHLY_BUDGET_USD`) → **402** |
| Biến môi trường | Đọc từ env: `AGENT_API_KEY`, `REDIS_URL`, `RATE_LIMIT_PER_MINUTE`, `DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD`, `PORT`, `ENVIRONMENT`. Liệt kê đủ trong `.env.example`. Script chạy với `ENVIRONMENT=staging` |
| Log | Mỗi dòng log của app là **1 JSON object hợp lệ** (log của uvicorn không tính) |
| Graceful shutdown | Nhận SIGTERM khi đang có request → request đó vẫn trả 200, process tự thoát với exit code 0. Trong Docker, `docker stop` phải xong trong < 10 giây |
| Docker image | Multi-stage, base slim, user non-root, có `HEALTHCHECK`, < 500 MB. `CMD` lắng nghe theo biến `PORT` (mặc định 8000), uvicorn là PID 1. Container khởi động được khi **không có** Redis |
| Compose | Một service build từ `Dockerfile` + một service dùng image `redis:*`; agent có `REDIS_URL` trỏ tới service Redis và `depends_on` nó |
| `.dockerignore` | Loại trừ `.env`, `__pycache__`, `venv` |
| Deploy config | `railway.toml` (builder `DOCKERFILE`, `healthcheckPath = "/health"`) **hoặc** `render.yaml` (`type: web`, `healthCheckPath: /health`, secret dùng `generateValue` / `sync: false`) |

---


## Kiểm tra lại

Chạy trong Part 6, bằng Python của WSL2:

```bash
python check_production_ready.py --redis-url redis://127.0.0.1:6379/0
python -m unittest discover -s tests -v
```

Bộ chấm đầy đủ cần Docker đang chạy. Không dùng `--skip-docker` hay
`--static-only` để kết luận PASS đầy đủ. Script chấm và golden dataset giữ nguyên.

Kiểm tra thêm từ root repo trên PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/verify-cp5.py
```

Script dùng project `k5-day14-final`, chọn cổng trống, kiểm tra stack thật và dừng
stack trong finally. Không chạy đồng thời với một stack khác cùng project name.
Bằng chứng nằm trong [reports/cp5](../reports/cp5/).

## CP6 — Deploy tiếp theo

Railway: đặt Root Directory của service là `06-lab-complete`, dùng Dockerfile tại
đó, tạo Redis và cấp `REDIS_URL` cùng secret `AGENT_API_KEY` qua platform variables.
Railway hiện đã deprecated config-as-code legacy cho service mới: không nhập
đường dẫn railway.toml vào Dashboard, đặt healthcheck /health trực tiếp trong Settings.
Giữ file TOML trong repo theo hợp đồng lab. Xem cập nhật thực tế ở
[DEPLOYMENT.md](../DEPLOYMENT.md) và [thông báo Railway](https://docs.railway.com/config-as-code).
Render: chọn Blueprint path `06-lab-complete/render.yaml` trong repo;
Blueprint đã chỉ rõ rootDir và Redis nội bộ. Không dùng Redis localhost trên cloud.

Sau deploy cần kiểm tra API thật và ghi `DEPLOYMENT.md`; cấu hình platform và
PASS local chưa thay thế bằng chứng public URL. Chưa tạo service cloud trong CP5;
sau đó CP6 đã deploy, đạt 4/4 phép thử và lưu đủ ảnh theo DEPLOYMENT.md.

## CP7–CP8 — Benchmark & Observability

Phần tiếp theo nằm tại [benchmark-observability/README.md](benchmark-observability/README.md).
Báo cáo theo [mẫu](benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md);
chỉ điền số liệu sau khi thực sự chạy benchmark.
