# Mẫu Dữ liệu Raw → Normalized & Quy ước Ánh xạ (Mapping)

Tài liệu này dùng để đối chiếu trực tiếp dữ liệu thô lấy từ API thật với payload JSON chuẩn gửi tới Backend (`POST /api/v1/internal/prices`).

---

## 1. Nguồn Việt Nam (`vang.today` → `source: "vang-today"`)

### 1.1. Raw Response thực tế (trích từ `collector/fixtures/vang_today_raw_sample.json`)

```json
{
  "success": true,
  "timestamp": 1796905803,
  "time": "19:30",
  "date": "2026-12-10",
  "count": 12,
  "prices": {
    "SJL1L10": {
      "name": "SJC 9999",
      "buy": 132500000,
      "sell": 136500000,
      "currency": "VND"
    },
    "DOHNL": {
      "name": "DOJI Hanoi",
      "buy": 132500000,
      "sell": 136500000,
      "currency": "VND"
    },
    "DOHCML": {
      "name": "DOJI HCM",
      "buy": 132500000,
      "sell": 136500000,
      "currency": "VND"
    },
    "PQHNVM": {
      "name": "PNJ Hanoi",
      "buy": 132500000,
      "sell": 136500000,
      "currency": "VND"
    }
  }
}
```

### 1.2. Bảng ánh xạ trường

| Raw Key | `item_code` | `item_name` | `market` | `currency` | `unit` | Ghi chú |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SJL1L10` | `SJC_1L` | `Vàng miếng SJC 1 lượng` | `VN-ALL` | `VND` | `luong` | Nguồn không tách TP.HCM/HN cho `SJL1L10`, dùng `VN-ALL`. |
| `DOHNL` | `DOJI_1L` | `Vàng miếng DOJI Hà Nội 1 lượng` | `VN-HN` | `VND` | `luong` | Khu vực Hà Nội theo tên nguồn `DOJI Hanoi`. |
| `DOHCML` | `DOJI_1L` | `Vàng miếng DOJI TP.HCM 1 lượng` | `VN-HCM` | `VND` | `luong` | Khu vực TP.HCM theo tên nguồn `DOJI HCM`. |
| `PQHNVM` | `PNJ_1L` | `Vàng miếng PNJ Hà Nội 1 lượng` | `VN-HN` | `VND` | `luong` | Khu vực Hà Nội theo tên nguồn `PNJ Hanoi`. |

*Các mã khác trong response (`SJ9999`, `BT9999NTT`, `PQHN24NTT`, `BTSJC`, `VIETTINMSJC`, `VNGSJC`, `DOJINHTV`, `XAUUSD`) không nằm trong bảng ánh xạ này để tránh trùng nguồn `XAU_USD_SPOT` hoặc gán nhầm đơn vị `luong` thành `chi`.*

---

## 2. Nguồn Quốc tế (`api.gold-api.com` → `source: "gold-api"`)

### 2.1. Raw Response thực tế (trích từ `collector/fixtures/gold_api_raw_sample.json`)

```json
{
  "currency": "USD",
  "currencySymbol": "$",
  "exchangeRate": 1.0,
  "name": "Gold",
  "price": 3781.379883,
  "symbol": "XAU",
  "updatedAt": "2026-12-10T06:58:08Z",
  "updatedAtReadable": "5 hour(s) ago"
}
```

### 2.2. Quy tắc chuẩn hóa

- `item_code`: `"XAU_USD_SPOT"`
- `item_name`: `"Vàng thế giới Spot"`
- `market`: `"GLOBAL"`
- `buy_price`: `null` (vì API chỉ cung cấp giá Spot đơn)
- `sell_price`: `"3781.38"` (`Decimal("3781.379883")` làm tròn `ROUND_HALF_UP` về 2 chữ số thập phân)
- `currency`: `"USD"`
- `unit`: `"oz"`
- `observed_at`: `"2026-12-10T06:58:08Z"` (lấy từ `updatedAt`, kiểm tra hợp lệ UTC ISO-8601)

---

## 3. Payload Batch chuẩn gửi Backend (`POST /api/v1/internal/prices`)

```json
{
  "batch_id": "batch_20261210_123235",
  "items": [
    {
      "item_code": "SJC_1L",
      "item_name": "Vàng miếng SJC 1 lượng",
      "market": "VN-ALL",
      "buy_price": "132500000.00",
      "sell_price": "136500000.00",
      "currency": "VND",
      "unit": "luong",
      "source": "vang-today",
      "observed_at": "2026-12-10T12:30:03Z",
      "collected_at": "2026-12-10T12:32:35Z"
    },
    {
      "item_code": "DOJI_1L",
      "item_name": "Vàng miếng DOJI Hà Nội 1 lượng",
      "market": "VN-HN",
      "buy_price": "132500000.00",
      "sell_price": "136500000.00",
      "currency": "VND",
      "unit": "luong",
      "source": "vang-today",
      "observed_at": "2026-12-10T12:30:03Z",
      "collected_at": "2026-12-10T12:32:35Z"
    },
    {
      "item_code": "DOJI_1L",
      "item_name": "Vàng miếng DOJI TP.HCM 1 lượng",
      "market": "VN-HCM",
      "buy_price": "132500000.00",
      "sell_price": "136500000.00",
      "currency": "VND",
      "unit": "luong",
      "source": "vang-today",
      "observed_at": "2026-12-10T12:30:03Z",
      "collected_at": "2026-12-10T12:32:35Z"
    },
    {
      "item_code": "PNJ_1L",
      "item_name": "Vàng miếng PNJ Hà Nội 1 lượng",
      "market": "VN-HN",
      "buy_price": "132500000.00",
      "sell_price": "136500000.00",
      "currency": "VND",
      "unit": "luong",
      "source": "vang-today",
      "observed_at": "2026-12-10T12:30:03Z",
      "collected_at": "2026-12-10T12:32:35Z"
    },
    {
      "item_code": "XAU_USD_SPOT",
      "item_name": "Vàng thế giới Spot",
      "market": "GLOBAL",
      "buy_price": null,
      "sell_price": "3781.38",
      "currency": "USD",
      "unit": "oz",
      "source": "gold-api",
      "observed_at": "2026-12-10T06:58:08Z",
      "collected_at": "2026-12-10T12:32:35Z"
    }
  ]
}
```

---

## 4. Dữ liệu Replay Demo (`--replay fixtures/gold_spike_sample.json`)

- Toàn bộ bản ghi phát lại từ fixture được ép `source = "historical-replay"` trong quá trình chuẩn hóa trước khi gửi Backend.
- Khóa chống trùng ở Backend sử dụng `source + item_code + market + observed_at`, do đó dữ liệu mô phỏng biến động luôn tách biệt hoàn toàn khỏi `source="vang-today"` và `source="gold-api"` trong cơ sở dữ liệu.
- Không đưa `collected_at` vào khóa chống trùng vì mỗi lần chạy lại (`--once` hoặc retry) sẽ tạo `collected_at` mới.
