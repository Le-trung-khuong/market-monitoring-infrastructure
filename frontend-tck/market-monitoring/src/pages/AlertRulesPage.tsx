import { useState, useEffect, useCallback, type FormEvent } from 'react'
import { Plus, Trash2, Pencil, ShieldCheck } from 'lucide-react'
import {
  type AlertRule,
  type AlertRulePayload,
  fetchAlertRules,
  createAlertRule,
  updateAlertRule,
  deleteAlertRule,
} from '../api/client'

const ITEMS = [
  ['SJC_1L', 'Vàng miếng SJC (SJC_1L)'],
  ['DOJI_1L', 'Vàng miếng DOJI (DOJI_1L)'],
  ['PNJ_1L', 'Vàng miếng PNJ (PNJ_1L)'],
  ['BTMC_NHAN_1C', 'Vàng nhẫn BTMC (BTMC_NHAN_1C)'],
  ['XAU_USD_SPOT', 'Vàng thế giới (XAU_USD_SPOT)'],
]

const WINDOWS = [
  ['previous', 'So với lần cập nhật trước'],
  ['15m', '15 phút'],
  ['1h', '1 giờ'],
  ['24h', '24 giờ'],
  ['7d', '7 ngày'],
]

const INITIAL_FORM: AlertRulePayload = {
  item_code: 'SJC_1L',
  direction: 'UP',
  threshold_pct: 0.5,
  comparison_window: 'previous',
  cooldown_seconds: 60,
  is_active: true,
}

