# Deployment Information — CP6

## Public URL

https://day14-agent-production-e06a647b.up.railway.app

- Platform: Railway.
- Agent service: `day14-agent`; database service: `Redis`, cùng project/environment.
- Source: `06-lab-complete/`, build bằng Dockerfile Part 6.
- Người học thao tác Railway Dashboard, nhập variables và cung cấp URL;
  trợ lý AI kiểm tra HTTP từ workspace và viết tài liệu.
- Trạng thái: **CP6 hoàn thành: 4/4 phép thử public đạt, đủ ba ảnh triển khai**.

## Kết quả kiểm tra public

Ngày 26/11/2026 (GMT+7), script [verify-cp6.py](scripts/verify-cp6.py)
đã gửi HTTP thật tới URL trên. Ngày giờ và response nguyên văn nằm trong
[public-http-results.json](reports/cp6/public-http-results.json) và
[bản text](reports/cp6/public-http-results.txt). API key không ghi vào bằng chứng.

| Trường hợp | Kỳ vọng | Thực tế |
|---|---:|---:|
| GET /health | 200 | 200 |
| GET /ready | 200 | 200 |
| POST /ask không có API key | 401 | 401 |
| POST /ask có API key đúng | 200 | 200 |

`/ready` dùng Redis PING trong implementation Part 6, nên HTTP 200 xác nhận
ứng dụng kết nối được Redis tại thời điểm kiểm tra. Mock trả lời không tạo
chi phí LLM thật. Chưa đo SLA dài hạn, khôi phục dữ liệu hoặc benchmark cloud.

## Test Commands

Từ gốc repository trên PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/verify-cp6.py --url https://day14-agent-production-e06a647b.up.railway.app
```

Script đọc key từ file `06-lab-complete/.env` bị Git bỏ qua, không in key.
Để gọi health/readiness riêng:

```powershell
$base = "https://day14-agent-production-e06a647b.up.railway.app"
curl.exe -sS -o NUL -w "%{http_code}\n" "$base/health"
curl.exe -sS -o NUL -w "%{http_code}\n" "$base/ready"
```

## Environment Variables

Cấu hình đã hướng dẫn nhập vào service agent trong quá trình triển khai:

| Variable | Giá trị/cách cấp |
|---|---|
| PORT | 8000 |
| ENVIRONMENT | production |
| AGENT_API_KEY | Secret người học nhập trên Railway, cùng key local dùng kiểm tra; không công bố giá trị |
| REDIS_URL | Reference `${{Redis.REDIS_URL}}`, không dùng localhost |
| RATE_LIMIT_PER_MINUTE | 10 |
| DAILY_BUDGET_USD | 1.0 |
| REDIS_KEY_PREFIX | day14 |
| WEB_CONCURRENCY | 2 |
| LOG_LEVEL | INFO; thao tác Seal chỉ ẩn giá trị khỏi giao diện |

Các giá trị cấu hình trên phản ánh hướng dẫn triển khai và thao tác người học
đã báo hoàn tất. Bốn phép thử public xác nhận endpoint/auth/Redis; chúng không
đo lại quota, ngân sách hay số worker trên cloud.

## Railway Dashboard và config trong repository

Người học cung cấp ảnh Railway cho thấy `day14-agent` và `Redis` đều Online.
Ảnh Settings đồng thời hiển thị cảnh báo Config as Code đã deprecated cho service mới.
Vì vậy đã hướng dẫn bỏ đường dẫn config legacy trong Dashboard, giữ Root Directory
`/06-lab-complete`, đặt healthcheck `/health` trực tiếp và dùng Dockerfile tự nhận.
File `railway.toml` vẫn giữ trong repository theo yêu cầu bài lab và kết quả CP5;
không khẳng định file legacy này là cấu hình đã được Railway áp dụng.

Tham chiếu: [Railway Config as Code](https://docs.railway.com/config-as-code),
[Railway Dockerfiles](https://docs.railway.com/builds/dockerfiles).

## Screenshots — đã kiểm tra

- [x] [dashboard.png](screenshots/dashboard.png): agent và Redis đều Online, có Redis volume.
- [x] [running.png](screenshots/running.png): deployment ACTIVE / Deployment successful, có public domain.
- [x] [test.png](screenshots/test.png): người học chạy script tại đúng thư mục repo, đủ 200/200/401/200.

Người học đã lưu ba file ảnh vào repository; trợ lý AI đã mở từng ảnh và xác nhận
nội dung. Ảnh test còn hiển thị lỗi đường dẫn cũ ở phía trên, nhưng phần bên dưới
cho thấy đã sửa thư mục và cả bốn phép thử đều đạt. Không thấy API key/Redis password
trong ba ảnh. Ảnh là bằng chứng thực tế người học cung cấp, không dựng lại dashboard.
