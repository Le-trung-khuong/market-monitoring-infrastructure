# Khảo sát & Lựa chọn Nguồn Dữ liệu Giá Vàng (Thành viên 4 – Khoa)

Ngày khảo sát và kiểm chứng thực tế: **2026-12-10** (UTC+7 / UTC).

---

## 1. Bảng khảo sát tổng hợp nguồn dữ liệu

### Nguồn 1 (Chính – Việt Nam): `vang.today`

| Trường | Nội dung chi tiết |
| :--- | :--- |
| **Source name / URL** | `vang.today` — Endpoint: `https://www.vang.today/api/prices` · Tài liệu chính thức: `https://www.vang.today/api` |
| **Access method** | REST API công khai trả về JSON (`GET`, `Content-Type: application/json; charset=utf-8`), không cần API key |
| **Fields cung cấp** | Root: `success`, `timestamp` (Unix epoch giây), `time`, `date`, `count`, `prices{}`.<br>Mỗi item trong `prices`: `name`, `buy`, `sell`, `change_buy`, `change_sell`, `currency`. |
| **Mapping sang Schema chuẩn** | - `SJL1L10` (`SJC 9999`) → `item_code="SJC_1L"`, `market="VN-ALL"`, `currency="VND"`, `unit="luong"`<br>- `DOHNL` (`DOJI Hanoi`) → `item_code="DOJI_1L"`, `market="VN-HN"`, `currency="VND"`, `unit="luong"`<br>- `DOHCML` (`DOJI HCM`) → `item_code="DOJI_1L"`, `market="VN-HCM"`, `currency="VND"`, `unit="luong"`<br>- `PQHNVM` (`PNJ Hanoi`) → `item_code="PNJ_1L"`, `market="VN-HN"`, `currency="VND"`, `unit="luong"`<br>- `observed_at`: chuyển đổi từ root `timestamp` sang UTC ISO-8601 (`...Z`)<br>- `source`: `"vang-today"` |
| **Update interval** | Theo tài liệu của `vang.today`: cập nhật mỗi **5 phút** (`refreshed every 5 minutes`).<br>Kiểm tra thực tế ngày 2026-12-10: lúc `11:57:52Z` trả về `timestamp=1796902204` (`18:30:04+07:00`); lúc `12:32:35Z` trả về `timestamp=1796905803` (`19:30:03+07:00`). |
| **Limits / terms** | Miễn phí, không yêu cầu API key, cho phép sử dụng cho ứng dụng theo dõi giá vàng phi thương mại/học thuật; sử dụng hợp lý, không gửi request dày đặc gây quá tải máy chủ. |
| **Known limitations** | 1. **Đơn vị niêm yết nội địa là lượng (`tael`/`luong`)**: Các mã vàng nhẫn trên `vang.today` (`SJ9999`, `BT9999NTT`, `PQHN24NTT`) hiện niêm yết ở mức ~132–136 triệu VND/lượng nên Collector **không tự quy đổi hay gán sai** sang mã chỉ (`SJC_1C`, `BTMC_NHAN_1C`).<br>2. **Một số khu vực không tách riêng SJC/PNJ HCM**: Ví dụ `SJL1L10` là giá chung (`VN-ALL`), không tự gắn thành `VN-HCM` hoặc `VN-DN` nếu nguồn không tách.<br>3. **Độ trễ quan sát**: ~2–5 phút do cập nhật theo chu kỳ 5 phút.<br>4. Là nguồn tổng hợp bên thứ ba, dùng cho mục đích học thuật/demo; không phải API trực tiếp từ ngân hàng/doanh nghiệp niêm yết gốc. |

---

### Nguồn 2 (Chính – Quốc tế XAU/USD): `gold-api.com`

| Trường | Nội dung chi tiết |
| :--- | :--- |
| **Source name / URL** | `Gold-API` — Endpoint: `https://api.gold-api.com/price/XAU` · Trang chủ/Tài liệu: `https://gold-api.com` |
| **Access method** | REST API công khai trả về JSON (`GET`, `Content-Type: application/json`), không cần API key cho endpoint live `/price/XAU` |
| **Fields cung cấp** | `currency` (`"USD"`), `currencySymbol`, `exchangeRate`, `name` (`"Gold"`), `price` (số thực, giá Spot 1 troy ounce), `symbol` (`"XAU"`), `updatedAt` (UTC ISO-8601), `updatedAtReadable`. |
| **Mapping sang Schema chuẩn** | - `item_code`: `"XAU_USD_SPOT"`<br>- `item_name`: `"Vàng thế giới Spot"`<br>- `market`: `"GLOBAL"`<br>- `buy_price`: `null` (nguồn chỉ trả một mức Spot theo đúng quy ước hợp đồng)<br>- `sell_price`: làm tròn `Decimal` 2 chữ số thập phân từ `price` (VD: `3781.379883` → `"3781.38"`)<br>- `currency`: `"USD"`<br>- `unit`: `"oz"` (troy ounce)<br>- `observed_at`: từ `updatedAt` chuẩn hóa UTC ISO-8601 (`...Z`)<br>- `source`: `"gold-api"` |
| **Update interval** | Theo tài liệu: tối đa 30 giây/lần. **Tuy nhiên kiểm tra thực tế ngày 2026-12-10** lúc `11:57:54Z` và `12:32:35Z` đều ghi nhận `updatedAt = "2026-12-10T06:58:08Z"` (`"updatedAtReadable": "5 hour(s) ago"`). |
| **Limits / terms** | Gói miễn phí không cần key cho `/price/XAU`: giới hạn công bố tối đa 6 requests/giây (áp dụng điều khoản chống spam/abuse; spam nhanh có thể bị chặn IP). Các endpoint lịch sử/OHLC yêu cầu đăng ký tài khoản (10 req/giờ ở gói Free) nhưng Collector chỉ dùng `/price/XAU`. |
| **Known limitations** | 1. **Chỉ có 1 mức giá Spot**: Không có giá bid/ask hai chiều, do đó `buy_price` luôn là `null` và `spread` không tính được.<br>2. **Độ trễ cập nhật thực tế cao hơn tài liệu**: Quan sát thực tế cho thấy `updatedAt` có thể trễ vài giờ (`~5.5 giờ` tại thời điểm kiểm tra). Nhờ khóa chống trùng `source + item_code + market + observed_at` ở Backend, các lần polling lặp lại khi `updatedAt` chưa đổi sẽ không tạo bản ghi trùng.<br>3. Không tự quy đổi sang VND/lượng vì không có nguồn tỷ giá USD/VND chính thức được nhóm phê duyệt trong hợp đồng. |