export default function AlertRulesPage() {
  const [rules, setRules] = useState<AlertRule[]>([])
  const [form, setForm] = useState<AlertRulePayload>(INITIAL_FORM)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [message, setMessage] = useState('')
  const [isError, setIsError] = useState(false)

  const loadRules = useCallback(async () => {
    try {
      const list = await fetchAlertRules()
      setRules(list)
    } catch (err) {
      setIsError(true)
      setMessage(err instanceof Error ? err.message : 'Không tải được danh sách quy tắc.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadRules()
  }, [loadRules])

  async function handleSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    if (
      !Number.isFinite(form.threshold_pct) ||
      form.threshold_pct <= 0 ||
      form.threshold_pct > 100 ||
      !Number.isInteger(form.cooldown_seconds) ||
      form.cooldown_seconds < 0
    ) {
      setIsError(true)
      setMessage('Vui lòng nhập ngưỡng (%) từ 0.01 đến 100 và thời gian chờ >= 0.')
      return
    }

    setSubmitting(true)
    setIsError(false)
    try {
      if (editingId) {
        const updated = await updateAlertRule(editingId, form)
        setRules((old) => old.map((r) => (r.id === editingId ? updated : r)))
        setMessage('Đã cập nhật quy tắc trên Backend.')
      } else {
        const created = await createAlertRule(form)
        setRules((old) => [created, ...old])
        setMessage('Đã lưu quy tắc cảnh báo mới vào Database.')
      }
      setEditingId(null)
      setForm(INITIAL_FORM)
    } catch (err) {
      setIsError(true)
      setMessage(err instanceof Error ? err.message : 'Lỗi khi lưu quy tắc cảnh báo.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleToggleActive(rule: AlertRule) {
    try {
      const updated = await updateAlertRule(rule.id, { is_active: !rule.is_active })
      setRules((old) => old.map((x) => (x.id === rule.id ? updated : x)))
    } catch (err) {
      setIsError(true)
      setMessage(err instanceof Error ? err.message : 'Không đổi được trạng thái quy tắc.')
    }
  }

  async function handleDelete(ruleId: string) {
    if (!confirm('Bạn có chắc muốn xóa quy tắc cảnh báo này?')) return
    try {
      await deleteAlertRule(ruleId)
      setRules((old) => old.filter((x) => x.id !== ruleId))
      if (editingId === ruleId) {
        setEditingId(null)
        setForm(INITIAL_FORM)
      }
      setIsError(false)
      setMessage('Đã xóa quy tắc cảnh báo.')
    } catch (err) {
      setIsError(true)
      setMessage(err instanceof Error ? err.message : 'Không xóa được quy tắc.')
    }
  }

  return (
    <>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Thiết lập quy tắc cảnh báo</h2>
            <p>Cấu hình ngưỡng biến động lưu trực tiếp trên Backend PostgreSQL</p>
          </div>
          <ShieldCheck className="gold" size={26} />
        </div>

        <form onSubmit={(e) => void handleSave(e)}>
          <div className="rule-grid">
            <label>
              Mặt hàng
              <select
                value={form.item_code}
                onChange={(e) => setForm({ ...form, item_code: e.target.value })}
              >
                {ITEMS.map(([code, name]) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Hướng biến động
              <select
                value={form.direction}
                onChange={(e) =>
                  setForm({
                    ...form,
                    direction: e.target.value as 'UP' | 'DOWN' | 'BOTH',
                  })
                }
              >
                <option value="UP">Tăng giá (UP)</option>
                <option value="DOWN">Giảm giá (DOWN)</option>
                <option value="BOTH">Cả hai chiều (BOTH)</option>
              </select>
            </label>

            <label>
              Ngưỡng biến động (%)
              <input
                type="number"
                min="0.01"
                max="100"
                step="0.01"
                required
                value={form.threshold_pct}
                onChange={(e) =>
                  setForm({ ...form, threshold_pct: Number(e.target.value) })
                }
              />
            </label>

            <label>
              Khoảng so sánh
              <select
                value={form.comparison_window}
                onChange={(e) => setForm({ ...form, comparison_window: e.target.value })}
              >
                {WINDOWS.map(([val, label]) => (
                  <option key={val} value={val}>
                    {label}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Thời gian chờ giữa 2 cảnh báo (giây)
              <input
                type="number"
                min="0"
                step="1"
                required
                value={form.cooldown_seconds}
                onChange={(e) =>
                  setForm({ ...form, cooldown_seconds: Number(e.target.value) })
                }
              />
            </label>
          </div>

          <div className="rule-actions">
            <button className="gold-button" type="submit" disabled={submitting}>
              <Plus size={17} />
              {editingId ? 'Lưu thay đổi' : 'Tạo quy tắc'}
            </button>

            {editingId && (
              <button
                type="button"
                className="icon-button"
                onClick={() => {
                  setEditingId(null)
                  setForm(INITIAL_FORM)
                }}
              >
                Hủy chỉnh sửa
              </button>
            )}
          </div>

          {message && (
            <p
              role="status"
              className={isError ? 'red' : 'green'}
              style={{ marginTop: 14, fontSize: 13 }}
            >
              {message}
            </p>
          )}
        </form>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>Danh sách quy tắc ({rules.length})</h2>
          <span className="live-badge">POSTGRESQL</span>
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
              {rules.map((r) => (
                <tr key={r.id}>
                  <td>
                    <strong>{r.item_code}</strong>
                  </td>
                  <td>{r.direction}</td>
                  <td className="gold">{r.threshold_pct}%</td>
                  <td>{r.comparison_window}</td>
                  <td>{r.cooldown_seconds}s</td>
                  <td>
                    <button
                      className={r.is_active ? 'rule-on' : 'rule-off'}
                      onClick={() => void handleToggleActive(r)}
                    >
                      {r.is_active ? 'Đang bật' : 'Đã tắt'}
                    </button>
                  </td>
                  <td>
                    <div className="rule-actions">
                      <button
                        className="icon-button"
                        title="Chỉnh sửa"
                        onClick={() => {
                          setForm({
                            item_code: r.item_code,
                            direction: r.direction,
                            threshold_pct: r.threshold_pct,
                            comparison_window: r.comparison_window,
                            cooldown_seconds: r.cooldown_seconds,
                            is_active: r.is_active,
                          })
                          setEditingId(r.id)
                        }}
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        className="icon-button red"
                        title="Xóa"
                        onClick={() => void handleDelete(r.id)}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {loading && <p className="empty">Đang tải quy tắc từ Backend...</p>}
        {!loading && !rules.length && (
          <p className="empty">Chưa có quy tắc cảnh báo nào trong Database.</p>
        )}
      </section>
    </>
  )
}