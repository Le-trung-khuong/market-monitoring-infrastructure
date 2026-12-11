import { useState } from 'react'
import { BellRing, ArrowUpRight, ArrowDownRight, CheckCheck } from 'lucide-react'

const initial = [
  {id:1,name:'Vàng miếng SJC',change:0.92,time:'11/12/2026 10:30',read:false},
  {id:2,name:'Vàng miếng PNJ',change:-0.21,time:'11/12/2026 10:15',read:false}
]

export default function AlertsPage() {
  const [alerts,setAlerts] = useState(initial)
  const [direction,setDirection] = useState('ALL')
  const [status,setStatus] = useState('ALL')

  const unread = alerts.filter(a => !a.read).length

  const filtered = alerts.filter(a =>
    (direction === 'ALL' ||
      (direction === 'UP' && a.change > 0) ||
      (direction === 'DOWN' && a.change < 0)) &&
    (status === 'ALL' ||
      (status === 'UNREAD' && !a.read) ||
      (status === 'READ' && a.read))
  )

  return (
    <>
      <div className="history-stats">
        <div className="stat">
          <p>Tổng cảnh báo</p><h2>{alerts.length}</h2>
        </div>
        <div className="stat">
          <p>Chưa đọc</p><h2 className="gold">{unread}</h2>
        </div>
        <div className="stat">
          <p>Đã đọc</p><h2 className="green">{alerts.length-unread}</h2>
        </div>
      </div>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Trung tâm cảnh báo</h2>
            <p>Theo dõi biến động giá vàng - DEMO</p>
          </div>
          <button className="gold-button"
            onClick={() => setAlerts(old => old.map(a => ({...a,read:true})))}>
            <CheckCheck size={17}/> Đọc tất cả
          </button>
        </div>

        <div className="filters">
          <select value={direction} onChange={e => setDirection(e.target.value)}>
            <option value="ALL">Mọi biến động</option>
            <option value="UP">Tăng giá</option>
            <option value="DOWN">Giảm giá</option>
          </select>
          <select value={status} onChange={e => setStatus(e.target.value)}>
            <option value="ALL">Mọi trạng thái</option>
            <option value="UNREAD">Chưa đọc</option>
            <option value="READ">Đã đọc</option>
          </select>
        </div>

        {filtered.map(a =>
          <div className="alert-card" key={a.id}>
            <div className={a.change>0?'green':'red'}>
              <BellRing size={24}/>
            </div>
            <div className="alert-info">
              <strong>{a.name}</strong>
              <p>{a.time} - DEMO</p>
              <span className={a.change>0?'green trend':'red trend'}>
                {a.change>0?<ArrowUpRight size={16}/>:<ArrowDownRight size={16}/>}
                {a.change>0?'Tăng':'Giảm'} {Math.abs(a.change)}%
              </span>
            </div>
            <button className={a.read?'rule-off':'rule-on'}
              onClick={() => setAlerts(old => old.map(x =>
                x.id===a.id?{...x,read:!x.read}:x
              ))}>
              {a.read?'Đã đọc':'Chưa đọc'}
            </button>
          </div>
        )}
        {!filtered.length && <p className="empty">Không có cảnh báo phù hợp.</p>}
      </section>
    </>
  )
}
