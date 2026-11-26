# Day 14 — Mission Answers

Tài liệu được hoàn thành theo từng checkpoint. Hiện đã hoàn thành **CP1 / Part 1**,
**CP2 / Part 2**, **CP3 / Part 4 — API Security**, **CP4 / Part 5 — Scaling & Reliability**
và **CP5 / Part 6 — PASS 12/12**. **CP6 / Part 3 đã hoàn thành: deploy Railway,
4/4 phép thử public đạt và đủ ba ảnh triển khai**. **CP7 đã hoàn thành: đủ bảy
load reports, ba eval reports, quality gate 23/23 và metric độ dài câu hỏi**.
CP8 chưa hoàn thành.

## Part 1 — Localhost vs Production (CP1)

### Exercise 1.1 — Các anti-pattern trong bản develop

| # | Vị trí | Vấn đề | Vì sao cần sửa khi triển khai thực tế? |
|---|---|---|---|
| 1 | [app.py:17](01-localhost-vs-production/develop/app.py#L17) | API key viết trực tiếp trong code | Key thật có thể lộ qua Git và lịch sử commit; cần cấp qua biến môi trường hoặc secret manager. Key trong ví dụ này là key giả. |
| 2 | [app.py:18](01-localhost-vs-production/develop/app.py#L18) | Chuỗi kết nối DB chứa tài khoản, mật khẩu và địa chỉ `localhost` cố định | Dễ lộ thông tin, khó đổi giữa môi trường; `localhost` trong container là chính container đó. Biến này hiện chưa được dùng để kết nối DB. |
| 3 | [app.py:34](01-localhost-vs-production/develop/app.py#L34) | In API key vào log | Người có quyền đọc log có thể lấy secret. Log kiểm tra đã che key mẫu bằng `[REDACTED_DEMO_KEY]`. |
| 4 | [app.py:33–38](01-localhost-vs-production/develop/app.py#L33) | Dùng `print`, ghi nguyên câu hỏi và câu trả lời | Thiếu mức độ log, thời gian và request ID; có nguy cơ lưu dữ liệu nhạy cảm của người dùng. |
| 5 | [app.py:51](01-localhost-vs-production/develop/app.py#L51) | Bind `host="localhost"` | Chỉ lắng nghe loopback; cần `0.0.0.0` trong container để nhận traffic được chuyển vào từ bên ngoài. |
| 6 | [app.py:52](01-localhost-vs-production/develop/app.py#L52) | Cố định `port=8000` | Không sử dụng biến `PORT` do nền tảng cloud cấp. |
| 7 | [app.py:53](01-localhost-vs-production/develop/app.py#L53) | Luôn bật `reload=True` | Cơ chế theo dõi và nạp lại code dành cho phát triển, không phù hợp để vận hành production. |
| 8 | Các route trong `develop/app.py` | Thiếu `/health` và `/ready` | Nền tảng không có endpoint riêng để phân biệt process sống với instance sẵn sàng nhận traffic. Kiểm tra thực tế cả hai route trả `404`. |
| 9 | Vòng đời ứng dụng | Không có lifespan để khởi tạo và dọn tài nguyên | Khi có DB/Redis/model thực tế, cần đóng kết nối và dọn tài nguyên sau khi xử lý request đang chạy. Uvicorn vẫn có cơ chế shutdown mặc định; thiếu lifespan không có nghĩa mọi request đều bị cắt ngang. |

`DEBUG=True` và `MAX_TOKENS=500` còn được khai báo cố định nhưng chưa được sử dụng
trong luồng xử lý hiện tại. Việc bind host, port và bật reload được quyết định trực
tiếp ở lời gọi `uvicorn.run`, không phụ thuộc biến `DEBUG` này.

### Exercise 1.2 — Chạy và gọi agent develop

Lệnh đã dùng trong PowerShell từ thư mục gốc repo, không cần kích hoạt script venv:

```powershell
cd 01-localhost-vs-production\develop
..\..\.venv\Scripts\python.exe app.py
```

Trong terminal thứ hai:

```powershell
curl.exe -i -X POST "http://localhost:8000/ask?question=Hello"
```

Output do người học cung cấp trong phiên làm bài:

```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:06:28 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

Nội dung trả lời là mock, không phải bằng chứng đã deploy cloud. Bản develop nhận
`question` qua query; gửi JSON tới `/ask` không đáp ứng tham số query nên trả `422`.

Log kiểm tra riêng tại [develop.log](reports/cp1/develop.log) xác nhận chương trình
in dòng `[DEBUG] Using key: ...`; giá trị đã được che trong file bằng chứng.

### Exercise 1.3 — So sánh develop và production

| Đặc điểm | Develop | Production mẫu | Ý nghĩa và giới hạn |
|---|---|---|---|
| Cấu hình | Key, URL DB, host, port và reload viết cố định | [config.py](01-localhost-vs-production/production/config.py) đọc bằng `os.getenv` | Cùng code có thể nhận cấu hình khác nhau theo môi trường. |
| Host/port | `localhost:8000` | `settings.host`, `settings.port`; mặc định `0.0.0.0:8000` | Phù hợp nhận traffic vào container và dùng port do platform cấp. |
| Health | Không có `/health`, thực tế `404` | `/health` thực tế `200` | Liveness kiểm tra process có đáp ứng. Cơ chế restart còn phụ thuộc cấu hình orchestrator. |
| Readiness | Không có `/ready`, thực tế `404` | `/ready` thực tế `200` sau startup | Chỉ phản ánh cờ `is_ready` trong mẫu, chưa kiểm tra Redis/DB thực tế. |
| Logging | `print`, có in key và nội dung người dùng | Có ý định dùng `logging` và JSON, chỉ ghi độ dài câu hỏi/câu trả lời | Mẫu đã bỏ việc ghi secret ở request handler, nhưng logging vẫn có lỗi cấu hình; xem nhận xét bên dưới. |
| Shutdown | Không có cleanup riêng | Có lifespan, đặt `is_ready=False` và chạy cleanup sau `yield` | Khi chạy kiểm tra production bằng `python app.py` trong WSL và gửi SIGTERM, process thoát mã `0`. Chưa kiểm tra request đang chạy trong CP1. |
| Nhận câu hỏi | Query `?question=Hello` | JSON `{"question":"Hello"}` | Hai phiên bản có cách gọi API khác nhau. |
| Input thiếu | Thiếu query → `422` do FastAPI | JSON `{}` → `422` với thông báo `question field is required` | Cần báo lỗi rõ ràng cho client. Validation mẫu production chưa đầy đủ cho mọi kiểu JSON. |
| Reload | Luôn bật | Theo `settings.debug`, mặc định tắt | Chỉ dùng reload khi phát triển. |

**Quan sát logging:** khi thiếu `OPENAI_API_KEY`, `Settings.validate()` gọi
`logging.warning` ngay lúc import `config.py`. Việc này tạo handler cho root logger
trước `logging.basicConfig` trong `app.py`; lần cấu hình sau không thay thế handler
đã có, nên các log INFO của app không xuất hiện trong lần chạy đã lưu. Ngoài ra,
ghép `%(message)s` vào chuỗi JSON mà không escape không đảm bảo mọi dòng là JSON
hợp lệ. Vì vậy không khẳng định bản mẫu đã đạt structured logging đúng chuẩn.
Part 6 cần dùng formatter tạo JSON bằng `json.dumps` và cấu hình handler rõ ràng.

**Health và shutdown quan trọng vì:** liveness giúp nền tảng phát hiện process
không đáp ứng; readiness giúp ngừng chuyển traffic đến instance chưa sẵn sàng.
Graceful shutdown ngừng nhận kết nối mới, chờ request đang xử lý rồi dọn tài nguyên,
giảm lỗi cho người dùng khi deploy hoặc scale down.

### Bằng chứng chạy kiểm tra bổ sung

Chạy ngày **26/11/2026**, lúc **15:11:55 GMT+7**, trong Ubuntu WSL2, Python 3.12.3.

| Phiên bản | Phép thử | Kết quả thực tế |
|---|---|---|
| Develop | `GET /health` | `404` |
| Develop | `GET /ready` | `404` |
| Develop | `POST /ask?question=Hello` | `200`, có `answer` |
| Develop | `POST /ask` với JSON chứa `question` | `422`, thiếu query `question` |
| Production | `GET /health` | `200`, `status=ok` |
| Production | `GET /ready` | `200`, `ready=true` |
| Production | `POST /ask` với JSON chứa `question` | `200`, có `question`, `answer`, `model` |
| Production | `POST /ask` với JSON `{}` | `422` |
| Production | SIGTERM sau khi các request hoàn tất | Exit code `0`, log ghi application shutdown complete |

- Dữ liệu đầy đủ: [http-results.json](reports/cp1/http-results.json).
- Log: [develop.log](reports/cp1/develop.log), [production.log](reports/cp1/production.log).
- Script tái hiện: [verify-cp1.py](scripts/verify-cp1.py).
- Lệnh chạy lại trong WSL, từ gốc repo: `~/.venvs/day14/bin/python scripts/verify-cp1.py`.
- Script dùng port trống riêng để giữ server người học đang chạy ở cổng 8000.
  Develop được khởi động bằng `uvicorn app:app`; production chạy `python app.py`
  với `HOST`, `PORT`, `DEBUG` truyền qua environment.

## Part 2 — Docker (CP2)

### Exercise 2.1 — Bốn câu hỏi về Dockerfile

1. **Base image:** bản develop dùng `FROM python:3.11`, là image cung cấp Python
   3.11 và hệ điều hành/thư viện nền. Bản production dùng `python:3.11-slim` cho cả
   builder và runtime. Đây là nội dung thực tế trong Dockerfile; dòng đáp án mẫu
   `python:3.11-slim` trong instructor guide không mô tả base của bản develop.
2. **Working directory:** `WORKDIR /app` đặt thư mục làm việc cho các lệnh tiếp theo
   trong image và cho process lúc chạy container. Ví dụ `COPY ... .` chép tới `/app`.
3. **Vì sao COPY requirements trước source:** Docker có thể tái sử dụng layer cài
   dependencies khi chỉ sửa source mà requirements và các bước trước đó không đổi.
   Nếu copy toàn bộ source trước `pip install`, thay source sẽ làm mất cache từ
   bước COPY đó và buộc cài dependencies lại. `--no-cache-dir` chỉ tắt cache tải
   package của pip, không tắt Docker build cache.
4. **CMD và ENTRYPOINT:** `CMD` cung cấp lệnh hoặc tham số mặc định, có thể thay
   bằng phần command của `docker run IMAGE ...`. `ENTRYPOINT` chọn chương trình
   chính; khi dùng exec form, command của `docker run` thường trở thành tham số cho
   chương trình đó. ENTRYPOINT vẫn đổi được bằng `docker run --entrypoint ...`.
   Với develop, `CMD ["python", "app.py"]` chạy server; `docker run --rm
   my-agent:develop python --version` thay lệnh mặc định bằng lệnh xem phiên bản.

Source: [Dockerfile develop](02-docker/develop/Dockerfile),
[Dockerfile production](02-docker/production/Dockerfile).

### Exercise 2.2 — Build và chạy container develop

Các lệnh build chạy từ **gốc repo**, vì đường dẫn COPY trong Dockerfile tính từ
build context là dấu `.` cuối lệnh:

```powershell
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images my-agent
```

Để tự gọi develop trên port riêng, giữ server CP1 ở cổng 8000:

```powershell
docker run -d --name cp2-develop-manual -p 127.0.0.1:18002:8000 my-agent:develop
curl.exe -i http://localhost:18002/health
curl.exe -i -X POST "http://localhost:18002/ask?question=What%20is%20Docker?"
docker rm -f cp2-develop-manual
```

Bản develop nhận query `question`; bản production nhận JSON. Không dùng lệnh gửi
JSON của CODE_LAB cho develop vì route mẫu sẽ trả `422`.

### Exercise 2.3 — Multi-stage và kích thước image

- **Builder:** bắt đầu bằng `python:3.11-slim`, cài `gcc`, `libpq-dev` và cài
  requirements vào `/root/.local` bằng `pip install --user`.
- **Runtime:** bắt đầu từ một base slim mới, chỉ chép thư viện đã cài và code cần
  chạy; dùng user `appuser`, có HEALTHCHECK, chạy hai worker Uvicorn.
- Các gói compiler và header cài ở builder không được chép vào runtime. Base slim
  cũng nhỏ hơn base Python đầy đủ của develop. Đây là hai yếu tố khác nhau cùng
  góp phần giảm size; phép so sánh này không cô lập riêng tác động của multi-stage.
- Không kết luận runtime "không có pip": image Python chính thức vẫn có thể chứa
  pip. Script kiểm tra ghi lại đường dẫn `gcc`, `pip` và `uvicorn` trong runtime.
- Image size là dung lượng image logic, không phải dung lượng tải nén hoặc tổng
  dung lượng Docker chiếm trên đĩa; các image có thể dùng chung layer.

**Kết quả đo thực tế ngày 26/11/2026, bắt đầu kiểm tra lúc 15:23:14 GMT+7:**

| Image | `docker images` hiển thị | Size chính xác (byte) | MB thập phân |
|---|---|---:|---:|
| `my-agent:develop` | `1.15GB` | 1154311927 | 1154.312 |
| `my-agent:advanced` | `163MB` | 162882434 | 162.882 |

Quy ước: `1 MB = 1.000.000 byte`. Công thức mức giảm:

```text
(1154311927 - 162882434) / 1154311927 × 100 = 85,889%
```

Production nhỏ hơn **85,889%**, đạt yêu cầu dưới 500 MB. Runtime thực tế chạy
`uid=999(appuser)`, không tìm thấy `gcc`, nhưng vẫn có `pip` tại
`/usr/local/bin/pip`. Dữ liệu này xác nhận compiler không nằm trong runtime.

Đối chiếu [docker-images.txt](reports/cp2/docker-images.txt) và
[results.json](reports/cp2/results.json); kết quả build được lưu trong
[build-develop.log](reports/cp2/build-develop.log) và
[build-production.log](reports/cp2/build-production.log).

### Exercise 2.4 — Stack Compose và sơ đồ

```mermaid
flowchart LR
    C[Client] -->|HTTP host port 80| N[Nginx port 80]
    N -->|HTTP round robin| A1[Agent replica 1 port 8000]
    N -->|HTTP round robin| A2[Agent replica 2 port 8000]
    A1 -. REDIS_URL .-> R[Redis port 6379]
    A2 -. REDIS_URL .-> R
    A1 -. QDRANT_URL .-> Q[Qdrant port 6333]
    A2 -. QDRANT_URL .-> Q
    R --- RV[redis_data volume]
    Q --- QV[qdrant_data volume]
```

Mũi tên nét liền là đường HTTP thực tế. Nét đứt là cấu hình kết nối dự kiến:
`production/main.py` hiện gọi mock LLM, chưa dùng Redis hay Qdrant trong request.
Không khẳng định request đã thực hiện cache hay vector search.

Các service giao tiếp qua network bridge `internal`; Docker DNS phân giải tên
`agent`, `redis`, `qdrant`. Nginx nhận HTTP từ host và proxy tới `agent:8000`.
`depends_on` chờ Redis và Qdrant healthy trước khi khởi động agent; Redis và Qdrant
có named volume. Tên network `internal` ở đây không đồng nghĩa bật thuộc tính
Compose `internal: true`.

Lệnh tái hiện từ gốc repo:

```powershell
docker compose -p k5-day14-docker -f 02-docker/production/docker-compose.yml up -d --build --scale agent=2 --wait
docker compose -p k5-day14-docker -f 02-docker/production/docker-compose.yml ps
curl.exe -i http://localhost/health
curl.exe -i http://localhost/ready
Invoke-RestMethod -Method Post -Uri http://localhost/ask -ContentType 'application/json' -Body '{"question":"Explain microservices"}'
docker compose -p k5-day14-docker -f 02-docker/production/docker-compose.yml down
```

File `.env.local` rỗng đã được chuẩn bị tại `02-docker/production/` theo README;
file này được Git bỏ qua. Mọi lệnh quản lý stack dùng cùng project name để không
lẫn với stack Part 5 hoặc Part 7. Cờ `--scale agent=2` là cấu hình chạy kiểm tra;
Compose mẫu không tự khai báo hai replicas chỉ bằng comment trong file.

**Giới hạn cần hiểu:**

- Nginx giới hạn 10 request/giây theo IP với burst 20; đây là giới hạn của proxy,
  chưa phải rate limit theo API key của bài Security.
- Nginx mẫu chỉ `listen 80`; publish cổng 443 trong Compose không tự tạo HTTPS.
- Docker HEALTHCHECK đánh dấu tình trạng healthy/unhealthy; riêng
  `restart: unless-stopped` không tự restart chỉ vì trạng thái unhealthy.
- `/ready` của agent mẫu kiểm tra cờ trong RAM, chưa kiểm tra trực tiếp Redis/Qdrant.

**Kết quả chạy container và Compose thực tế:**

| Phép thử | Kết quả |
|---|---|
| Develop container: `GET /health` | `200`, `container=true` |
| Develop container: `POST /ask?question=What%20is%20Docker?` | `200`, có câu trả lời về container |
| Advanced container: `GET /health`, `GET /ready` | Cả hai `200` |
| Advanced container: `POST /ask` với JSON | `200`, có câu trả lời |
| Compose: agent replica 1 và 2 | Cả hai `running`, `healthy` |
| Compose: Redis và Qdrant | Cả hai `running`, `healthy` |
| Compose: Nginx | `running`; service không khai báo Docker HEALTHCHECK |
| `nginx -t` | Syntax OK, configuration test successful |
| Qua Nginx cổng 80: `GET /health`, `GET /ready` | Cả hai `200`, header `server: nginx` |
| Qua Nginx cổng 80: `POST /ask` với câu hỏi `Explain microservices` | `200`, có `answer` từ mock |
| Redis `redis-cli ping` trong stack | `PONG` |

Nginx trả body mock thực tế:

```json
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Đây là bằng chứng route hoạt động, không phải đánh giá độ chính xác kiến thức.
Kiểm tra chất lượng câu trả lời thuộc Part 7.

File bằng chứng:

- [HTTP và response headers](reports/cp2/http-tests.txt).
- [Trạng thái 5 container thuộc 4 service](reports/cp2/compose-ps.txt).
- [Kiểm tra cấu hình Nginx](reports/cp2/nginx-config-test.txt).
- [Log stack](reports/cp2/compose.log), [lệnh khởi động](reports/cp2/compose-up.txt).
- [Kết quả dừng stack](reports/cp2/compose-down.txt).
- [Script kiểm tra](scripts/verify-cp2.py): chạy từ gốc repo bằng
  `.\.venv\Scripts\python.exe scripts/verify-cp2.py` sau khi build hai image.

Đã dừng và xóa container của riêng đợt kiểm tra CP2 bằng `docker compose down`;
không thêm `-v`, nên named volume được giữ lại. Hai image vẫn có trong Docker để
chạy lại. Cả hai Dockerfile mẫu và source app Part 2 được giữ nguyên.

## Part 3 — Cloud Deployment (CP6)

### Nền tảng chính và kết quả thực tế

Đã triển khai agent **Part 6** lên Railway, có Redis cùng project/environment.
Người học tự thao tác Dashboard theo hướng dẫn, xác nhận cả hai service Online
bằng ảnh trong chat và cung cấp URL public:

**https://day14-agent-production-e06a647b.up.railway.app**

Ngày 26/11/2026, trợ lý AI gọi HTTP thật bằng script đọc key từ .env local:

| Phép thử | HTTP thực tế |
|---|---:|
| GET /health | 200 |
| GET /ready | 200 |
| POST /ask không có API key | 401 |
| POST /ask có API key đúng | 200 |

`/ready` của Part 6 kiểm tra Redis thật; kết quả 200 xác nhận kết nối tại thời điểm
đo. Bằng chứng: [public-http-results.json](reports/cp6/public-http-results.json),
[output text](reports/cp6/public-http-results.txt). Cấu hình và cách chạy lại tại
[DEPLOYMENT.md](DEPLOYMENT.md).

### So sánh railway.toml và render.yaml — Exercise 3.1/3.2

| Nội dung | railway.toml trong bài | render.yaml trong bài |
|---|---|---|
| Phạm vi | Cấu hình build/deploy một agent service; Redis tạo riêng trong project | Blueprint khai báo cả web service và Redis keyvalue |
| Build | builder DOCKERFILE, dockerfilePath Dockerfile; Root Directory đặt riêng trên Dashboard | runtime docker, rootDir 06-lab-complete, dockerContext và dockerfilePath trong YAML |
| Health | healthcheckPath /health, timeout 60 giây | healthCheckPath /health |
| Secret | Cấp AGENT_API_KEY qua Variables, file TOML không ghi secret | generateValue cho AGENT_API_KEY |
| Redis | Reference variable từ service Redis trên Dashboard | fromService lấy connectionString của day14-redis |
| Cấu hình vận hành | Có restart policy ON_FAILURE, tối đa 3 retry trong file legacy | Có plan free và envVars cho môi trường, quota, budget, worker |

**Khác biệt khi triển khai hiện tại:** ảnh Railway của người học và tài liệu
[Config as Code](https://docs.railway.com/config-as-code) xác nhận service mới không
được opt-in railway.toml/railway.json legacy. Đã chuyển hướng dẫn sang cấu hình
Dashboard trực tiếp, dùng Dockerfile của Part 6; giữ file TOML để đáp ứng hợp đồng
bài lab. Không khẳng định Railway đã áp dụng TOML chỉ vì file tồn tại.
Render chỉ được so sánh cấu hình; chưa deploy thêm lên Render.

### Pipeline Cloud Run — Exercise 3.3 (đọc cấu hình, không deploy GCP)

1. cloudbuild.yaml cài requirements và chạy pytest; shell mẫu chưa có set -e và còn echo sau pytest, nên chưa bảo đảm lỗi test sẽ chặn pipeline.
2. Bước build chờ test, tạo Docker image gắn hai tag COMMIT_SHA và latest.
3. Bước push chờ build và đẩy các tag lên gcr.io/$PROJECT_ID/ai-agent.
4. Bước deploy chờ push, gọi gcloud run deploy tại asia-southeast1, cấp tài nguyên, env và secret; trigger push main cần cấu hình trên Cloud Build, comment không tự tạo trigger.
5. service.yaml là manifest triển khai riêng bằng gcloud run services replace, chứa image, scaling, resource, env/secret và probes; pipeline trên không tự apply file này.

Source: [cloudbuild.yaml](03-cloud-deployment/production-cloud-run/cloudbuild.yaml),
[service.yaml](03-cloud-deployment/production-cloud-run/service.yaml).
Chưa chạy pipeline hay deploy GCP; nội dung trên là phân tích source.

### Hồ sơ hoàn thành CP6

Đã có DEPLOYMENT.md, kết quả HTTP thật, phần trả lời Part 3 và ba file ảnh người học
lưu vào repository. AI đã mở từng ảnh để kiểm tra:

- [dashboard.png](screenshots/dashboard.png): agent và Redis Online.
- [running.png](screenshots/running.png): deployment ACTIVE, Deployment successful và public domain.
- [test.png](screenshots/test.png): người học đã chạy lại script tại đúng thư mục, đủ 200/200/401/200.

CP6 hoàn thành trong workspace. CP7–CP8 và checklist nộp cuối vẫn chưa hoàn thành.

## Part 4 — API Security (CP3)

Theo lộ trình K5 trong [CHECKPOINTS.md](CHECKPOINTS.md), CP3 chạy các ví dụ Part 4
và trả lời, không viết lại toàn bộ code mẫu. Part 3 — Cloud Deployment được làm ở
CP6, sau khi hoàn thành agent Part 6.

### Exercise 4.1 — API key authentication

`verify_api_key` trong [develop/app.py:39](04-api-gateway/develop/app.py#L39) đọc
header `X-API-Key` qua `APIKeyHeader(auto_error=False)`, sau đó so sánh với biến
`API_KEY` lấy từ `AGENT_API_KEY` khi import module. Endpoint `/ask` yêu cầu dependency
này, còn `/health` công khai để nền tảng kiểm tra process.

| Trường hợp chạy thật | HTTP |
|---|---:|
| Thiếu `X-API-Key` | 401 |
| API key sai | 403 |
| API key đúng, body JSON hợp lệ | 200 |

Không ghi rằng mọi lỗi xác thực đều trả `401`: code mẫu Part 4 chủ động trả `403`
khi key sai. Hợp đồng Part 6 yêu cầu thiếu/sai key đều `401` là yêu cầu khác.

**Rotate key:** tạo key mới, cập nhật `AGENT_API_KEY` trong cấu hình môi trường,
restart/redeploy tất cả worker vì key được đọc khi import, cập nhật client và thu
hồi key cũ. Ví dụ này chỉ chấp nhận một key tại một thời điểm; muốn chuyển đổi
không gián đoạn cần thiết kế giai đoạn chấp nhận cả key cũ/mới và thời hạn thu hồi.
Không lưu key thật vào Git, response hoặc log. Khi nghi lộ key, cần thu hồi ngay
và kiểm tra lịch sử sử dụng; xóa dòng key khỏi commit mới không thu hồi key đã lộ.

**Giới hạn của mẫu:** có fallback key công khai và `python app.py` in key ra terminal.
Đợt kiểm tra dùng key ngẫu nhiên qua environment và khởi động bằng Uvicorn CLI,
không chạy đoạn in key trong `__main__`.

### Exercise 4.2 — JWT và phân quyền

Luồng thực tế trong [auth.py](04-api-gateway/production/auth.py):

1. `POST /auth/token` với tài khoản demo `student` / `demo123`.
2. Server kiểm tra thông tin đăng nhập và ký token bằng `JWT_SECRET`, thuật toán
   `HS256`. Payload có `sub`, `role`, `iat`, `exp`; token có thời hạn 60 phút.
3. Client gửi `Authorization: Bearer <token>` cho `POST /ask`.
4. `verify_token` xác minh chữ ký và thời hạn, lấy username/role cho endpoint.

Đường dẫn đúng là `/auth/token`, không phải `/token`; không dùng tài khoản
`admin/secret` được ghi ở một số ví dụ cũ của CODE_LAB.

| Phép thử thực tế | HTTP | Ý nghĩa |
|---|---:|---|
| Thiếu Bearer token | 401 | Có `WWW-Authenticate: Bearer` |
| Chuỗi JWT không hợp lệ | 403 | Hành vi thực tế của mẫu |
| JWT có chữ ký đúng nhưng đã hết hạn | 401 | Server kiểm tra `exp` |
| Sai mật khẩu khi đăng nhập | 401 | Không cấp token |
| `student/demo123` đăng nhập | 200 | Token và cả phần `hint` được che trong bằng chứng |
| Student gọi `/ask` trong quota | 200 | Xác thực hợp lệ |
| Student gọi `/admin/stats` | 403 | Bị chặn vì không có role admin |
| `teacher/teach456` đăng nhập, gọi `/ask`, `/admin/stats` | 200 | Role admin được cấp quyền phù hợp |

JWT có chữ ký không đồng nghĩa mã hóa nội dung: client có thể đọc payload, nên
không đặt mật khẩu hay secret trong payload. Xác thực JWT có thể không cần tra DB
cho mỗi request, nhưng rate limit/cost guard vẫn cần state dùng chung khi scale.
Mẫu lưu password demo dạng rõ và có JWT secret mặc định công khai; khi vận hành
thật phải thay bằng password hash, secret quản lý bên ngoài và cơ chế thu hồi phù hợp.

### Exercise 4.3 — Sliding window và kết quả 20 request

Trong [rate_limiter.py](04-api-gateway/production/rate_limiter.py), mỗi username có
một `deque` timestamp. Mỗi lần gọi, chương trình loại bỏ timestamp cũ hơn 60 giây,
đếm số timestamp còn lại, từ chối nếu đạt giới hạn, hoặc thêm timestamp của request
được nhận. Dù docstring gọi là "Sliding Window Counter", cách cài đặt thực tế là
lưu log timestamp trong cửa sổ trượt, không phải token bucket hay bộ đếm chia bucket.

- User: **10 request/60 giây**.
- Admin: **100 request/60 giây**; admin được dùng quota cao hơn, không được bỏ qua
  mọi giới hạn. Logic chọn limiter theo `role` nằm trong `production/app.py`.
- Request bị chặn trả `429`, kèm `Retry-After` và các header `X-RateLimit-*`.
- State ở RAM của process: restart làm mất quota, nhiều worker có các cửa sổ riêng.
  Bản Redis dùng chung sẽ được triển khai theo hợp đồng của Part 6.

Đã chạy 20 lệnh `curl -i` liên tiếp với token student trong một process mới:

```text
Request 01–10: HTTP 200  (10 request thành công)
Request 11–20: HTTP 429  (10 request bị giới hạn)
```

Request 11 có `Retry-After: 59`. Endpoint `/me/usage` sau vòng lặp ghi nhận đúng
10 request được xử lý, 60 input token và 300 output token ước lượng, tổng cost
mock `0.000189 USD`. Admin gọi request đầu tiên nhận `requests_remaining=99`,
phù hợp với quota 100. Các giá trị token/cost là mô phỏng của mẫu, không phải hóa
đơn phát sinh từ nhà cung cấp LLM.

**Output `curl -i` tiêu biểu, trích đúng phần status, header liên quan và body:**

Thiếu JWT:

```http
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer
content-type: application/json

{"detail":"Authentication required. Include: Authorization: Bearer <token>"}
```

JWT hợp lệ, request đầu tiên:

```http
HTTP/1.1 200 OK
content-type: application/json

{"question":"What is Docker?","answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!","usage":{"requests_remaining":9,"budget_remaining_usd":1.9e-05}}
```

Vượt giới hạn:

```http
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 59
content-type: application/json

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

Output đầy đủ, có Date và các header khác, ở [reports/cp3/](reports/cp3/).

### Exercise 4.4 — Cost guard và sự khác biệt với rate limit

Logic hiện có trong [cost_guard.py](04-api-gateway/production/cost_guard.py):

1. Mỗi user có `UsageRecord`: input/output token, số request và ngày sử dụng.
2. `check_budget(username)` được gọi trước mock LLM; đã hết ngân sách user thì trả
   `402`, đã hết ngân sách toàn cục thì trả `503`.
3. Sau khi gọi LLM, `record_usage` cộng token và cost vào record của user và tổng.
4. Giá mô phỏng là `0.00015 USD/1K input token`, `0.0006 USD/1K output token`:

   `cost = input_tokens / 1000 × 0.00015 + output_tokens / 1000 × 0.0006`.

Mặc định của mẫu là **1 USD/ngày/user**, **10 USD/ngày/toàn cục**. Rate limit bảo vệ
tốc độ và khả năng phục vụ, cost guard bảo vệ ngân sách. Cần cả hai: một số ít
request có prompt dài/model đắt vẫn có thể tốn nhiều tiền, còn một loạt request
rẻ có thể làm nghẽn hệ thống dù ngân sách chưa cạn.

**Hai thí nghiệm HTTP với process riêng, không sửa source mẫu:**

| Thí nghiệm | Cấu hình chỉ trong process kiểm tra | Kết quả |
|---|---|---|
| Ngân sách user | `cost_guard.daily_budget_usd = 0.000001` | Request đầu `200`, request sau `402` |
| Ngân sách toàn cục | `cost_guard.global_daily_budget_usd = 0.000001` | Request đầu `200`, request sau `503` |

Body lỗi ngân sách user:

```json
{"detail":{"error":"Daily budget exceeded","used_usd":1.9e-05,"budget_usd":1e-06,"resets_at":"midnight UTC"}}
```

Đợt kiểm tra này cho thấy một hạn chế: mẫu chỉ so sánh số tiền **đã chi** trước
lần gọi, chưa cộng chi phí dự kiến của request tiếp theo. Vì vậy request đầu đã
tiêu vượt budget rất nhỏ rồi request sau mới bị chặn. Mẫu cũng lưu state trong RAM,
không bảo vệ ngân sách chung giữa các worker và có thể mất state sau restart.

**Đối chiếu biến thể 10 USD/tháng, dùng Redis trong Exercise 4.4 của CODE_LAB:**

- Tạo key theo user và tháng UTC, ví dụ `budget:<hash_user>:2026-11`; sang tháng mới
  sử dụng key mới. TTL chỉ dọn dữ liệu cũ, không phải cơ chế xác định đầu tháng.
- Tính `estimated_cost` từ input token và mức output tối đa được phép. Kiểm tra
  đầu vào hữu hạn, không âm; biểu diễn tiền bằng đơn vị nguyên để tránh sai số.
- Chạy thao tác **đọc → so sánh current + estimated với 10 USD → đặt trước tiền**
  trong một Lua script/transaction nguyên tử của Redis. Cách `GET`, kiểm tra trong
  Python rồi `INCRBYFLOAT` ở các lệnh riêng như solution minh họa có race condition.
- Nếu phép đặt trước vượt ngân sách thì từ chối trước khi gọi LLM. Sau response,
  đối soát usage thực tế và hoàn lại phần đặt trước dư; giới hạn output tại provider
  để chi phí thực không vượt số tiền đã đặt trước. Mọi worker cùng dùng Redis.
- Đây là giải thích cách mở rộng sang chính sách theo tháng, không phải khẳng định
  mẫu daily in-memory đã có Redis. Theo CP3 K5, phần này trình bày logic; implementation
  Redis bắt buộc của agent bài nộp nằm ở CP5 / Part 6.

**Các lỗi khác quan sát từ source mẫu để tránh mang sang Part 6:**

- `usage.budget_remaining_usd` trong response `/ask` đang gán **tiền đã chi**
  (`usage.total_cost_usd`), không phải tiền còn lại. `/me/usage` mới tính phần còn
  lại đúng: sau 10 request là `0.999811 USD`. Vì vậy không dùng tên field của `/ask`
  để suy luận ngân sách còn lại.
- Record theo user đổi ngày bằng `time.strftime` theo timezone của process, nhưng
  error body ghi "midnight UTC". `_global_today` được khai báo nhưng không được dùng
  để reset `_global_cost`, nên tổng chi phí toàn cục không thực sự reset mỗi ngày.
- Các header như `X-Content-Type-Options` đã xuất hiện, nhưng `server: uvicorn`
  vẫn còn trong output: middleware xóa header không bảo đảm ẩn header do server
  thêm sau đó. Không lấy comment trong code thay cho kết quả HTTP thực tế.

### Bằng chứng và cách chạy lại CP3

Đợt kiểm tra cuối bắt đầu lúc **15:28:34 GMT+7, ngày 26/11/2026**; **39 phép thử HTTP
đều đạt kỳ vọng**. Mỗi server dùng port riêng, một worker và Uvicorn CLI không reload.
JWT secret và API key được tạo ngẫu nhiên, chỉ truyền qua environment; không dùng
secret mặc định của mẫu. Process ngân sách nhỏ tách biệt với process đo rate limit.

```powershell
# Chạy từ gốc repo, không cần Activate.ps1
.\.venv\Scripts\python.exe scripts/verify-cp3.py
```

Kết quả:

```text
CP3 OK: 39 HTTP checks; burst=10x200+10x429; budgets=402/503; secrets redacted
```

- [Script kiểm tra](scripts/verify-cp3.py), [dữ liệu đầy đủ](reports/cp3/results.json).
- API key: [401](reports/cp3/api-key-missing-401.txt), [403](reports/cp3/api-key-wrong-403.txt), [200](reports/cp3/api-key-valid-200.txt).
- JWT: [login đã che token](reports/cp3/student-login-200.txt), [thiếu token](reports/cp3/jwt-missing-401.txt), [token sai](reports/cp3/jwt-invalid-403.txt), [token hết hạn](reports/cp3/jwt-expired-401.txt).
- Rate limit: [20 status thực tế](reports/cp3/rate-limit-summary.txt), [request 01](reports/cp3/student-burst-01-200.txt), [request 11](reports/cp3/student-burst-11-429.txt), [usage](reports/cp3/student-usage-200.txt).
- Cost guard: [402 theo user](reports/cp3/user-budget-exhausted-402.txt), [503 toàn cục](reports/cp3/global-budget-exhausted-503.txt).
- Phân quyền: [student bị chặn](reports/cp3/student-admin-forbidden-403.txt), [admin được phép](reports/cp3/teacher-stats-200.txt).

Output curl được giữ nguyên body cho response không có secret; riêng response
login được che cả `access_token` và `hint`, vì vậy Content-Length gốc trong file
login không còn tương ứng độ dài body đã che. Script kiểm tra không lưu Bearer token,
API key hay JWT secret vào artifact, đồng thời quét lại các file trước khi kết thúc.
Các process kiểm tra đã dừng; source mẫu Part 4 được giữ nguyên.

## Part 5 — Scaling & Reliability (CP4)

### Exercise 5.1 — Liveness và readiness

| Endpoint | Câu hỏi trả lời | Cách sử dụng |
|---|---|---|
| `GET /health` | Process còn đáp ứng không? | Liveness giúp nền tảng phát hiện process lỗi. Cách restart phụ thuộc cấu hình nền tảng. |
| `GET /ready` | Instance đã đủ điều kiện phục vụ traffic chưa? | Instance chưa sẵn sàng cần được loại khỏi routing cho đến khi phục hồi. |

Bản [develop/app.py](05-scaling-reliability/develop/app.py) đặt `_is_ready=True`
sau startup, trả `503` từ `/ready` khi cờ này false. `/health` trả thông tin uptime,
version và memory; trạng thái `degraded` trong JSON không tự đổi HTTP status thành lỗi.

Đã chạy `python app.py` trong WSL2 và kiểm tra cả hai endpoint trả **200**. Trong
response `/ready`, `in_flight_requests=1` vì middleware đang đếm cả chính request
readiness; không có nghĩa một request nghiệp vụ khác đang chạy.

Bản production dùng Redis thật khi kết nối thành công lúc khởi động. Đã thử dừng
Redis **sau khi các agent đã kết nối**, rồi gọi trực tiếp HTTP của một agent đang
chạy từ bên trong container để tránh kết quả bị ảnh hưởng bởi cache lỗi upstream
của Nginx:

| Điều kiện | `/health` | `/ready` |
|---|---|---|
| Redis hoạt động | `200`, `storage=redis`, `redis_connected=true` | `200` |
| Redis đã dừng | `200`, `status=degraded`, `redis_connected=false` | `503`, `Redis not available` |
| Redis khởi động lại | Process vẫn chạy | Kiểm tra qua Nginx trở lại `200` |

Bằng chứng: [local-results.json](reports/cp4/local-results.json),
[redis-outage-probes.txt](reports/cp4/redis-outage-probes.txt),
[stack-results.json](reports/cp4/stack-results.json).

**Giới hạn mẫu:** nếu Redis không có ngay lúc import, production chuyển sang
in-memory và `/ready` vẫn có thể trả `200`. Trạng thái này không chứng minh instance
đủ điều kiện scale với shared state. Part 6 cần khởi động được khi Redis down nhưng
readiness phải trả `503`, không âm thầm dùng RAM cho rate limit/budget dùng chung.

### Exercise 5.2 — Graceful shutdown với request đang chạy

Mục tiêu là khi nhận SIGTERM, server ngừng nhận kết nối mới, chờ các request đang
xử lý và dọn tài nguyên trước khi thoát. SIGKILL không cho ứng dụng cơ hội cleanup.
Uvicorn quản lý signal và drain request; lifespan thực hiện startup/shutdown.
Không nên thay signal handler theo cách làm mất cơ chế shutdown của Uvicorn.

Đã kiểm tra thật trên **Ubuntu WSL2, Python 3.12.3**, ngày **26/11/2026, 15:35:27 GMT+7**:

1. Khởi động nguyên bản `develop/app.py` trên một port trống.
2. Xác nhận health/readiness `200`.
3. Gửi `POST /ask?question=Graceful%20shutdown%20test`. Mock của Part 5 develop
   có delay mặc định **3 giây**, khác mock 0,1 giây ở một số phần khác.
4. Sau 0,5 giây, xác nhận luồng chờ response vẫn chưa hoàn tất rồi gửi SIGTERM.
5. Chờ process và request kết thúc, lưu kết quả và log.

| Chỉ số thực tế | Giá trị |
|---|---:|
| HTTP của request đang xử lý | 200 |
| Thời gian request | 3,0544 giây |
| Từ lúc gửi SIGTERM đến process thoát | 2,7826 giây |
| Exit code | 0 |

Trích log theo đúng thứ tự quan sát:

```text
INFO:     Shutting down
INFO:     ... "POST /ask?question=Graceful%20shutdown%20test HTTP/1.1" 200 OK
INFO:     Waiting for application shutdown.
... Graceful shutdown initiated...
... Shutdown complete
INFO:     Application shutdown complete.
INFO:     Finished server process [8042]
```

Bằng chứng: [develop-shutdown.log](reports/cp4/develop-shutdown.log),
[script kiểm tra SIGTERM](scripts/verify-cp4-local.py).

Không suy diễn rằng `/ready` chắc chắn trả `503` qua mạng ngay trong giai đoạn
drain: Uvicorn có thể đã đóng listener, và cleanup lifespan diễn ra sau khi drain.
Phép thử này chứng minh **một** request in-flight hoàn tất; chưa chứng minh hai
request chạy song song, vì handler async của mẫu gọi mock dùng `time.sleep`, có
thể block event loop.

### Exercise 5.3 — Stateless và cách lưu session

Nếu mỗi process giữ history trong một dictionary riêng, request 1 vào instance A
còn request 2 vào instance B sẽ thấy các state khác nhau. Restart A cũng làm mất
history của A. Lưu state ngoài instance cho phép mọi instance đọc cùng một session.

Trong [production/app.py](05-scaling-reliability/production/app.py):

- Client giữ `session_id` từ response đầu và gửi lại trong các lần `POST /chat`.
- Redis lưu JSON tại key `session:<session_id>` qua `SETEX`, TTL mặc định 3600 giây.
  TTL được gia hạn khi ghi session, không phải thời hạn tuyệt đối từ lúc tạo.
- Mỗi lượt hỏi lưu hai message: `user`, sau đó `assistant`.
- History giới hạn 20 message, tương đương tối đa 10 lượt hỏi/đáp đầy đủ.
- `served_by` cho biết instance đã phục vụ; `storage=redis` xác nhận nhánh lưu Redis.

Stateless không có nghĩa hệ thống không có state; state nghiệp vụ nằm ở Redis,
còn process có thể giữ cấu hình, connection pool và thông tin vận hành cục bộ.

### Exercise 5.4 — Ba instance sau Nginx

Đã build và chạy đúng project name riêng `k5-day14-scaling`, tránh trùng project
Compose với các thư mục cùng tên `production` của Part 2/7. Lệnh từ gốc repo:

```powershell
docker compose -p k5-day14-scaling -f 05-scaling-reliability/production/docker-compose.yml up -d --build --scale agent=3 --wait
docker compose -p k5-day14-scaling -f 05-scaling-reliability/production/docker-compose.yml ps
```

Kết quả: **3 agent healthy**, Redis healthy, Nginx running; agent không publish
port trực tiếp ra host. Client gọi **`http://localhost:8080/chat`**, Nginx chuyển
đến `agent:8000`; không dùng `/ask` hoặc cổng 80 cho stack Part 5.

Nginx dùng upstream nhiều địa chỉ của service `agent`, có header `X-Served-By` và
chuyển sang upstream khác khi lỗi kết nối/timeout. Đây là proxy có xử lý lỗi thụ
động, không có nghĩa Nginx tự đọc Docker HEALTHCHECK hay chủ động gọi `/ready`.
Khai báo `resolver` riêng không tự làm `server agent:8000` cập nhật DNS động khi
topology thay đổi; muốn hỗ trợ thay đổi địa chỉ trong khi chạy cần cấu hình thêm.

**Lỗi phát hiện và thay đổi cần thiết:** lần thử dừng một instance đầu tiên khiến
`POST /chat` chờ quá timeout client 20 giây. Mẫu chưa đặt `proxy_connect_timeout`
ngắn. Đã thêm **`proxy_connect_timeout 2s;`** trong location proxy ở
[nginx.conf](05-scaling-reliability/production/nginx.conf), sau đó chạy lại thành công.
Không thay logic session, app, Dockerfile hoặc script `test_stateless.py`.

Bằng chứng trước sửa được giữ tại
[before-nginx-timeout-fix/](reports/cp4/before-nginx-timeout-fix/), gồm tóm tắt
`httpx.ReadTimeout`, log và trạng thái container sau khi một agent dừng.

### Exercise 5.5 — Chạy script gốc và kiểm tra failover bổ sung

Đợt kiểm tra cuối bắt đầu lúc **15:44:55 GMT+7, ngày 26/11/2026**.
Đã chạy nguyên bản `test_stateless.py` của repo bằng Python venv:

```text
Total requests: 5
Instances used: instance-018bbb, instance-62ae57, instance-687243
Total messages: 10
Session history preserved across all instances via Redis!
```

Danh sách instance được trình bày theo thứ tự sắp xếp; output đầy đủ của script
gốc nằm ở [original-test-stateless.txt](reports/cp4/original-test-stateless.txt).
Script gốc **không tự kill instance** và không assert đầy đủ mọi điều kiện, nên
script kiểm tra bổ sung xác nhận count, thứ tự câu hỏi và có nhiều instance phục vụ.

Tiếp theo tạo một session riêng và kiểm tra tuần tự:

| Lượt hỏi | `served_by` thực tế |
|---|---|
| 1 | `instance-62ae57` |
| 2 | `instance-687243` |
| 3 | `instance-018bbb` |
| 4 | `instance-62ae57` |
| 5 | `instance-687243` |

Sau 5 lượt, history có đúng **10 message**, thứ tự 5 câu hỏi khớp dữ liệu gửi;
TTL Redis quan sát được là **3600 giây**. Sau đó thực hiện:

1. Dừng `k5-day14-scaling-agent-2`, chính instance `instance-62ae57` đã phục vụ lượt 1.
2. Gửi câu hỏi thứ 6 với cùng `session_id`.
3. Response trả **200**, được `instance-687243` phục vụ; history vẫn có đủ **12
   message**, gồm cả 5 lượt trước và lượt mới, đúng thứ tự câu hỏi.

Header response chuyển backend thực tế:

```text
X-Served-By: 172.23.0.3:8000, 172.23.0.4:8000
```

Hai địa chỉ ghi lại lần thử upstream đã dừng và upstream tiếp theo. Đây là phép
thử **dừng container có kiểm soát** bằng `docker stop`, không phải tuyên bố đã đo
SIGKILL đột ngột hay đảm bảo retry mọi POST nếu backend đã xử lý một phần request.
Kết quả chứng minh state của session không phụ thuộc bộ nhớ của instance đã dừng.

**Các giới hạn còn lại của mẫu cần hiểu:**

- Field `turn` đang cộng thêm một sau khi đã append câu hỏi hiện tại, nên 5 lượt
  đầu trả `2, 3, 4, 5, 6`. Dùng history và số message để kiểm chứng, không dùng field
  này làm bằng chứng số lượt chính xác.
- `load_session → append → SETEX` chưa nguyên tử; hai request đồng thời cho cùng
  session có thể ghi đè nhau. Phép thử tuần tự này không chứng minh an toàn ghi
  đồng thời. Khi cần, dùng Redis list/transaction/Lua hoặc cơ chế kiểm soát phiên bản.
- Redis của Compose Part 5 không khai báo named volume. Session sống qua restart
  agent không có nghĩa dữ liệu chắc chắn sống qua việc xóa/recreate Redis hay cả stack.
- Khi khởi động mất Redis, mẫu có thể fallback RAM; không coi fallback đó là chế
  độ stateless hợp lệ cho môi trường nhiều worker.

### Bằng chứng, chạy lại và dọn dẹp

- [local-results.json](reports/cp4/local-results.json): health/readiness và SIGTERM.
- [stack-results.json](reports/cp4/stack-results.json): session, các instance, TTL,
  kết quả dừng agent, Redis outage và recovery.
- [compose-ps.txt](reports/cp4/compose-ps.txt),
  [compose-after-agent-stop.txt](reports/cp4/compose-after-agent-stop.txt).
- [nginx-config-test.txt](reports/cp4/nginx-config-test.txt),
  [compose.log](reports/cp4/compose.log), [build log](reports/cp4/build-production.log).
- [Script local](scripts/verify-cp4-local.py), [script stack](scripts/verify-cp4-stack.py).

Chạy lại từ gốc repo:

```powershell
wsl -d Ubuntu-24.04 -u day14 --cd /mnt/d/ProjectVin/Day14/K5-L3B-DAY14-VuVanChu-2A202603873-Deployment-Benchmark-Observability -- /home/day14/.venvs/day14/bin/python scripts/verify-cp4-local.py
.\.venv\Scripts\python.exe scripts/verify-cp4-stack.py
```

Script stack tạm dừng Nginx của bộ observability đang dùng cổng 8080, rồi khôi phục
trong `finally`. Đợt kiểm tra đã dừng stack Part 5 bằng đúng project name và khôi
phục Nginx observability. Image scaling giữ lại để dùng tiếp; log dọn dẹp và khôi
phục nằm trong `reports/cp4/`.


## Part 6 — Final Project (CP5)

### Kết quả chấm đầy đủ

Đã chạy script chấm gốc trong WSL2 Ubuntu-24.04, Python 3.12.3,
Uvicorn 2 workers, Redis thật tại localhost:6379, Docker đang hoạt động.
Dùng namespace Redis ngẫu nhiên riêng cho bài test. Kết quả **PASS 12/12,
43/43 checks passed**, không dùng chế độ bỏ Docker.
Output nguyên vẹn: [readiness-full.txt](reports/cp5/readiness-full.txt).

Phần Checklist Deliverable chép từ output thực tế:

```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

### Code và cách đáp ứng tiêu chí

| Thành phần | Cách thực hiện |
|---|---|
| Config | Đọc env và dotenv, env có ưu tiên; validate port, quota, budget hữu hạn không âm; key rỗng không được cấp quyền. |
| API key | Header X-API-Key, so sánh constant-time, thiếu/sai trả 401; secret chỉ nằm trong file local bị Git bỏ qua hoặc platform variables. |
| Rate limit | Redis sorted set với Lua atomic; sliding window 60 giây theo Redis TIME, chia sẻ giữa mọi worker, giữ state sau restart agent, 429 kèm Retry-After. Tên Redis key dùng SHA-256 của API key. |
| Cost guard | Budget **chung toàn dịch vụ, theo ngày UTC**; số nguyên nanodollars. Reserve trần chi phí trước mock, settle usage thực tế, refund khi mock lỗi. Lua kiểm tra và tăng budget trong một thao tác atomic. Vượt budget trả 402 trước khi gọi mock. |
| Health/readiness | /health chỉ báo process còn phục vụ HTTP; /ready kiểm tra Redis. Redis down: health 200, ready 503 và ask 503 để không bỏ qua quota/budget. |
| Log | Một JSON object mỗi dòng bằng json.dumps; timestamp UTC, event, request ID, status và thời gian. Không ghi câu hỏi, header API key hay chuỗi kết nối. |
| Shutdown | Uvicorn nhận SIGTERM và drain request; lifespan đóng Redis. Endpoint đồng bộ chạy trong thread pool, không chặn event loop. |
| Docker | Multi-stage python:3.11-slim, venv riêng, user agent UID 999, HEALTHCHECK đọc PORT; exec Uvicorn làm PID 1, mặc định 2 workers. Không copy .env vào image. |
| Compose | Agent + Redis có healthcheck/depends_on; Redis AOF + named volume; cổng agent bind loopback, Redis không publish cổng ra host. |
| Platform | Railway Dockerfile builder, healthcheck /health; Render Blueprint gồm web + Redis nội bộ, key generateValue. CP6 cần triển khai thật mới có public URL. |

Code nằm trong [app](06-lab-complete/app/), hướng dẫn chạy lại:
[README Part 6](06-lab-complete/README.md). Mock LLM gốc giữ nguyên.

### Kiểm tra bổ sung ngoài script chấm

- [control-tests.txt](reports/cp5/control-tests.txt): **6 tests đạt** trên Redis thật.
  50 lời gọi đồng thời/quota 5 cho đúng 5 thành công và 45 lỗi 429.
  Với budget 0.000003 USD, mỗi reservation 750 nanodollars, 50 lời gọi đồng thời
  cho đúng 4 thành công và 46 lỗi 402; counter cuối bằng 3000 nanodollars.
- Cùng bộ test xác nhận settle hoàn phần reserve thừa, refund khi thất bại,
  input trống/whitespace/quá dài và malformed JSON trả 422, key thiếu/sai 401,
  Redis lỗi chặn gọi mock, JSON log escape dấu nháy và newline.
- [compose-results.json](reports/cp5/compose-results.json): chạy Compose thật
  với project k5-day14-final, cổng thay thế **63618**, 2 workers, user **999**.
  Health/ready 200, thiếu key 401, đúng key 200; dừng Redis cho
  health 200 / ready 503 / ask 503; bật Redis lại thì ready 200.
- Image Compose đo bằng docker inspect: **191,820,227 bytes**, khoảng
  **191.820 MB thập phân / 182.934 MiB**. Script chấm hiển thị làm tròn **183 MB**
  theo cách tính bytes/1024² của script.
- Script Compose đã dừng đúng stack kiểm tra và giữ named volume; các dịch vụ
  local/observability trước đó không bị dừng. Bằng chứng build/log/cleanup trong reports/cp5.
- SHA-256 script chấm và golden dataset không đổi so với trước CP5; .env được
  git check-ignore xác nhận bỏ qua. Không sửa bài chấm hoặc đáp án eval.

### Giới hạn cần hiểu trước khi deploy

Token là ước lượng theo ký tự/4 của mock, chi phí là tính toán minh họa;
không gọi LLM tính phí. Khi tích hợp provider thật phải dùng tokenizer/usage và
giới hạn output token phù hợp mức reserve. Nếu process chết sau reserve, phần
reserve có thể còn được tính trong ngày đó theo hướng thận trọng.
Redis mất dữ liệu có thể làm mất quota/budget; cần persistence/backup phù hợp khi
vận hành thật. AOF của Compose không thay thế kiểm thử độ bền/khôi phục dữ liệu.

**Trạng thái tại thời điểm CP5:** chưa có URL public. Sau đó CP6 đã triển khai
Railway và đạt 4/4 phép thử public; xem mục Part 3 và DEPLOYMENT.md.
Tiêu chí số 12 của CP5 chỉ kiểm tra cấu hình; bằng chứng cloud được lưu riêng ở CP6.

## Rà soát lại CP1–CP5 — 26/11/2026

Theo yêu cầu của người học, đã đọc lại yêu cầu checkpoint, rubric, các câu trả lời
và source liên quan; chạy lại CP1, CP2, CP3, CP4 local/stack, bộ chấm đầy đủ CP5,
6 integration tests và Compose CP5. **Cả 8 bước đều exit 0**; bộ chấm CP5 tiếp tục
**PASS 12/12, 43/43 checks**. Không phát hiện điểm không khớp giữa các câu trả lời
đã ghi và source/bằng chứng trong phạm vi này.

Kích thước và ID hai image CP2 khớp lần đo ban đầu; 74 liên kết trong tài liệu
tại thời điểm rà soát đều tồn tại. Hash script chấm/golden dataset giữ nguyên.
Các số đo cũ ở từng phần được giữ nguyên theo lần chạy đã ghi ngày giờ; kết quả
mới được lưu riêng, không ghi đè bằng chứng cũ.

- [Tổng kết chạy lại](reports/recheck-cp1-cp5-20261126-160912/summary.json).
- [Đối chiếu số liệu, liên kết và integrity](reports/recheck-cp1-cp5-20261126-160912/document-audit.json).
- [Xác nhận trong SUBMISSION.md](SUBMISSION.md#xác-nhận-đã-rà-soát-cp1cp5).
- Script tái hiện: `scripts/recheck-cp1-cp5.py`, chạy từ gốc bằng Python venv Windows;
  các bước SIGTERM và grader được script chuyển sang WSL2.

Các kiểm thử được trợ lý AI thực hiện trên máy người học. Các giới hạn đã nêu
trong câu trả lời vẫn áp dụng, gồm logging mẫu Part 1, state RAM/budget của Part 4,
ghi đồng thời session Part 5 và token ước lượng của mock Part 6.
Tại thời điểm rà soát CP1–CP5, CP6–CP8 chưa hoàn thành; trạng thái CP6 mới nhất
được cập nhật ở đầu tài liệu và mục Part 3.

## Part 7 — Benchmark local (CP7)

### Exercise 7.1 — Counter, Gauge, Histogram và cardinality

Đã chạy agent develop v1/v2 bằng Python 3.12.3 trong Ubuntu WSL2, lần lượt port
8001/8002, mỗi agent một process. Các lượt đo chạy tuần tự; server được dừng sau
mỗi cấu hình, không tác động deployment Railway.

Ví dụ thật từ [question-length-metrics.txt](reports/cp7/question-length-metrics.txt):

| Loại | Ví dụ metric quan sát | Ý nghĩa |
|---|---|---|
| Counter | http_requests_total{method="GET",route="unmatched",status="404"} = 20 | Đếm 20 request tới URL không tồn tại; dùng rate() để tính tốc độ. |
| Gauge | agent_info{model="mock-llm-small",version="v2"} = 1 | Giá trị biểu thị phiên bản/model đang chạy; agent_in_flight_requests là Gauge đo request đang xử lý. |
| Histogram | agent_question_length_chars_count = 2, _sum = 71, bucket le=20 là 1 và le=100 là 2 | Phân bố độ dài hai câu hỏi 20 và 51 ký tự, các bucket tích lũy. |

Đã thêm Histogram `agent_question_length_chars` vào develop/app.py, bucket
20/50/100/200/500/1000/2000 ký tự, không gắn label theo câu hỏi/độ dài. Observe
trước gọi LLM, nên đếm cả câu hỏi hợp lệ mà upstream có thể lỗi; input bị Pydantic
từ chối không đi vào endpoint và không được đếm.

Middleware dùng route template (route.path), fallback `unmatched`, để không sinh
một time series cho từng URL bot quét. Nếu dùng request.url.path, hàng nghìn URL lạ
sẽ tạo hàng nghìn label value, làm tăng RAM và chi phí truy vấn. Phép thử HTTP thật
20 URL khác nhau xác nhận cùng nằm trong một series `unmatched`; không có chuỗi
`unknown-` trong metric export. Bằng chứng: [metric-check.json](reports/cp7/metric-check.json).

Metric mới được thêm sau khi thu các JSON load/eval dưới đây. Kiểm tra riêng trên
code cuối đã đạt; số đo cũ giữ nguyên, không trình bày như đã benchmark lại sau
instrumentation. Script: `scripts/verify-cp7-metrics.py` (chạy trong WSL2).

### Exercise 7.2 — Bảy lượt load test, SLO và tail latency

Đã chạy nguyên load_test.py của lab, 300 request/lượt, model nhỏ, mock latency
120 ms + jitter 60 ms; slow delay thêm 1500 ms, error rate cấu hình 1%.
Load generator và server cùng máy; Docker observability vẫn chạy nền, không
coi đây là phép đo capacity trên hạ tầng chuyên biệt.

| Concurrency | RPS | p50 ms | p95 ms | p99 ms | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.86 | 190.0 | 274.9 | 1695.8 | 0.67% | PASS |
| 10 | 36.13 | 195.3 | 224.2 | 1698.5 | 2.00% | PASS |
| 50 | 87.60 | 255.7 | 444.7 | 1731.5 | 1.00% | PASS |
| 100 | 31.80 | 2633.8 | 5744.4 | 6008.9 | 1.67% | FAIL |

Tải 100 có throughput thấp hơn 50 và p95 vượt 500 ms. Async I/O không làm RPS
tăng tuyến tính mãi: còn HTTP/client/event loop và queuing. Không suy đoán nút thắt
CPU cụ thể nếu chưa profile. Chỉ 300 request mỗi lượt nên không kết luận tải bền vững.

| MOCK_SLOW_RATE (concurrency 20) | avg ms | p95 ms | p99 ms | SLO |
|---|---|---|---|---|
| 0 | 193.1 | 223.9 | 240.3 | PASS |
| 0.03 | 275.6 | 1659.1 | 1715.2 | FAIL |
| 0.1 | 803.9 | 2245.8 | 2578.2 | FAIL |

p99 nhạy với nhóm request chậm nhỏ; p95 cũng tăng khi số request chậm đủ lớn.
Average trộn các request nhanh/chậm nên che giấu tail. Tỷ lệ cấu hình là xác suất,
không đảm bảo đúng 3% request chậm trong 300 mẫu; ở lượt 0.03 này p95 vẫn FAIL.
Latency chỉ tính HTTP 200; error rate và RPS tính mọi response. Warm-up không tính
trong 300 request. Giữ nguyên các FAIL và exit code 1, không chạy lại để chọn số đẹp.

### Exercise 7.3 — Eval, sửa KB và quality gate

| Chỉ số | v1 | v2 baseline | v2 sửa KB |
|---|---|---|---|
| Câu đạt | 1/23 | 21/23 | 23/23 |
| Avg tokens/câu | 57.1 | 108.7 | 119.7 |
| Tổng cost mock USD | 0.000405 | 0.000756 | 0.000842 |
| Cost/câu đúng USD | 0.00040455 | 0.00003599 | 0.00003661 |
| Quality gate | FAIL (min 80%) | PASS (min 80%, không regression v1) | PASS (min 100%, không regression v2) |

Baseline v2 thiếu toàn bộ keyword ở security-02 (token, hết hạn, chữ ký) và
scaling-03 (cpu, memory, custom metrics). Chỉ thêm hai entry JWT/API key và HPA
vào KNOWLEDGE_BASE develop, giữ nguyên scorer/retrieval/golden dataset, restart
v2 rồi chạy lệnh yêu cầu min-accuracy 1.0 với baseline eval_v2.json.
Kết quả: **23/23, 0 HTTP error sau retry, 0 regression, Quality gate PASS**.
Đây là pass theo rubric ≥60% keyword/câu, không chứng minh năng lực LLM tổng quát.

Cost/câu đúng tính tổng chi phí mọi câu chia số câu đúng, nên tính cả chi phí đã
bỏ vào câu sai; phù hợp hơn cost/câu khi so phiên bản chất lượng khác nhau. V2
tốn thêm context/token nhưng cost/câu đúng thấp hơn v1; sửa KB tăng coverage lên
23/23 với tổng cost tăng. Đây là giá/token mô phỏng, không có hóa đơn LLM thật.

**CI:** dùng baseline được review từ nhánh chính, khởi động v2 và đợi health rồi
chạy eval với min-accuracy 1.0 và --baseline. Exit code 1 khi thiếu accuracy hoặc
có regression sẽ làm required CI check fail và chặn merge; exit 0 mới thông qua.
Không dùng continue-on-error, không tự tạo baseline từ candidate. Có thể tắt
fault ngẫu nhiên trong CI để tách chất lượng khỏi lỗi upstream. Chi tiết lệnh và
cách cấu hình gate tại [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md#quality-gate-trong-ci--exercise-73).
Theo CHECKPOINTS.md, phần giải thích CI đáp ứng lựa chọn thay cho file job.

### Bằng chứng và trạng thái

- [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md): đã điền mục 1–3, phần CP8 còn chờ.
- Bảy file load_v2_*.json và ba file eval_*.json có cả tại develop/reports và
  reports ở root; bản copy giữ nguyên byte.
- [Manifest](reports/cp7/run-manifest.json): thời gian, lệnh, cấu hình và hash KB
  từng lượt. [Stdout eval cuối](reports/cp7/eval_v2_fixed.txt).
- [KB trước sửa](reports/cp7/mock_llm-before.py),
  [metrics](reports/cp7/question-length-metrics.txt).
- Script điều phối: scripts/run-cp7.py; script điền số liệu: scripts/write-cp7-report.py.
  Các script không ghi đè JSON đã đo; muốn tiếp tục baseline bị gián đoạn dùng
  --resume. Muốn đo mới cần lưu trữ riêng các artifact cũ trước, không gộp hai lần đo.

CP7 đã hoàn thành. CP8 (Locust scaling, dashboard, trace và alert) chưa thực hiện;
không đánh dấu đủ toàn bộ hồ sơ nộp cuối.

## AI log

### CP0 — Chuẩn bị môi trường

- **Yêu cầu:** kiểm tra project và cài môi trường.
- **AI đã thực hiện:** cài thư viện, chuẩn bị WSL2, Redis và bộ observability;
  thêm script setup/activate/check; sửa `PYTHONUSERBASE` trong Dockerfile Part 7.
- **Kiểm tra:** import ứng dụng, pip check, Redis PING, HTTP của bộ giám sát và
  promtool; chi tiết trong [ENVIRONMENT_SETUP.txt](ENVIRONMENT_SETUP.txt).
- **Người học:** sau đó tự chạy develop và gọi curl, gửi output `200 OK` ở trên.

### CP1 — Phân tích và viết câu trả lời

- **Yêu cầu:** hướng dẫn theo từng CP, sau đó yêu cầu AI làm trọn CP1 đang thảo luận.
- **AI đã thực hiện:** đọc source develop/production/config, xác định anti-pattern,
  viết bảng so sánh, chạy HTTP và SIGTERM trong WSL2, lưu bằng chứng và tài liệu này.
- **Tự sửa và kiểm tra của AI:** kiểm tra cách gọi query/JSON, xác nhận mã HTTP,
  đọc log để phát hiện hạn chế logging của mẫu, che key mẫu trong log bằng chứng.
- **Phần người học đã tự kiểm tra:** gọi bản develop bằng curl thành công. Chưa ghi
  nhận người học tự chạy lại toàn bộ script CP1 hoặc tự sửa code ứng dụng.
- **Phạm vi thay đổi:** không sửa code mẫu Part 1, script chấm Part 6 hay golden dataset.

### CP2 — Build image, chạy Compose và đo kích thước

- **Yêu cầu:** tiếp tục checkpoint tiếp theo sau CP1.
- **AI đã thực hiện:** đọc Dockerfile, Compose, Nginx và source app Part 2; build
  develop/advanced, chạy container riêng, chạy stack với hai replica agent, đo
  image bằng Docker và viết phần trả lời CP2 cùng sơ đồ.
- **Kiểm tra thực tế:** HTTP `200` trực tiếp trong container và qua Nginx, health
  của các container, Redis `PONG`, `nginx -t`, UID runtime và sự vắng mặt của gcc;
  lưu bằng chứng tại `reports/cp2/` rồi dừng stack kiểm tra.
- **Điều chỉnh của AI:** dùng đúng base `python:3.11` theo source develop thay vì
  chép đáp án mẫu; phân biệt kết nối cấu hình với kết nối thực sự được app sử dụng;
  phân biệt MB logic với dung lượng tải nén và chỉ tính % từ số byte đo được.
  Lần chạy đầu đã lưu đủ bằng chứng nhưng lỗi mã hóa lúc in JSON tiếng Việt ra
  console Windows; đã đổi phần tổng kết console sang ASCII, file bằng chứng giữ UTF-8.
- **Mạng tải image:** dùng mirror.gcr.io cho base Python đầy đủ và Nginx, sau đó
  gắn tag gốc cục bộ. Không thay base image hay sửa logic Dockerfile của bài.
- **Phần người học:** chưa ghi nhận tự chạy lại CP2; các phép thử CP2 nêu trên do
  AI thực hiện trên workspace và Docker của máy này.

### CP3 — API key, JWT, rate limit và cost guard

- **Yêu cầu:** tiếp tục checkpoint tiếp theo sau CP2.
- **AI đã thực hiện:** đọc toàn bộ module auth, rate limiter, cost guard và API
  của Part 4; viết script chạy các server độc lập, gọi curl thật, lưu output và
  tổng hợp câu trả lời theo CP3 của CHECKPOINTS.md.
- **Kiểm tra:** 39 phép thử HTTP, gồm key thiếu/sai/đúng, JWT thiếu/sai/hết hạn,
  login, phân quyền user/admin, 20 request rate limit và budget user/toàn cục.
- **Điều chỉnh của AI:** tạo secret ngẫu nhiên qua env, dùng venv gateway riêng,
  che cả token lẫn hint; giữ nguyên body curl không chứa secret và chạy lại sau
  khi sửa cách lưu output để bằng chứng không bị thay định dạng không cần thiết.
- **Kết quả:** 10 request user thành công và 10 request bị 429; budget nhỏ chặn
  bằng 402/503. Ghi rõ lỗi field budget remaining, global budget không reset và
  hạn chế state trong RAM; không khẳng định mẫu có Redis khi chưa có.
- **Phần người học:** chưa ghi nhận tự chạy lại CP3; kết quả kiểm tra do AI thực
  hiện trên máy này. Code mẫu Part 4, script chấm và golden dataset không sửa.

### CP4 — Health, graceful shutdown, scaling và session Redis

- **Yêu cầu:** tiếp tục CP4 sau CP3; tiếp tục hoàn tất phép thử stack đang thực hiện.
- **AI đã thực hiện:** đọc source Part 5 và yêu cầu CP4, build image, chạy nguyên
  script stateless của repo với ba replica, viết kiểm tra bổ sung cho session,
  dừng một agent, dừng Redis và gửi SIGTERM trong WSL khi request đang xử lý.
- **Lỗi và cách sửa:** lần đầu failover bị `httpx.ReadTimeout` sau 20 giây. Đã lưu
  bằng chứng trước sửa, thêm `proxy_connect_timeout 2s` trong Nginx Part 5 và chạy
  lại stack. App, Dockerfile và script gốc được giữ nguyên.
- **Kết quả:** local request 200 sau SIGTERM, process exit 0; script gốc 5 câu/10
  message qua ba instance; session bổ sung giữ 12 message sau khi dừng một agent;
  Redis down cho health 200/degraded, ready 503, rồi phục hồi ready 200.
- **Kiểm tra của AI:** assert số replica healthy, storage Redis, thứ tự câu hỏi,
  TTL, count history trước/sau failover và trạng thái readiness. Ghi rõ giới hạn
  fallback RAM, ghi session chưa nguyên tử và lỗi field turn, không bịa khả năng
  xử lý đồng thời hay độ bền Redis chưa được kiểm tra.
- **Phần người học:** chưa ghi nhận tự chạy lại CP4; các phép thử trên do AI thực
  hiện trên workspace/máy này. Có AI log và bằng chứng thực tế kèm theo.

### CP5 — Production-ready agent

- **Yêu cầu:** tiếp tục checkpoint sau CP4 và hoàn thành Part 6.
- **AI đã thực hiện:** thay các TODO của app, Dockerfile, Compose, .dockerignore,
  .env.example và cấu hình Railway/Render; chuẩn bị secret ngẫu nhiên trong .env local,
  thêm kiểm tra bổ sung và viết hướng dẫn. Không đưa secret vào bằng chứng.
- **Kiểm tra:** static 28/28, sau đó bộ chấm đầy đủ PASS 12/12 với 43/43 checks;
  6 integration tests và Compose thật có dừng/phục hồi Redis.
- **Tự điều chỉnh/kiểm tra của AI:** dùng Lua để tránh race condition trên rate/budget,
  reserve trước mock thay vì chặn sau khi đã tiêu, dùng logger JSON serializer,
  health độc lập Redis, readiness kiểm tra Redis và API trả 503 khi state lỗi.
  Chạy WSL2 cho SIGTERM, Docker xác nhận non-root và PID 1, so hash file bảo vệ.
- **Phần người học:** chưa ghi nhận tự chạy lại CP5; các kết quả kiểm thử trên do
  AI thực hiện trên máy này. Người học cần đọc và giải thích được các module khi
  Lab Coach hỏi. Không ghi rằng người học tự viết/test các phần AI đã làm.
- **Phạm vi:** chưa triển khai cloud; CP6–CP8 và hồ sơ nộp cuối chưa hoàn thành.

### Rà soát tổng thể CP1–CP5 và xác nhận submission

- **Yêu cầu:** kiểm tra kỹ lại CP1–CP5 và ghi xác nhận các câu trả lời vào submission.
- **AI đã thực hiện:** đối chiếu CHECKPOINTS.md, RUBRIC.md, instructor guide,
  code liên quan và các câu trả lời; thêm script chạy lại, tách thư mục bằng chứng
  theo thời điểm và cập nhật xác nhận CP1–CP5 trong SUBMISSION.md.
- **Kiểm tra:** 8 bước chạy lại đều exit 0, gồm full grader có Docker PASS 12/12
  và 6 integration tests. Đối chiếu size/ID image CP2, số HTTP/status, 74 liên kết,
  hash file được bảo vệ và sự vắng mặt của secret Part 6 trong bằng chứng mới.
- **Kết quả rà soát:** không cần sửa nội dung câu trả lời hay implementation;
  giữ nguyên các giới hạn và số đo gắn với lần chạy ban đầu, bổ sung bằng chứng mới.
- **Phân định thực hiện:** câu xác nhận ghi rõ có AI hỗ trợ; các lệnh chạy lại do
  AI thực hiện theo yêu cầu, không ghi người học đã tự chạy các kiểm thử này.
  Chưa xác nhận hoàn thành CP6–CP8 hoặc đủ toàn bộ điều kiện nộp cuối.

### CP6 — Hướng dẫn Railway và kiểm tra public URL

- **Yêu cầu:** hướng dẫn từng bước CP6; giải thích các thao tác Dashboard, nhập
  API key và Seal variables; sau đó kiểm tra URL public người học cung cấp.
- **Người học đã thực hiện:** đăng nhập Railway trên web, tạo Redis và agent,
  kết nối repo, nhập cấu hình/secret, deploy, tạo domain và cung cấp ảnh Online.
- **AI đã thực hiện:** đọc yêu cầu CP6 và cấu hình, tra tài liệu Railway chính
  thức, hướng dẫn thao tác, viết script verify-cp6.py, gọi HTTP thật và bổ sung
  DEPLOYMENT.md, phần trả lời Part 3 và checklist nộp bài.
- **Điều chỉnh:** hướng dẫn ban đầu dùng railway.toml chưa phù hợp service mới;
  khi thấy cảnh báo Dashboard đã kiểm chứng tài liệu deprecated và chuyển sang
  cấu hình trực tiếp trên Dashboard. Không khẳng định file legacy được áp dụng.
- **Kiểm tra:** public health 200, ready 200, ask thiếu key 401, đúng key 200;
  key đọc từ .env local, không in hoặc ghi vào bằng chứng. Script chấm và golden
  dataset không sửa. Pipeline Cloud Run chỉ đọc/phân tích, không chạy GCP.
- **Còn lại:** người học cần lưu ba ảnh CP6 vào screenshots; chưa ghi nhận ba
  file có mặt, chưa đánh dấu toàn bộ CP6 hay CP7–CP8 hoàn thành.

### CP6 — Xác nhận ảnh và hoàn tất checkpoint

- **Yêu cầu:** người học báo đã lưu ảnh và yêu cầu tiếp tục xác nhận.
- **Người học đã thực hiện:** lưu dashboard.png, running.png, test.png vào
  screenshots; ảnh test xác nhận tự chạy lại script và đạt bốn mã HTTP đúng.
- **AI đã kiểm tra:** đọc ba file ảnh thật, đối chiếu Online, deployment ACTIVE,
  public domain và kết quả 200/200/401/200; không thấy credential trong ảnh.
- **Cập nhật:** đánh dấu CP6 hoàn thành trong DEPLOYMENT.md, MISSION_ANSWERS.md
  và SUBMISSION.md. Trạng thái thiếu ảnh ở log trước là lịch sử trước lần cập nhật này.
- **Phạm vi:** hoàn thành hồ sơ CP6 tại workspace; không tự commit/push hoặc
  khẳng định đã nộp LMS. CP7–CP8 vẫn chưa hoàn thành.

### CP7 — Benchmark local, eval, knowledge base và metric

- **Yêu cầu:** tiếp tục CP7 sau khi CP6 đã hoàn thành.
- **AI đã thực hiện:** đọc CHECKPOINTS/CODE_LAB/README và công cụ gốc, chạy bảy
  load test 300 request/lượt, eval v1 và v2, thêm hai entry KB theo hai câu sai,
  restart v2 và eval cuối đạt 23/23 không regression. Đối chiếu nội dung KB với
  RFC 7519 và tài liệu Kubernetes chính thức, không sửa golden dataset.
- **Metric và kiểm tra:** thêm Histogram độ dài câu hỏi; kiểm tra HTTP thật
  count=2, sum=71 và đúng bucket cho 20/51 ký tự; 20 URL lạ chung label unmatched.
  Metric được thêm sau load/eval nên báo cáo ghi rõ thứ tự và không giả vờ đo lại.
- **Điều chỉnh script:** WSL không cho copy metadata timestamp bằng copy2 trên
  NTFS, đổi sang copyfile; port vừa đóng còn TIME_WAIT nên thêm SO_REUSEADDR cho
  probe và resume giữ nguyên bốn JSON concurrency đã đo. Server log default bị
  mở lại khi resume; các JSON/stdout load gốc vẫn còn đầy đủ. Đã chuyển log sang append.
  Lần gọi kiểm tra metric bằng chuỗi CLI bị lỗi quoting trước khi chạy, chuyển
  thành script riêng; chạy lại kiểm tra metric thành công.
- **Kết quả:** v1 1/23, v2 21/23, v2 fixed 23/23; concurrency 100 và hai lượt
  slow 0.03/0.1 FAIL SLO, giữ nguyên trong report. Không bịa, đổi ngưỡng hay chọn
  lại phép đo để PASS. Script chấm và golden dataset có SHA-256 giữ nguyên.
- **Hồ sơ:** tạo BENCHMARK_REPORT.md từ template một lần, điền số từ JSON thật;
  copy byte-identical mười report ra root reports; bổ sung giải thích quality gate CI.
- **Phân định:** các phép đo và sửa code CP7 do AI thực hiện trên máy người học;
  chưa ghi nhận người học tự chạy lại CP7. Chưa làm CP8, commit/push hoặc nộp LMS.
