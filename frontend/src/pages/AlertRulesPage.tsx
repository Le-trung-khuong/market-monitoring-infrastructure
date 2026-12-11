import { useState, useEffect } from 'react'
import { Plus, Trash2, Pencil, ShieldCheck } from 'lucide-react'

type Rule = {
  id: string
  item_code: string
  direction: string
  threshold_pct: number
  comparison_window: number
  cooldown_seconds: number
  enabled: boolean
}

const items = [
  ['SJC_1L', 'Vàng miếng SJC'],
  ['DOJI_1L', 'Vàng miếng DOJI'],
  ['PNJ_1L', 'Vàng miếng PNJ'],
  ['BTMC_NHAN_1C', 'Vàng nhẫn BTMC'],
  ['XAU_USD_SPOT', 'Vàng thế giới']
]

const initial = {
  item_code: 'SJC_1L',
  direction: 'UP',
  threshold_pct: 1,
  comparison_window: 5,
  cooldown_seconds: 60,
  enabled: true
}

export default function AlertRulesPage() {
  const [rules, setRules] = useState<Rule[]>(() => {
    try {
      const data = JSON.parse(localStorage.getItem('goldtrack-demo-rules') || '[]')
      return Array.isArray(data) ? data : []
    } catch {
      return []
    }
  })

  const [form, setForm] = useState(initial)
  const [editing, setEditing] = useState<string | null>(null)
  const [message, setMessage] = useState('')

  useEffect(() => {
    localStorage.setItem('goldtrack-demo-rules', JSON.stringify(rules))
  }, [rules])

  function save(e: React.FormEvent) {
    e.preventDefault()

    if (!Number.isFinite(form.threshold_pct) ||
        form.threshold_pct <= 0 ||
        form.threshold_pct > 100 ||
        !Number.isInteger(form.cooldown_seconds) ||
        form.cooldown_seconds < 0) {
      setMessage('Vui lòng nhập ngưỡng và thời gian hợp lệ.')
      return
    }

    if (editing) {
      setRules(old => old.map(r =>
        r.id === editing ? { ...form, id: editing } : r
      ))
      setMessage('Đã cập nhật quy tắc DEMO.')
    } else {
      setRules(old => [
        ...old,
        { ...form, id: Date.now().toString() }
      ])
      setMessage('Đã tạo quy tắc DEMO.')
    }

    setEditing(null)
    setForm(initial)
  }

  return (
    <>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Thiết lập quy tắc cảnh báo</h2>
            <p>Cấu hình ngưỡng biến động giá vàng</p>
          </div>
          <ShieldCheck className="gold" size={26}/>
        </div>

        <form onSubmit={save}>
          <div className="rule-grid">
            <label>Mặt hàng
              <select value={form.item_code}
                onChange={e => setForm({...form, item_code:e.target.value})}>
                {items.map(([code,name]) =>
                  <option key={code} value={code}>{name}</option>
                )}
              </select>
            </label>

            <label>Hướng biến động
              <select value={form.direction}
                onChange={e => setForm({...form,direction:e.target.value})}>
                <option value="UP">Tăng giá</option>
                <option value="DOWN">Giảm giá</option>
                <option value="BOTH">Cả hai</option>
              </select>
            </label>

            <label>Ngưỡng biến động (%)
              <input type="number" min="0.01" max="100"
                step="0.01" required
                value={form.threshold_pct}
                onChange={e => setForm({...form,threshold_pct:Number(e.target.value)})}/>
            </label>

            <label>Khoảng so sánh (phút)
              <select value={form.comparison_window}
                onChange={e => setForm({...form,comparison_window:Number(e.target.value)})}>
                {[5,15,30,60,1440].map(n =>
                  <option key={n} value={n}>{n} phút</option>
                )}
              </select>
            </label>

            <label>Thời gian chờ (giây)
              <input type="number" min="0" step="1" required
                value={form.cooldown_seconds}
                onChange={e => setForm({...form,cooldown_seconds:Number(e.target.value)})}/>
            </label>
          </div>

          <div className="rule-actions">
            <button className="gold-button" type="submit">
              <Plus size={17}/>
              {editing ? 'Lưu thay đổi' : 'Tạo quy tắc'}
            </button>

            {editing && <button type="button"
              className="icon-button"
              onClick={() => {
                setEditing(null)
                setForm(initial)
              }}>Hủy chỉnh sửa</button>}
          </div>

          {message && <p role="status">{message}</p>}
        </form>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>Danh sách quy tắc ({rules.length})</h2>
          <span className="demo">DEMO</span>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mặt hàng</th>
                <th>Hướng</th>
                <th>Ngưỡng</th>
                <th>So sánh</th>
                <th>Chờ</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {rules.map(r => <tr key={r.id}>
                <td>{r.item_code}</td>
                <td>{r.direction}</td>
                <td className="gold">{r.threshold_pct}%</td>
                <td>{r.comparison_window} phút</td>
                <td>{r.cooldown_seconds}s</td>
                <td>
                  <button className={r.enabled ? 'rule-on' : 'rule-off'}
                    onClick={() => setRules(old => old.map(x =>
                      x.id === r.id ? {...x,enabled:!x.enabled} : x
                    ))}>
                    {r.enabled ? 'Đang bật' : 'Đã tắt'}
                  </button>
                </td>
                <td>
                  <div className="rule-actions">
                    <button className="icon-button" title="Chỉnh sửa"
                      onClick={() => {
                        setForm(r)
                        setEditing(r.id)
                      }}><Pencil size={16}/></button>
                    <button className="icon-button red" title="Xóa"
                      onClick={() => {
                        if (confirm('Bạn có muốn xóa quy tắc này?')) {
                          setRules(old => old.filter(x => x.id !== r.id))
                          if (editing === r.id) {
                            setEditing(null)
                            setForm(initial)
                          }
                        }
                      }}><Trash2 size={16}/></button>
                  </div>
                </td>
              </tr>)}
            </tbody>
          </table>
        </div>

        {!rules.length && <p className="empty">
          Chưa có quy tắc cảnh báo. Hãy tạo quy tắc đầu tiên.
        </p>}
      </section>
    </>
  )
}
