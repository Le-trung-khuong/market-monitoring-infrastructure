import { api } from './services/api'
import { useApiData } from './hooks/useApiData'
import { useBackendStatus } from './hooks/useBackendStatus'
import { usePriceSocket } from './hooks/usePriceSocket'
import PriceHistoryPage from './pages/PriceHistoryPage'
import AlertsPage from './pages/AlertsPage'
import AlertRulesPage from './pages/AlertRulesPage'
import { useState } from 'react'
import {
  LayoutDashboard, ChartNoAxesCombined, History,
  BellRing, Settings, Gem, ArrowUpRight,
  ArrowDownRight, RefreshCw, Globe, Search
} from 'lucide-react'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer
} from 'recharts'
import './index.css'

const menus = [
  { name: 'Tổng quan', icon: LayoutDashboard },
  { name: 'Giá thị trường', icon: ChartNoAxesCombined },
  { name: 'Lịch sử giá', icon: History },
  { name: 'Cảnh báo', icon: BellRing },
  { name: 'Quy tắc cảnh báo', icon: Settings },
]

type BackendPrice = {
  item_code: string
  item_name: string
  market: string
  buy_price: string | null
  sell_price: string
  change_percent: number | null
  currency: string
  unit: string
  source: string
  timestamp: string
}


const history = [
  { time: '05/12', price: 84.5 },
  { time: '06/12', price: 85.2 },
  { time: '07/12', price: 84.9 },
  { time: '08/12', price: 86.1 },
  { time: '09/12', price: 85.8 },
  { time: '10/12', price: 86.7 },
  { time: '11/12', price: 87.0 },
]

const format = (value: number | null) =>
  value === null ? '—' : value.toLocaleString('vi-VN')

