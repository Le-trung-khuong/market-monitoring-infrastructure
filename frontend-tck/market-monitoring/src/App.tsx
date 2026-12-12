import { useState, useEffect, useCallback, useMemo } from 'react'
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  History,
  BellRing,
  Settings,
  Gem,
  ArrowUpRight,
  ArrowDownRight,
  RefreshCw,
  Globe,
  Search,
} from 'lucide-react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import PriceHistoryPage from './pages/PriceHistoryPage'
import AlertsPage from './pages/AlertsPage'
import AlertRulesPage from './pages/AlertRulesPage'
import {
  type PriceItem,
  type PriceHistoryPoint,
  type AlertItem,
  type WsIncomingMessage,
  checkBackendHealth,
  fetchLatestPrices,
  fetchPriceHistory,
  fetchAlerts,
  buildWsUrl,
  normalizePriceItem,
  normalizeAlertItem,
  formatMoney,
  formatUnit,
  formatDateTime,
  formatShortTime,
} from './api/client'
import './index.css'

const menus = [
  { name: 'Tổng quan', icon: LayoutDashboard },
  { name: 'Giá thị trường', icon: ChartNoAxesCombined },
  { name: 'Lịch sử giá', icon: History },
  { name: 'Cảnh báo', icon: BellRing },
  { name: 'Quy tắc cảnh báo', icon: Settings },
]

