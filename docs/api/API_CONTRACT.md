# HỢP ĐỒNG TÍCH HỢP API & WEBSOCKET (API CONTRACT)
**Phiên bản:** 1.0 (Cập nhật ngày 10/12/2026)  
**Phụ trách Backend:** Thành viên 2 (Kiền)  
**Đối tượng tích hợp:** Thành viên 1 (Hạ tầng/Nginx), Khoa (Collector), Kiệt (Frontend)

---

## 1. Quy ước dữ liệu, đơn vị và tính toán

### 1.1. Mã mặt hàng, đơn vị và thị trường
* **Vàng thế giới:** `XAU_USD_SPOT` | `unit="oz"` | `currency="USD"` | `market="GLOBAL"` (chỉ có giá Spot nên `buy_price = null`, đưa giá Spot vào `sell_price`).
* **Vàng miếng trong nước:** `SJC_1L`, `DOJI_1L`, `PNJ_1L` | `unit="luong"` | `currency="VND"`.
* **Vàng nhẫn trong nước:** `SJC_1C`, `BTMC_NHAN_1C` | `unit="chi"` | `currency="VND"`.
* **Mã thị trường (`market`):** `VN-HCM`, `VN-HN`, `VN-DN`, `VN-ALL` (nếu niêm yết toàn quốc), `GLOBAL`.
* **Nguyên tắc quy đổi:** Collector giữ nguyên `unit` và `currency` từ nguồn gốc, không tự quy đổi giữa USD/oz và VND/lượng.

### 1.2. Kiểu dữ liệu & Công thức nghiệp vụ
* **Độ chính xác tiền tệ:** Mọi trường giá (`buy_price`, `sell_price`, `spread`) truyền qua JSON dưới dạng **chuỗi thập phân (decimal string)** (ví dụ `"87000000.00"`), tuyệt đối không gửi kiểu `float` thô. Backend lưu trữ và tính toán bằng `NUMERIC(20, 4)` / `Decimal`.
* **Thời gian:** Mọi trường `observed_at`, `collected_at`, `timestamp`, `created_at` sử dụng chuẩn **UTC ISO-8601** (ví dụ `"2026-12-05T06:00:00Z"`).
* **Chênh lệch mua – bán (`spread`):**
  $$\text{spread} = \text{sell\_price} - \text{buy\_price}$$
  Chỉ tính khi `buy_price != null`; nếu `buy_price == null` thì `spread = null`.
* **Phần trăm biến động (`change_percent`):**
  $$\text{change\_percent} = \frac{\text{new\_sell\_price} - \text{old\_sell\_price}}{\text{old\_sell\_price}} \times 100$$
  * Mặc định tính trên `sell_price`.
  * **Định nghĩa `old_sell_price` (Baseline):**
    * Với `comparison_window = "previous"` (mặc định trên bảng giá): Là `sell_price` hợp lệ (`> 0`) gần nhất ngay trước `observed_at` của cùng `(item_code, market, source)`.
    * Với `comparison_window` theo khoảng thời gian (`"15m"`, `"1h"`, `"24h"`, `"7d"`): Là `sell_price` hợp lệ đầu tiên nằm trong cửa sổ `[observed_at - window, observed_at)`.
  * Nếu không tìm thấy baseline hoặc `old_sell_price <= 0`, hệ thống trả `change_percent = null` (thiếu baseline). Kết quả được làm tròn 2 chữ số thập phân ở bước hiển thị API.
* **Chống trùng lặp (Deduplication):** Khóa định danh duy nhất là tổ hợp `source + item_code + market + observed_at` (không gồm `collected_at`). Request gửi lại bản ghi đã tồn tại được đánh dấu `duplicate`, không ghi đè dữ liệu và không kích hoạt lại cảnh báo.
* **Dữ liệu mô phỏng (Replay Demo):** Dữ liệu chạy thử/mô phỏng lịch sử bắt buộc gắn `source = "historical-replay"`. Frontend phải hiển thị nhãn **`DEMO / REPLAY`** rõ ràng để phân biệt với giá thị trường trực tiếp.

---

## 2. Danh sách REST API Endpoints

### 2.1. `POST /api/v1/internal/prices` (Collector → Backend)
Tiếp nhận batch dữ liệu giá đã chuẩn hóa từ Collector.
* **Headers bắt buộc:**
  * `Content-Type: application/json; charset=utf-8`
  * `X-API-Key: <INTERNAL_API_KEY>` (Trả về HTTP `401` nếu thiếu hoặc sai khóa).
* **Request Body:**
```json
{
  "batch_id": "batch_20261205_100004",
  "items": [
    {
      "item_code": "SJC_1L",
      "item_name": "Vàng miếng SJC 1 lượng",
      "market": "VN-HCM",
      "buy_price": "84500000.00",
      "sell_price": "87000000.00",
      "currency": "VND",
      "unit": "luong",
      "source": "sjc-public-xml",
      "observed_at": "2026-12-05T06:00:00Z",
      "collected_at": "2026-12-05T06:00:04Z"
    }
  ]
}
```
* **Response (`200 OK` nếu có ít nhất 1 item hợp lệ/trùng; `422 Unprocessable Entity` nếu toàn bộ batch bị lỗi validation):**
```json
{
  "batch_id": "batch_20261205_100004",
  "total_received": 1,
  "accepted": 1,
  "duplicate": 0,
  "rejected": 0,
  "rejected_details": []
}
```

### 2.2. `GET /api/v1/markets`
Lấy danh sách thị trường và nhóm hàng đang có dữ liệu.
* **Query Params:** `limit` (mặc định `50`, tối đa `200`), `offset` (mặc định `0`).
* **Response (`200 OK`):**
```json
[
  {
    "market": "VN-HCM",
    "category": "gold",
    "item_count": 3
  }
]
```

