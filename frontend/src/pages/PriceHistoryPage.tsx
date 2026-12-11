import { useState } from 'react'
import {
  AreaChart, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'

const products = [
  {code:'SJC_1L', name:'Vàng miếng SJC', price:87000000, unit:'VND/lượng'},
  {code:'DOJI_1L', name:'Vàng miếng DOJI', price:86800000, unit:'VND/lượng'},
  {code:'PNJ_1L', name:'Vàng miếng PNJ', price:86500000, unit:'VND/lượng'},
  {code:'BTMC_NHAN_1C', name:'Vàng nhẫn BTMC', price:8550000, unit:'VND/chỉ'},
  {code:'XAU_USD_SPOT', name:'Vàng thế giới', price:2650.5, unit:'USD/oz'}
]

export default function PriceHistoryPage() {
  const [code,setCode] = useState('SJC_1L')
  const [range,setRange] = useState(7)
  const product = products.find(p => p.code === code) || products[0]

  const data = Array.from({length:30}, (_,i) => ({
    time: new Date(Date.UTC(2026,11,11 - 29 + i))
      .toLocaleDateString('vi-VN',{day:'2-digit',month:'2-digit',timeZone:'UTC'}),
    price: i === 29 ? product.price : Math.round(
      product.price * (0.96 + i * 0.0012 + Math.sin(i * 1.8) * 0.008) * 100
    ) / 100
  })).slice(-range)

  const values = data.map(d => d.price)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const avg = values.reduce((a,b) => a+b,0) / values.length

  const format = (n:number) => n.toLocaleString('vi-VN',{
    maximumFractionDigits:2
  })

  return (
    <>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Phân tích lịch sử giá</h2>
            <p>Dữ liệu lịch sử mô phỏng</p>
          </div>
          <span className="demo">DEMO</span>
        </div>
        <div className="filters">
          <select value={code} onChange={e => setCode(e.target.value)}>
            {products.map(p =>
              <option key={p.code} value={p.code}>{p.name}</option>
            )}
          </select>
          <select value={range} onChange={e => setRange(Number(e.target.value))}>
            <option value={3}>3 ngày</option>
            <option value={7}>7 ngày</option>
            <option value={14}>14 ngày</option>
            <option value={30}>30 ngày</option>
          </select>
        </div>
      </section>

      <div className="history-stats">
        {[
          ['Giá thấp nhất',min],
          ['Giá cao nhất',max],
          ['Giá trung bình',avg]
        ].map(([label,value]) =>
          <div className="stat" key={label}>
            <p>{label}</p>
            <h2 className="gold">{format(Number(value))}</h2>
            <span>{product.unit}</span>
          </div>
        )}
      </div>

      <section className="panel">
        <h2>{product.name}</h2>
        <p>Giá bán/Spot - {product.unit}</p>
        <div className="chart" style={{height:350}}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data}>
              <defs>
                <linearGradient id="historyGold" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#e9b949" stopOpacity={0.35}/>
                  <stop offset="100%" stopColor="#e9b949" stopOpacity={0}/>
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#263143" strokeDasharray="4 4" vertical={false}/>
              <XAxis dataKey="time" stroke="#8290a7"/>
              <YAxis domain={['auto','auto']} width={90}
                stroke="#8290a7" tickFormatter={format}/>
              <Tooltip
                contentStyle={{background:'#172131',border:'1px solid #344155',borderRadius:10}}
                formatter={v => [format(Number(v))+' '+product.unit,'Giá bán']}/>
              <Area type="monotone" dataKey="price"
                stroke="#e9b949" strokeWidth={3}
                fill="url(#historyGold)"/>
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="panel">
        <h2>Dữ liệu lịch sử</h2>
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th>Ngày</th><th>Giá bán</th><th>Đơn vị</th><th>Nguồn</th></tr>
            </thead>
            <tbody>
              {[...data].reverse().map(d =>
                <tr key={d.time}>
                  <td>{d.time}/2026</td>
                  <td className="gold">{format(d.price)}</td>
                  <td>{product.unit}</td>
                  <td><span className="demo">REPLAY</span></td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}