function App() {
  const [page, setPage] = useState('Tổng quan')
  const [prices, setPrices] = useState<PriceItem[]>([])
  const [sjcHistory, setSjcHistory] = useState<PriceHistoryPoint[]>([])
  const [unreadAlerts, setUnreadAlerts] = useState(0)
  const [liveAlertBanner, setLiveAlertBanner] = useState<AlertItem | null>(null)

  const [apiOnline, setApiOnline] = useState<boolean | null>(null)
  const [wsConnected, setWsConnected] = useState(false)
  const [loading, setLoading] = useState(true)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [updated, setUpdated] = useState<Date>(new Date())

  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('default')
  const [tablePage, setTablePage] = useState(1)
  const [market, setMarket] = useState('ALL')
  const [range, setRange] = useState<'24h' | '7d'>('7d')

  const loadDashboardData = useCallback(async () => {
    try {
      setErrorMsg(null)
      const [healthy, latestPrices, historyPoints, alertsList] = await Promise.all([
        checkBackendHealth(),
        fetchLatestPrices(),
        fetchPriceHistory('SJC_1L', range).catch(() => []),
        fetchAlerts().catch(() => []),
      ])

      setApiOnline(healthy)
      setPrices(latestPrices)
      setSjcHistory(historyPoints)
      setUnreadAlerts(alertsList.filter((a) => !a.is_read).length)
      setUpdated(new Date())
    } catch (err) {
      setApiOnline(false)
      setErrorMsg(err instanceof Error ? err.message : 'Không thể kết nối tới Backend.')
    } finally {
      setLoading(false)
    }
  }, [range])

  useEffect(() => {
    void loadDashboardData()
  }, [loadDashboardData])

  useEffect(() => {
    let ws: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null
    let disposed = false

    const connectWs = () => {
      if (disposed) return
      try {
        ws = new WebSocket(buildWsUrl('/ws/prices'))

        ws.onopen = () => {
          if (!disposed) {
            setWsConnected(true)
            setApiOnline(true)
          }
        }

        ws.onmessage = (event: MessageEvent<string>) => {
          if (disposed) return
          try {
            const msg = JSON.parse(event.data) as WsIncomingMessage
            if (msg.event === 'ping' || msg.event === 'connected') {
              setWsConnected(true)
              return
            }

            if (msg.event === 'price.updated') {
              const rawItems = Array.isArray(msg.items)
                ? msg.items
                : Array.isArray(msg.data)
                  ? msg.data
                  : msg.data
                    ? [msg.data]
                    : msg.item
                      ? [msg.item]
                      : []

              if (rawItems.length > 0) {
                const incoming = rawItems.map((x) =>
                  normalizePriceItem(x as Record<string, unknown>),
                )
                setPrices((prev) => {
                  const map = new Map(prev.map((p) => [p.item_code, p]))
                  for (const item of incoming) {
                    map.set(item.item_code, item)
                  }
                  return Array.from(map.values())
                })
                setUpdated(new Date())
              } else {
                void loadDashboardData()
              }
              return
            }

            if (msg.event === 'alert.triggered') {
              const rawAlert = (msg.alert ?? msg.data ?? msg) as Record<string, unknown>
              const normalized = normalizeAlertItem(rawAlert)
              setLiveAlertBanner(normalized)
              setUnreadAlerts((c) => c + 1)
            }
          } catch {
            // Bỏ qua frame không phải JSON
          }
        }

        ws.onclose = () => {
          if (!disposed) {
            setWsConnected(false)
            reconnectTimer = setTimeout(connectWs, 3000)
          }
        }

        ws.onerror = () => {
          ws?.close()
        }
      } catch {
        if (!disposed) {
          setWsConnected(false)
          reconnectTimer = setTimeout(connectWs, 3000)
        }
      }
    }

    connectWs()

    return () => {
      disposed = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      ws?.close()
    }
  }, [loadDashboardData])

  const filtered = useMemo(() => {
    return prices.filter(
      (p) =>
        (p.item_name + p.item_code).toLowerCase().includes(search.toLowerCase()) &&
        (market === 'ALL' || p.market === market),
    )
  }, [prices, search, market])

  const sorted = useMemo(() => {
    return [...filtered].sort((a, b) => {
      if ((sort === 'high' || sort === 'low') && a.unit !== b.unit) {
        return a.unit.localeCompare(b.unit)
      }
      if (sort === 'high') return b.sell_price - a.sell_price
      if (sort === 'low') return a.sell_price - b.sell_price
      if (sort === 'change') return b.change_percent - a.change_percent
      return 0
    })
  }, [filtered, sort])

  const totalPages = Math.max(1, Math.ceil(sorted.length / 5))
  const currentPage = Math.min(tablePage, totalPages)
  const visiblePrices = sorted.slice((currentPage - 1) * 5, currentPage * 5)

  const sjcItem = prices.find((p) => p.item_code === 'SJC_1L') ?? prices[0]
  const spotItem = prices.find((p) => p.item_code === 'XAU_USD_SPOT')

  const stats = [
    {
      label: sjcItem ? `${sjcItem.item_name} · Giá bán` : 'Vàng SJC · Giá bán',
      value: sjcItem ? `${formatMoney(sjcItem.sell_price, sjcItem.currency)} ₫` : 'Chưa có dữ liệu',
      detail: sjcItem
        ? `${sjcItem.change_percent >= 0 ? '↑' : '↓'} ${Math.abs(sjcItem.change_percent).toFixed(2)}%`
        : 'Đang chờ Collector',
      color: !sjcItem || sjcItem.change_percent >= 0 ? 'green' : 'red',
    },
    {
      label: 'Vàng thế giới · Spot',
      value: spotItem ? `$${formatMoney(spotItem.sell_price, 'USD')}` : 'Chưa có dữ liệu',
      detail: spotItem
        ? `${spotItem.change_percent >= 0 ? '↑' : '↓'} ${Math.abs(spotItem.change_percent).toFixed(2)}%`
        : 'XAU_USD_SPOT',
      color: !spotItem || spotItem.change_percent >= 0 ? 'green' : 'red',
    },
    {
      label: 'Mặt hàng theo dõi',
      value: String(prices.length).padStart(2, '0'),
      detail: 'Dữ liệu từ PostgreSQL',
      color: 'gold',
    },
    {
      label: 'Cảnh báo chưa đọc',
      value: String(unreadAlerts).padStart(2, '0'),
      detail: wsConnected ? 'WebSocket Real-time' : 'Đồng bộ REST API',
      color: unreadAlerts > 0 ? 'red' : 'gold',
    },
  ]

  const chartData = useMemo(() => {
    if (sjcHistory.length > 0) {
      return sjcHistory.map((pt) => ({
        time: formatShortTime(pt.observed_at),
        price: Number((pt.sell_price / 1_000_000).toFixed(3)),
      }))
    }
    if (sjcItem) {
      return [
        {
          time: formatShortTime(sjcItem.observed_at),
          price: Number((sjcItem.sell_price / 1_000_000).toFixed(3)),
        },
      ]
    }
    return []
  }, [sjcHistory, sjcItem])

  const chart = (
    <section className="panel chart-panel">
      <div className="panel-heading">
        <div>
          <h2>Biến động giá {sjcItem?.item_name ?? 'vàng SJC'}</h2>
          <p>Giá bán · Triệu VND/lượng (Dữ liệu thực từ Backend)</p>
        </div>
        <div className="ranges">
          {(
            [
              ['24h', '24 giờ'],
              ['7d', '7 ngày'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              className={range === key ? 'selected' : ''}
              onClick={() => setRange(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="chart-value">
        {sjcItem ? formatMoney(sjcItem.sell_price, sjcItem.currency) : '—'}{' '}
        <small>{sjcItem?.currency ?? 'VND'}</small>
      </div>
      <div className={!sjcItem || sjcItem.change_percent >= 0 ? 'green' : 'red'}>
        {sjcItem
          ? `${sjcItem.change_percent >= 0 ? '↑' : '↓'} ${Math.abs(sjcItem.change_percent).toFixed(2)}% · Nguồn: ${sjcItem.source}`
          : 'Đang chờ bản ghi giá đầu tiên từ Collector'}
      </div>
      <div className="chart">
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="goldGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#e9b949" stopOpacity={0.3} />
                  <stop offset="100%" stopColor="#e9b949" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#263143" strokeDasharray="4 4" vertical={false} />
              <XAxis dataKey="time" stroke="#8290a7" axisLine={false} tickLine={false} />
              <YAxis
                domain={['auto', 'auto']}
                stroke="#8290a7"
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: '#172131',
                  border: '1px solid #344155',
                  borderRadius: 12,
                }}
                formatter={(v) => [`${Number(v ?? 0).toLocaleString('vi-VN')} triệu VND/lượng`, 'Giá bán']}
              />
              <Area
                type="monotone"
                dataKey="price"
                stroke="#e9b949"
                strokeWidth={3}
                fill="url(#goldGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <p className="empty">Chưa có dữ liệu lịch sử để vẽ biểu đồ.</p>
        )}
      </div>
    </section>
  )

  const table = (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>Bảng giá thị trường</h2>
          <p>Dữ liệu trực tiếp từ Collector & Backend API</p>
        </div>
        <span className={wsConnected ? 'live-badge' : 'demo'}>
          {wsConnected ? 'LIVE WS' : 'REST API'}
        </span>
      </div>
      <div className="filters">
        <div className="search">
          <Search size={17} />
          <input
            placeholder="Tìm kiếm mặt hàng..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setTablePage(1)
            }}
          />
        </div>
        <select
          value={market}
          onChange={(e) => {
            setMarket(e.target.value)
            setTablePage(1)
          }}
        >
          <option value="ALL">Tất cả thị trường</option>
          <option value="VN-HCM">TP. Hồ Chí Minh</option>
          <option value="VN-HN">Hà Nội</option>
          <option value="GLOBAL">Thế giới</option>
        </select>
        <select
          value={sort}
          onChange={(e) => {
            setSort(e.target.value)
            setTablePage(1)
          }}
        >
          <option value="default">Mặc định</option>
          <option value="high">Giá bán giảm dần</option>
          <option value="low">Giá bán tăng dần</option>
          <option value="change">Biến động giảm dần</option>
        </select>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Mặt hàng</th>
              <th>Thị trường</th>
              <th>Giá mua</th>
              <th>Giá bán</th>
              <th>Biến động</th>
              <th>Nguồn & Cập nhật</th>
            </tr>
          </thead>
          <tbody>
            {visiblePrices.map((p) => (
              <tr key={p.item_code}>
                <td>
                  <strong>{p.item_name}</strong>
                  <small>{p.item_code}</small>
                </td>
                <td>{p.market}</td>
                <td>
                  {formatMoney(p.buy_price, p.currency)}
                  <small>{formatUnit(p.unit, p.currency)}</small>
                </td>
                <td className="gold">
                  {formatMoney(p.sell_price, p.currency)}
                  <small>{formatUnit(p.unit, p.currency)}</small>
                </td>
                <td>
                  <span className={p.change_percent >= 0 ? 'green trend' : 'red trend'}>
                    {p.change_percent >= 0 ? (
                      <ArrowUpRight size={16} />
                    ) : (
                      <ArrowDownRight size={16} />
                    )}
                    {p.change_percent.toFixed(2)}%
                  </span>
                </td>
                <td>
                  <span className="demo">{p.source}</span>
                  <small>{formatDateTime(p.observed_at)}</small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="pagination">
          <span>{filtered.length} mặt hàng</span>
          <button
            disabled={currentPage <= 1}
            onClick={() => setTablePage(currentPage - 1)}
          >
            Trước
          </button>
          <span>
            {currentPage}/{totalPages}
          </span>
          <button
            disabled={currentPage >= totalPages}
            onClick={() => setTablePage(currentPage + 1)}
          >
            Sau
          </button>
        </div>
        {!loading && !filtered.length && (
          <p className="empty">
            Chưa có dữ liệu giá phù hợp. Hãy kiểm tra Collector trên Ubuntu C đã đẩy batch giá chưa.
          </p>
        )}
      </div>
    </section>
  )

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">
            <Gem size={25} />
          </div>
          <div>
            <strong>
              Gold<span>Track</span>
            </strong>
            <small>MARKET INTELLIGENCE</small>
          </div>
        </div>
        <div className="nav-label">KHÔNG GIAN LÀM VIỆC</div>
        <nav>
          {menus.map(({ name, icon: Icon }) => (
            <button
              key={name}
              onClick={() => setPage(name)}
              className={page === name ? 'active' : ''}
            >
              <Icon size={20} />
              <span>{name}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="server-status">
            <span className={`dot ${apiOnline ? 'online' : 'offline'}`} />
            <div>
              {apiOnline ? 'Đã kết nối Backend' : 'Mất kết nối Backend'}
              <small>{wsConnected ? 'WebSocket Real-time: BẬT' : 'WebSocket: Đang nối lại...'}</small>
            </div>
          </div>
          <p>
            GoldTrack © 2026
            <br />
            Distributed Market Monitor
          </p>
        </div>
      </aside>
      <main>
        <header>
          <div className="breadcrumb">
            <Globe size={17} /> Thị trường vàng / {page}
          </div>
          <div className="header-actions">
            <span className={wsConnected ? 'live-badge' : 'demo'}>
              {wsConnected ? 'REAL-TIME CONNECTED' : 'SYNCING'}
            </span>
            <button
              className="icon-button"
              title="Làm mới dữ liệu từ Backend"
              onClick={() => void loadDashboardData()}
            >
              <RefreshCw size={18} />
            </button>
            <div className="avatar">K</div>
          </div>
        </header>
        <div className="content">
          <div className="welcome">
            <div>
              <div className="eyebrow">GOLD MARKET MONITORING</div>
              <h1>{page}</h1>
              <p>Giám sát và phân tích biến động giá vàng theo thời gian thực.</p>
            </div>
            <div className="updated">
              Đồng bộ lần cuối
              <br />
              <strong>{updated.toLocaleString('vi-VN')}</strong>
            </div>
          </div>

          {errorMsg && (
            <div className="notice error-notice">
              Lỗi kết nối Backend ({errorMsg}). Kiểm tra dịch vụ FastAPI trên Ubuntu B (100.115.214.126:8000).
            </div>
          )}

          {liveAlertBanner && (
            <div className="notice live-alert-toast">
              <span>
                <strong>Cảnh báo mới ({liveAlertBanner.item_code}):</strong>{' '}
                {liveAlertBanner.message ||
                  `${liveAlertBanner.direction === 'UP' ? 'Tăng' : 'Giảm'} ${Math.abs(liveAlertBanner.change_percent).toFixed(2)}%`}
              </span>
              <button className="rule-off" onClick={() => setLiveAlertBanner(null)}>
                Đóng
              </button>
            </div>
          )}

          {page === 'Tổng quan' && (
            <>
              <div className="stats">
                {stats.map((s) => (
                  <div className="stat" key={s.label}>
                    <p>{s.label}</p>
                    <h2>{s.value}</h2>
                    <span className={s.color}>{s.detail}</span>
                  </div>
                ))}
              </div>
              {chart}
              {table}
            </>
          )}
          {page === 'Giá thị trường' && table}
          {page === 'Lịch sử giá' && <PriceHistoryPage prices={prices} />}
          {page === 'Cảnh báo' && (
            <AlertsPage onUnreadChange={(count) => setUnreadAlerts(count)} />
          )}
          {page === 'Quy tắc cảnh báo' && <AlertRulesPage />}
          <footer>GoldTrack — Market Monitoring System · Frontend by Kiệt</footer>
        </div>
      </main>
    </div>
  )
}

export default App