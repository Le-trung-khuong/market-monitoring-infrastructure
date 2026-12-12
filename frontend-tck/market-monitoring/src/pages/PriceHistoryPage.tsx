import { useState, useEffect, useMemo } from 'react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import {
  type PriceItem,
  type PriceHistoryPoint,
  fetchPriceHistory,
  formatMoney,
  formatUnit,
  formatDateTime,
  formatShortTime,
} from '../api/client'

interface Props {
  prices: PriceItem[]
}

const DEFAULT_ITEMS = [
  { item_code: 'SJC_1L', item_name: 'Vàng miếng SJC', currency: 'VND', unit: 'luong' },
  { item_code: 'DOJI_1L', item_name: 'Vàng miếng DOJI', currency: 'VND', unit: 'luong' },
  { item_code: 'PNJ_1L', item_name: 'Vàng miếng PNJ', currency: 'VND', unit: 'luong' },
  { item_code: 'BTMC_NHAN_1C', item_name: 'Vàng nhẫn BTMC', currency: 'VND', unit: 'chi' },
  { item_code: 'XAU_USD_SPOT', item_name: 'Vàng thế giới', currency: 'USD', unit: 'oz' },
]

export default function PriceHistoryPage({ prices }: Props) {
  const catalog = prices.length > 0 ? prices : DEFAULT_ITEMS
  const [code, setCode] = useState(catalog[0].item_code)
  const [range, setRange] = useState('7d')
  const [history, setHistory] = useState<PriceHistoryPoint[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const currentMeta = catalog.find((p) => p.item_code === code) ?? catalog[0]
  const unitLabel = formatUnit(currentMeta.unit, currentMeta.currency)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    fetchPriceHistory(code, range)
      .then((points) => {
        if (!cancelled) setHistory(points)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Không tải được lịch sử giá.')
          setHistory([])
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [code, range])

  const chartData = useMemo(
    () =>
      history.map((h) => ({
        time: formatShortTime(h.observed_at),
        price: h.sell_price,
      })),
    [history],
  )

  const values = history.map((d) => d.sell_price)
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 0
  const avg = values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0

  return (
    <>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Phân tích lịch sử giá</h2>
            <p>Truy vấn trực tiếp từ GET /api/v1/prices/{code}/history</p>
          </div>
          <span className="live-badge">{history.length} BẢN GHI</span>
        </div>
        <div className="filters">
          <select value={code} onChange={(e) => setCode(e.target.value)}>
            {catalog.map((p) => (
              <option key={p.item_code} value={p.item_code}>
                {p.item_name} ({p.item_code})
              </option>
            ))}
          </select>
          <select value={range} onChange={(e) => setRange(e.target.value)}>
            <option value="24h">24 giờ qua</option>
            <option value="7d">7 ngày qua</option>
            <option value="30d">30 ngày qua</option>
          </select>
        </div>
      </section>

      {error && <div className="notice error-notice">{error}</div>}

      <div className="history-stats">
        {[
          ['Giá thấp nhất', min],
          ['Giá cao nhất', max],
          ['Giá trung bình', avg],
        ].map(([label, value]) => (
          <div className="stat" key={String(label)}>
            <p>{label}</p>
            <h2 className="gold">
              {values.length ? formatMoney(Number(value), currentMeta.currency) : '—'}
            </h2>
            <span>{unitLabel}</span>
          </div>
        ))}
      </div>

      <section className="panel">
        <h2>{currentMeta.item_name}</h2>
        <p>Giá bán / Spot · {unitLabel}</p>
        <div className="chart" style={{ height: 350 }}>
          {loading ? (
            <p className="empty">Đang tải dữ liệu lịch sử từ Backend...</p>
          ) : chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="historyGold" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#e9b949" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#e9b949" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#263143" strokeDasharray="4 4" vertical={false} />
                <XAxis dataKey="time" stroke="#8290a7" />
                <YAxis
                  domain={['auto', 'auto']}
                  width={100}
                  stroke="#8290a7"
                  tickFormatter={(v) => formatMoney(Number(v), currentMeta.currency)}
                />
                <Tooltip
                  contentStyle={{
                    background: '#172131',
                    border: '1px solid #344155',
                    borderRadius: 10,
                  }}
                  formatter={(v) => [
                    `${formatMoney(Number(v ?? 0), currentMeta.currency)} ${unitLabel}`,
                    'Giá bán',
                  ]}
                />
                <Area
                  type="monotone"
                  dataKey="price"
                  stroke="#e9b949"
                  strokeWidth={3}
                  fill="url(#historyGold)"
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <p className="empty">Chưa có dữ liệu lịch sử cho mặt hàng này trong khoảng thời gian đã chọn.</p>
          )}
        </div>
      </section>

      <section className="panel">
        <h2>Chi tiết các mốc ghi nhận</h2>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Thời gian ghi nhận</th>
                <th>Giá mua</th>
                <th>Giá bán</th>
                <th>Đơn vị</th>
                <th>Nguồn</th>
              </tr>
            </thead>
            <tbody>
              {[...history].reverse().map((d, idx) => (
                <tr key={`${d.observed_at}-${idx}`}>
                  <td>{formatDateTime(d.observed_at)}</td>
                  <td>{formatMoney(d.buy_price, currentMeta.currency)}</td>
                  <td className="gold">{formatMoney(d.sell_price, currentMeta.currency)}</td>
                  <td>{unitLabel}</td>
                  <td>
                    <span className="demo">{d.source}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && history.length === 0 && (
            <p className="empty">Không có bản ghi lịch sử nào.</p>
          )}
        </div>
      </section>
    </>
  )
}