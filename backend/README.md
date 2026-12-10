# Market Price Monitor & Alert Backend (Thành viên 2 – Kiền)

Dịch vụ Backend lõi thực hiện tiếp nhận dữ liệu giá vàng theo batch từ Collector, chuẩn hóa và lưu trữ lịch sử vào PostgreSQL, tính toán biên độ chênh lệch (`spread`) và phần trăm biến động (`change_percent`), đánh giá quy tắc cảnh báo (`Alert Engine`) và phát sự kiện thời gian thực qua WebSocket.

## 1. Kiến trúc & Vai trò triển khai
* **Máy chủ triển khai:** Ubuntu B (`market-app`, IP nội bộ dự kiến `192.168.10.12`), cổng dịch vụ `TCP 8000`.
* **Kết nối mạng:**
  * Nhận request HTTP/WebSocket chuyển tiếp từ Nginx trên Ubuntu A (`market-edge`).
  * Nhận dữ liệu nội bộ `POST /api/v1/internal/prices` từ Collector trên Ubuntu C (`market-data`) qua xác thực header `X-API-Key`.
  * Kết nối tới PostgreSQL trên Ubuntu C (`TCP 5432`).

## 2. Cấu trúc thư mục
```text
backend/
├── app/
│   ├── api/v1/          # REST API routers, /health và WS /ws/prices
│   ├── core/            # Cấu hình biến môi trường (config.py) và bảo mật API key
│   ├── db/              # Kết nối SQLAlchemy engine & session
│   ├── models/          # ORM models (5 bảng dữ liệu PostgreSQL)
│   ├── repositories/    # Truy vấn DB, chống trùng lặp (idempotency)
│   ├── schemas/         # Pydantic validation (Decimal nghiêm ngặt)
│   ├── services/        # Logic tính biến động giá & Alert Engine
│   ├── websocket/       # ConnectionManager quản lý broadcast WebSocket
│   └── main.py          # Khởi tạo ứng dụng FastAPI
├── migrations/          # Alembic database migrations
├── tests/               # Bộ kiểm thử tự động pytest (B1–B9)
├── pytest.ini           # Cấu hình đường dẫn chạy pytest
├── requirements.txt     # Danh sách thư viện Python lõi
├── seed_demo.py         # Script tạo dữ liệu giả lập (source="historical-replay")
└── .env.example         # Mẫu biến môi trường
```

## 3. Biến môi trường bắt buộc
Sao chép `.env.example` thành `.env` và cấu hình các thông số thực tế (không commit file `.env` lên Git):

| Biến môi trường | Mô tả | Ví dụ |
| :--- | :--- | :--- |
| `DATABASE_URL` | Chuỗi kết nối PostgreSQL (dùng user quyền tối thiểu) | `postgresql+psycopg://market_app_user:secret@192.168.10.13:5432/market_monitor` |
| `INTERNAL_API_KEY` | Khóa bí mật xác thực Collector gọi API nội bộ | `chuoi-bi-mat-ngau-nhien-dai` |
| `CORS_ORIGINS` | Danh sách origin được phép gọi API (phân tách dấu phẩy) | `http://192.168.10.11,http://localhost:5173` |
| `LOG_LEVEL` | Mức ghi log ứng dụng | `INFO` |

## 4. Hướng dẫn cài đặt và chạy Local
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Trên Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Tạo bảng dữ liệu trên PostgreSQL
alembic upgrade head

# (Tùy chọn) Nạp dữ liệu mẫu demo (gắn source="historical-replay")
python seed_demo.py

# Khởi động server phát triển
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
* **Tài liệu Swagger UI:** `http://127.0.0.1:8000/docs`
* **Kiểm tra trạng thái:** `GET http://127.0.0.1:8000/health`

## 5. Kiểm thử tự động
Yêu cầu tạo sẵn database test `market_monitor_test` trên PostgreSQL cùng quyền cho `market_app_user`, sau đó chạy:
```bash
pytest -v
```
Bộ test bao phủ đầy đủ 9 tiêu chí nghiệm thu từ `B1` đến `B9` (ingestion, validation, deduplication, tính toán Decimal, alert cooldown, history ordering, WebSocket broadcast/disconnect, DB outage recovery và bảo mật log).

## 6. Thông số bàn giao triển khai Ubuntu B (cho TV1)
* **Working Directory:** `<đường_dẫn_repo>/backend`
* **Virtualenv Python:** `<đường_dẫn_repo>/backend/.venv/bin`
* **Lệnh chạy Migration trước khi khởi động:** `alembic upgrade head`
* **Entrypoint chạy Service (`systemd`):**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000
  ```
* **Health Check Endpoint:** `GET http://127.0.0.1:8000/health` (trả HTTP `200` khi API và DB hoạt động bình thường; HTTP `503` nếu mất kết nối DB).