function App() {
  const priceData = useApiData(api.prices)
  const { online, checking } = useBackendStatus()
  const socketConnected = usePriceSocket(() => {
    void priceData.refresh()
  })

  const prices = ((priceData.data ?? []) as BackendPrice[]).map(p => ({
    name: p.item_name,
    code: p.item_code,
    market: p.market,
    buy: p.buy_price === null ? null : Number(p.buy_price),
    sell: Number(p.sell_price),
    change: p.change_percent ?? NaN,
    unit: `${p.currency}/${p.unit}`,
    source: p.source,
    timestamp: p.timestamp,
  }))

  const [page, setPage] = useState('Tổng quan')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('default')
  const [tablePage, setTablePage] = useState(1)
  const [market, setMarket] = useState('ALL')
  const [range, setRange] = useState('7 ngày')
  const [updated, setUpdated] = useState(new Date())

  const filtered = prices.filter(p =>
    (p.name + p.code).toLowerCase().includes(search.toLowerCase()) &&
    (market === 'ALL' || p.market === market)
  )

  const sorted = [...filtered].sort((a,b) => {
    if ((sort === 'high' || sort === 'low') && a.unit !== b.unit)
      return a.unit.localeCompare(b.unit)
    if (sort === 'high') return b.sell - a.sell
    if (sort === 'low') return a.sell - b.sell
    if (sort === 'change') return b.change - a.change
    return 0
  })
  const totalPages = Math.max(1, Math.ceil(sorted.length / 3))
  const currentPage = Math.min(tablePage, totalPages)
  const visiblePrices = sorted.slice((currentPage - 1) * 3, currentPage * 3)

  const stats = [
    { label: 'Vàng SJC · Giá bán', value: '87.000.000 ₫', detail: '↑ 0,92%', color: 'green' },
    { label: 'Vàng thế giới · Spot', value: '$2.650,50', detail: '↑ 0,45%', color: 'green' },
    { label: 'Mặt hàng theo dõi', value: String(prices.length).padStart(2, '0'), detail: 'Trong nước & quốc tế', color: 'gold' },
    { label: 'Cảnh báo minh họa', value: '02', detail: 'Dữ liệu DEMO', color: 'gold' },
  ]

  const chart = (
    <section className="panel chart-panel">
      <div className="panel-heading">
        <div>
          <h2>Biến động giá vàng SJC</h2>
          <p>Giá bán · Triệu VND/lượng</p>
        </div>
        <div className="ranges">
          {['3 ngày', '7 ngày'].map(r =>
            <button key={r} className={range === r ? 'selected' : ''}
              onClick={() => setRange(r)}>{r}</button>
          )}
        </div>
      </div>
      <div className="chart-value">87.000.000 <small>VND</small></div>
      <div className="green">↑ 0,92% · Minh họa</div>
      <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={range === '3 ngày' ? history.slice(-3) : history}>
            <defs>
              <linearGradient id="goldGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#e9b949" stopOpacity={0.3}/>
                <stop offset="100%" stopColor="#e9b949" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#263143" strokeDasharray="4 4" vertical={false}/>
            <XAxis dataKey="time" stroke="#8290a7" axisLine={false} tickLine={false}/>
            <YAxis domain={['dataMin - 0.5', 'dataMax + 0.5']} stroke="#8290a7" axisLine={false} tickLine={false}/>
            <Tooltip contentStyle={{background:'#172131', border:'1px solid #344155', borderRadius:12}} formatter={(v) => [v + ' triệu VND/lượng', 'Giá bán']}/>
            <Area type="monotone" dataKey="price" stroke="#e9b949" strokeWidth={3} fill="url(#goldGradient)"/>
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  )

  const table = (
    <section className="panel">
      <div className="panel-heading">
        <div><h2>Bảng giá thị trường</h2><p>Giá mua vào và bán ra từ Backend</p></div>
        <span className="demo">REPLAY</span>
      </div>
      <div className="filters">
        <div className="search"><Search size={17}/><input placeholder="Tìm kiếm mặt hàng..." value={search} onChange={e => {setSearch(e.target.value); setTablePage(1)}}/></div>
        <select value={market} onChange={e => {setMarket(e.target.value); setTablePage(1)}}>
          <option value="ALL">Tất cả thị trường</option>
          <option value="VN-HCM">TP. Hồ Chí Minh</option>
          <option value="VN-HN">Hà Nội</option>
          <option value="GLOBAL">Thế giới</option>
        </select>
        <select value={sort} onChange={e => {
          setSort(e.target.value)
          setTablePage(1)
        }}>
          <option value="default">Mặc định</option>
          <option value="high">Giá bán giảm dần</option>
          <option value="low">Giá bán tăng dần</option>
          <option value="change">Biến động giảm dần</option>
        </select>
      </div>
      <div className="table-scroll">
        <table>
          <thead><tr><th>Mặt hàng</th><th>Thị trường</th><th>Giá mua</th><th>Giá bán</th><th>Biến động</th><th>Nguồn</th></tr></thead>
          <tbody>
            {visiblePrices.map(p => <tr key={`${p.code}-${p.market}`}>
              <td><strong>{p.name}</strong><small>{p.code}</small></td>
              <td>{p.market}</td>
              <td>{format(p.buy)}<small>{p.unit}</small></td>
              <td className="gold">{format(p.sell)}<small>{p.unit}</small></td>
              <td><span className={p.change >= 0 ? 'green trend' : 'red trend'}>
                {p.change >= 0 ? <ArrowUpRight size={16}/> : <ArrowDownRight size={16}/>}
                {p.change}%
              </span></td>
              <td><span className="demo">REPLAY</span>
                <small>11/12/2026</small>
              </td>
            </tr>)}
          </tbody>
        </table>
        <div className="pagination">
          <span>{filtered.length} mặt hàng</span>
          <button disabled={currentPage <= 1}
            onClick={() => setTablePage(currentPage - 1)}>
            Trước
          </button>
          <span>{currentPage}/{totalPages}</span>
          <button disabled={currentPage >= totalPages}
            onClick={() => setTablePage(currentPage + 1)}>
            Sau
          </button>
        </div>
        {!filtered.length && <p className="empty">Không tìm thấy mặt hàng phù hợp.</p>}
      </div>
    </section>
  )

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="logo"><Gem size={25}/></div>
          <div><strong>Gold<span>Track</span></strong><small>MARKET INTELLIGENCE</small></div>
        </div>
        <div className="nav-label">KHÔNG GIAN LÀM VIỆC</div>
        <nav>{menus.map(({name, icon: Icon}) =>
          <button key={name} onClick={() => setPage(name)} className={page === name ? 'active' : ''}>
            <Icon size={20}/><span>{name}</span>
          </button>
        )}</nav>
        <div className="sidebar-bottom">
          <div className="server-status"><span className="dot"/><div>{checking ? 'Đang kiểm tra' : online ? 'Backend Online' : 'Backend Offline'}<small>{socketConnected ? 'WebSocket đã kết nối' : 'WebSocket chưa kết nối'}</small></div></div>
          <p>GoldTrack © 2026<br/>Market Monitoring System</p>
        </div>
      </aside>
      <main>
        <header>
          <div className="breadcrumb"><Globe size={17}/> Thị trường vàng / {page}</div>
          <div className="header-actions">
            <span className="demo">{online ? "API ONLINE" : "API OFFLINE"}</span>
            <button className="icon-button" title="Cập nhật thời gian giao diện" onClick={() => setUpdated(new Date())}><RefreshCw size={18}/></button>
            <div className="avatar">K</div>
          </div>
        </header>
        <div className="content">
          <div className="welcome">
            <div><div className="eyebrow">GOLD MARKET MONITORING</div><h1>{page}</h1><p>Giám sát và phân tích biến động giá vàng.</p></div>
            <div className="updated">Thời gian giao diện<br/><strong>{updated.toLocaleString('vi-VN')}</strong></div>
          </div>
          <div className="notice">{priceData.error || (priceData.loading ? "Đang tải dữ liệu..." : "Bảng giá từ Backend. Biểu đồ và thống kê mẫu chưa được tích hợp.")}</div>
          {page === 'Tổng quan' && <>
            <div className="stats">{stats.map(s =>
              <div className="stat" key={s.label}>
                <p>{s.label}</p><h2>{s.value}</h2><span className={s.color}>{s.detail}</span>
              </div>
            )}</div>
            {chart}
            {table}
          </>}
          {page === 'Giá thị trường' && table}
          {page === 'Lịch sử giá' && <PriceHistoryPage/>}
          {page === 'Cảnh báo' && <AlertsPage/>}
          {page === 'Quy tắc cảnh báo' && <AlertRulesPage/>}
          <footer>GoldTrack — Market Monitoring System · Frontend by Kiệt</footer>
        </div>
      </main>
    </div>
  )
}

export default App
