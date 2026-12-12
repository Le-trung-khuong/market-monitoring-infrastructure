# Gold Market Data Collector (Thành viên 4 – Khoa)

Chương trình thu thập, chuẩn hóa và gửi dữ liệu giá vàng thị trường (trong nước và quốc tế) từ các nguồn API công khai về Backend (`POST /api/v1/internal/prices`) trên cụm Ubuntu Server.

## 1. Cấu trúc thư mục

```text
collector/
├── fixtures/                  # Mẫu raw response & fixture replay demo
├── schemas/
│   └── price_record.py        # Schema PriceRecord, IngestBatch & chuẩn hóa Decimal/UTC
├── services/
│   ├── fetch_service.py       # Điều phối thu thập độc lập từng nguồn
│   ├── http_retry.py          # HTTP retry có giới hạn (5xx/timeout/429 Retry-After)
│   ├── ingest_client.py       # Client gửi batch tới Backend (X-API-Key)
│   └── normalize_service.py   # Kiểm tra hợp lệ & đưa bản ghi lỗi vào quarantine/
├── sources/
│   ├── base.py                # BaseSource adapter
│   ├── vang_today.py          # Nguồn nội địa (vang.today)
│   └── gold_api.py            # Nguồn quốc tế XAU/USD (gold-api.com)
├── tests/                     # Unit & integration tests (C1–C9)
├── .env.example               # Mẫu biến môi trường
├── config.py                  # Đọc cấu hình & logging che secret
├── main.py                    # CLI entrypoint (--once / --replay)
├── requirements.txt
└── README.md
```

## 2. Cài đặt môi trường

```bash
cd collector
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Chỉnh sửa `.env` với URL và khóa nội bộ do Kiền/TV1 cung cấp (không commit `.env` lên Git).

### Biến môi trường chính

| Biến | Mô tả | Mặc định |
| :--- | :--- | :--- |
| `BACKEND_BASE_URL` (hoặc `API_BASE_URL`) | Địa chỉ Backend FastAPI (Ubuntu B) | `http://127.0.0.1:8000` |
| `INGEST_URL` | Đường dẫn hoặc URL đầy đủ endpoint ingest | `/api/v1/internal/prices` |
| `INTERNAL_API_KEY` (hoặc `INTERNAL_API_TOKEN`, `API_TOKEN`) | Khóa xác thực gửi qua header `X-API-Key` | *(bắt buộc khi gửi thật)* |
| `COLLECTOR_SOURCES` | Danh sách nguồn bật, phân cách dấu phẩy | `vang_today,gold_api` |
| `VANG_TODAY_URL` | Endpoint nguồn `vang.today` | `https://www.vang.today/api/prices` |
| `GOLD_API_URL` | Endpoint nguồn `gold-api.com` | `https://api.gold-api.com/price/XAU` |
| `REQUEST_TIMEOUT_SECONDS` | Timeout mỗi request tới nguồn (giây) | `10.0` |
| `INGEST_TIMEOUT_SECONDS` | Timeout mỗi request gửi Backend (giây) | `10.0` |
| `MAX_ATTEMPTS` | Số lần thử tối đa (bao gồm lần đầu) | `3` |
| `BACKOFF_BASE_SECONDS` | Thời gian chờ cơ sở exponential backoff (giây) | `1.0` |
| `MAX_RETRY_AFTER_SECONDS` | Ngưỡng tối đa chấp nhận `Retry-After` khi gặp HTTP 429 | `60.0` |
| `QUARANTINE_DIR` | Thư mục lưu bản ghi lỗi chuẩn hóa (`.jsonl`) | `quarantine` |
| `LOG_LEVEL` | Mức log (`DEBUG`, `INFO`, `WARNING`, `ERROR`) | `INFO` |

## 3. Cách chạy

### Chạy một chu kỳ thu thập (`--once`)

```bash
python main.py --once
```

Chạy thử không gửi HTTP POST tới Backend (in payload JSON chuẩn hóa ra stdout):

```bash
python main.py --once --dry-run
```

### Chạy chế độ demo replay (`--replay`)

Phát lại chuỗi dữ liệu biến động mẫu (mỗi item được ép `source="historical-replay"` để tách khỏi dữ liệu thật):

```bash
python main.py --replay fixtures/gold_spike_sample.json
```

Có thể thêm `--dry-run` để kiểm tra payload hoặc `--replay-delay <giây>` để tạo độ trễ giữa các batch timestamp.

### Exit codes

* `0`: Thu thập và gửi Backend thành công tất cả nguồn.
* `1`: Lỗi nghiêm trọng (thiếu cấu hình/token, lỗi kết nối/gửi Backend, toàn bộ nguồn thất bại hoặc không có bản ghi hợp lệ).
* `2`: Thành công một phần (ít nhất 1 nguồn thành công và gửi được Backend, nhưng có nguồn khác lỗi trong chu kỳ).

## 4. Logging & Quarantine

* Log ghi ra `stdout` theo định dạng UTC (`YYYY-MM-DDTHH:MM:SSZ`) để `systemd`/`journald` thu nhận; token/API key được tự động che thành `***REDACTED***`.
* Cuối mỗi lần chạy luôn có dòng `Run summary` thống kê `mode`, `started_at`, `finished_at`, `sources`, `fetched`, `normalized`, `sent`, `rejected`, `max_latency_s`, `duration_ms`, `exit_code`.
* Bản ghi không đạt chuẩn (thiếu giá, sai đơn vị/tiền tệ, thiếu timezone...) được tách sang `quarantine/quarantine_YYYYMMDD.jsonl` và không gửi lên Backend.

## 5. Thông tin bàn giao `systemd` (Ubuntu C)

* **WorkingDirectory:** `/opt/market-monitor/collector`
* **Command (`ExecStart`):** `/opt/market-monitor/collector/.venv/bin/python /opt/market-monitor/collector/main.py --once`
* **Chu kỳ timer đề xuất:** `5 phút/lần` (`OnUnitActiveSec=5min`).
* Tài liệu khảo sát nguồn và mẫu payload đối chiếu xem tại `docs/data-sources/data_source_survey.md` và `docs/data-sources/raw_vs_normalized_samples.md`.

## 6. Kiểm thử

```bash
python -m pytest tests -q
```