### 2.3. `GET /api/v1/prices`
Lấy bảng giá mới nhất của các mặt hàng theo từng thị trường.
* **Query Params:** `market`, `item_code`, `q` (tìm theo mã hoặc tên mặt hàng), `page` (mặc định `1`), `limit` (mặc định `20`, tối đa `100`).
* **Response (`200 OK`):**
```json
[
  {
    "item_code": "SJC_1L",
    "item_name": "Vàng miếng SJC 1 lượng",
    "market": "VN-HCM",
    "buy_price": "86500000.0000",
    "sell_price": "89000000.0000",
    "spread": "2500000.0000",
    "currency": "VND",
    "unit": "luong",
    "source": "sjc-public-xml",
    "timestamp": "2026-12-05T06:05:00Z",
    "change_percent": 2.3
  }
]
```

### 2.4. `GET /api/v1/prices/{item_code}/history`
Lấy chuỗi dữ liệu lịch sử phục vụ vẽ biểu đồ (mặc định sắp xếp tăng dần theo thời gian).
* **Path Param:** `item_code` (ví dụ `SJC_1L`).
* **Query Params:** `market`, `from` (ISO-8601), `to` (ISO-8601), `interval`, `limit` (mặc định `500`, tối đa `2000`).
* **Response (`200 OK`):**
```json
[
  {
    "timestamp": "2026-12-05T06:00:00Z",
    "buy_price": "84500000.0000",
    "sell_price": "87000000.0000",
    "currency": "VND",
    "unit": "luong"
  }
]
```

### 2.5. `GET /api/v1/alerts`
Lấy danh sách cảnh báo biến động đã kích hoạt.
* **Query Params:** `status` (`OPEN` / `RESOLVED`), `item_code`, `from`, `to`, `page` (mặc định `1`), `limit` (mặc định `20`).
* **Response (`200 OK`):**
```json
[
  {
    "id": 1,
    "rule_id": 1,
    "item_code": "SJC_1L",
    "old_sell_price": "87000000.0000",
    "new_sell_price": "89000000.0000",
    "change_percent": 2.3,
    "created_at": "2026-12-05T06:05:01Z",
    "status": "OPEN"
  }
]
```

### 2.6. `POST /api/v1/alert-rules` & `GET /api/v1/alert-rules`
Tạo mới hoặc xem danh sách quy tắc cảnh báo.
* **Request Body (`POST`):**
```json
{
  "item_code": "SJC_1L",
  "direction": "BOTH",
  "threshold_pct": "2.0",
  "comparison_window": "previous",
  "cooldown_seconds": 300,
  "enabled": true
}
```
  * `item_code`: Truyền `null` nếu áp dụng quy tắc cho tất cả mặt hàng.
  * `direction`: `"UP"`, `"DOWN"`, hoặc `"BOTH"`.
  * `threshold_pct`: Phần trăm ngưỡng kích hoạt (ví dụ `"2.0"` nghĩa là `2%`).
  * `comparison_window`: `"previous"`, `"15m"`, `"1h"`, `"24h"`, `"7d"`.
* **Response (`201 Created`):** Trả về object rule đã lưu kèm `id`.

### 2.7. `GET /health`
Kiểm tra tình trạng hoạt động của Backend và kết nối cơ sở dữ liệu.
* **Response (`200 OK`):** `{"status": "ok", "api": "up", "database": "up"}`
* **Response (`503 Service Unavailable`):** `{"status": "degraded", "api": "up", "database": "down"}`

---

## 3. Hợp đồng WebSocket (`WS /ws/prices`)

* **URL kết nối:** `ws://<host>/ws/prices` (hoặc `wss://<host>/ws/prices` khi bật TLS trên Nginx).
* **Keepalive / Heartbeat:**
  * Server tự động gửi `{"event": "ping", "timestamp": "..."}` mỗi **25 giây** nếu kênh nhàn rỗi để tránh Nginx ngắt kết nối.
  * Client có thể gửi chuỗi `"ping"` hoặc JSON `{"type": "ping"}` để nhận lại `{"event": "pong", "timestamp": "..."}`.
* **Quy tắc Reconnect phía Frontend:** Khi kết nối bị ngắt (`onclose`), Frontend tự động kết nối lại theo cơ chế **exponential backoff** (`1s → 2s → 4s → 8s → tối đa 30s`) và gọi lại `GET /api/v1/prices` + `GET /api/v1/alerts` ngay sau khi nối lại để đồng bộ các sự kiện có thể bị lỡ trong lúc rớt mạng.

### 3.1. Sự kiện `price.updated`
Phát ngay sau khi Backend lưu thành công bản ghi giá mới:
```json
{
  "event": "price.updated",
  "data": {
    "item_code": "SJC_1L",
    "market": "VN-HCM",
    "buy_price": "86500000.00",
    "sell_price": "89000000.00",
    "spread": "2500000.00",
    "change_percent": 2.3,
    "source": "sjc-public-xml",
    "timestamp": "2026-12-05T06:05:00Z"
  }
}
```

### 3.2. Sự kiện `alert.created`
Phát ngay sau khi một quy tắc cảnh báo bị vượt ngưỡng (và không nằm trong `cooldown_seconds`):
```json
{
  "event": "alert.created",
  "data": {
    "alert_id": "al_0001",
    "item_code": "SJC_1L",
    "old_sell_price": "87000000.00",
    "new_sell_price": "89000000.00",
    "change_percent": 2.3,
    "direction": "UP",
    "created_at": "2026-12-05T06:05:01Z"
  }
}
```