---

## 2. Các nguồn khác đã khảo sát nhưng không chọn làm nguồn chính

| Nguồn kiểm tra | URL đã thử | Kết quả thực tế (2026-12-10) | Lý do không chọn / Ghi chú |
| :--- | :--- | :--- | :--- |
| **SJC Official XML** | `https://sjc.com.vn/xml/tygiavang.xml` | `HTTP 403` (`challenges.cloudflare.com`) | Bị Cloudflare chống bot chặn request tự động từ script/server; tuân thủ nguyên tắc không vượt cơ chế bảo vệ. |
| **BTMC API** | `http://api.btmc.vn/api/BTMCAPI/getpricebtmc?...` | `ConnectTimeout` (timed out) | Máy chủ không phản hồi trong thời gian chờ 10s, thiếu độ ổn định cho collector tự động. |
| **GoldPrice.org** | `https://data-asg.goldprice.org/dbXRates/USD` | `HTTP 403 Forbidden` | Từ chối truy cập từ HTTP client tự động, không có tài liệu public API chính thức. |
| **Swissquote Public Feed** | `https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD` | `HTTP 200 JSON` (có `bid`/`ask` và `ts` sát thời gian thực) | Được ghi nhận là nguồn tham khảo dự phòng; không chọn làm nguồn mặc định vì đây là feed nội bộ widget theo broker profile chứ không phải REST API tài liệu công khai như `gold-api.com`. |

---

## 3. Căn cứ chọn chu kỳ chạy (Schedule) & Khai báo độ trễ minh bạch

1. **Chu kỳ `systemd` timer đề xuất:** **5 phút / lần** (`OnUnitActiveSec=5min`).
   - `vang.today` cập nhật 5 phút/lần: chạy mỗi 5 phút khớp đúng nhịp đổi giá của nguồn, tránh bỏ sót nhịp biến động mà cũng không gửi request dư thừa.
   - `gold-api.com`: 5 phút/lần = **12 request/giờ** (~288 request/ngày), hoàn toàn nằm rất xa dưới ngưỡng rate limit của nhà cung cấp và không gây spam.
   - Khi một nguồn gặp lỗi mạng / `HTTP 5xx` / `HTTP 429`, Collector chỉ retry tối đa 3 lần (có backoff / tôn trọng `Retry-After`) trong một lần chạy `--once`, không lặp vô hạn.
2. **Minh bạch về khái niệm "Realtime":**
   - Hệ thống **không phải realtime tuyệt đối ở cấp mili-giây** đối với nguồn giá gốc: độ trễ dữ liệu phụ thuộc trực tiếp vào tần suất cập nhật của nguồn (`vang.today` ~2–5 phút; `gold-api.com` có lúc trễ vài giờ theo `updatedAt`).
   - WebSocket (`WS /ws/prices`) ở Backend giúp **đẩy ngay lập tức tới Dashboard** ngay tại thời điểm Collector vừa thu thập và Backend tiếp nhận bản ghi mới, nhưng **không làm nguồn bên ngoài cập nhật giá nhanh hơn**.
   - Để demo kịch bản biến động giá tức thời phục vụ bảo vệ mà không làm sai lệch dữ liệu thật, sử dụng chế độ `--replay fixtures/gold_spike_sample.json` với `source="historical-replay"`.

---

## 4. Thông tin bàn giao cho Thành viên 1 (triển khai `systemd` trên Ubuntu Server 22.04)

| Hạng mục | Giá trị bàn giao |
| :--- | :--- |
| **WorkingDirectory** | `/opt/market-monitor/collector` (hoặc đường dẫn deploy repo thực tế + `/collector`) |
| **EnvironmentFile** | `/opt/market-monitor/collector/.env` (tạo từ `.env.example`, quyền `chmod 600`, không commit Git) |
| **Command (`ExecStart`)** | `/opt/market-monitor/collector/.venv/bin/python /opt/market-monitor/collector/main.py --once` |
| **User khuyến nghị** | User dịch vụ không đặc quyền (VD: `collector` hoặc `marketdata`) |
| **Timer khuyến nghị** | `Type=oneshot` cho `.service`; `.timer` chạy `OnBootSec=1min`, `OnUnitActiveSec=5min` |
| **Exit codes** | `0`: Thu thập và gửi Backend thành công tất cả nguồn.<br>`1`: Lỗi nghiêm trọng (thiếu cấu hình/token, không gửi được vào Backend, tất cả nguồn đều lỗi hoặc không có bản ghi hợp lệ).<br>`2`: Thành công một phần (ít nhất 1 nguồn gửi thành công, nhưng có nguồn khác bị lỗi trong chu kỳ). |
| **Logging** | Ghi ra `stdout`/`stderr` chuẩn Linux để `systemd`/`journald` tự thu nhận (`journalctl -u market-collector.service`); không bao giờ in `INTERNAL_API_TOKEN` hay API key ra log. |
