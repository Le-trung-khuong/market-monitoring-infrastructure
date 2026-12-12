import { useState, useEffect, useCallback } from 'react'
import { BellRing, ArrowUpRight, ArrowDownRight, CheckCheck } from 'lucide-react'
import {
  type AlertItem,
  fetchAlerts,
  markAlertAsRead,
  markAllAlertsAsRead,
  formatMoney,
  formatDateTime,
} from '../api/client'

interface Props {
  onUnreadChange?: (count: number) => void
}

export default function AlertsPage({ onUnreadChange }: Props) {
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [direction, setDirection] = useState('ALL')
  const [status, setStatus] = useState('ALL')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadAlerts = useCallback(async () => {
    try {
      setError(null)
      const list = await fetchAlerts()
      setAlerts(list)
      onUnreadChange?.(list.filter((a) => !a.is_read).length)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được danh sách cảnh báo.')
    } finally {
      setLoading(false)
    }
  }, [onUnreadChange])

  useEffect(() => {
    void loadAlerts()
  }, [loadAlerts])

  const unread = alerts.filter((a) => !a.is_read).length

  const filtered = alerts.filter(
    (a) =>
      (direction === 'ALL' || a.direction === direction) &&
      (status === 'ALL' ||
        (status === 'UNREAD' && !a.is_read) ||
        (status === 'READ' && a.is_read)),
  )

  const handleMarkSingleRead = async (alert: AlertItem) => {
    if (alert.is_read) return
    try {
      await markAlertAsRead(alert.id)
      setAlerts((old) => {
        const next = old.map((x) => (x.id === alert.id ? { ...x, is_read: true } : x))
        onUnreadChange?.(next.filter((a) => !a.is_read).length)
        return next
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được trạng thái cảnh báo.')
    }
  }

  const handleMarkAllRead = async () => {
    const unreadIds = alerts.filter((a) => !a.is_read).map((a) => a.id)
    if (unreadIds.length === 0) return
    try {
      await markAllAlertsAsRead(unreadIds)
      setAlerts((old) => old.map((a) => ({ ...a, is_read: true })))
      onUnreadChange?.(0)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không đánh dấu đọc tất cả được.')
    }
  }

  return (
    <>
      <div className="history-stats">
        <div className="stat">
          <p>Tổng cảnh báo</p>
          <h2>{alerts.length}</h2>
        </div>
        <div className="stat">
          <p>Chưa đọc</p>
          <h2 className="gold">{unread}</h2>
        </div>
        <div className="stat">
          <p>Đã đọc</p>
          <h2 className="green">{alerts.length - unread}</h2>
        </div>
      </div>

      {error && <div className="notice error-notice">{error}</div>}

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Trung tâm cảnh báo</h2>
            <p>Cảnh báo tự động sinh ra khi giá vượt ngưỡng quy tắc</p>
          </div>
          <button
            className="gold-button"
            disabled={unread === 0}
            onClick={() => void handleMarkAllRead()}
          >
            <CheckCheck size={17} /> Đọc tất cả
          </button>
        </div>

        <div className="filters">
          <select value={direction} onChange={(e) => setDirection(e.target.value)}>
            <option value="ALL">Mọi biến động</option>
            <option value="UP">Tăng giá</option>
            <option value="DOWN">Giảm giá</option>
          </select>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="ALL">Mọi trạng thái</option>
            <option value="UNREAD">Chưa đọc</option>
            <option value="READ">Đã đọc</option>
          </select>
        </div>

        {filtered.map((a) => (
          <div className="alert-card" key={a.id}>
            <div className={a.direction === 'UP' ? 'green' : 'red'}>
              <BellRing size={24} />
            </div>
            <div className="alert-info">
              <strong>
                {a.item_name} ({a.item_code})
              </strong>
              <p>
                {formatDateTime(a.triggered_at)} · Giá từ {formatMoney(a.old_price)} →{' '}
                {formatMoney(a.new_price)}
              </p>
              <span className={a.direction === 'UP' ? 'green trend' : 'red trend'}>
                {a.direction === 'UP' ? <ArrowUpRight size={16} /> : <ArrowDownRight size={16} />}
                {a.direction === 'UP' ? 'Tăng' : 'Giảm'} {Math.abs(a.change_percent).toFixed(2)}%
                {a.threshold_pct > 0 ? ` (Ngưỡng ${a.threshold_pct}%)` : ''}
              </span>
            </div>
            <button
              className={a.is_read ? 'rule-off' : 'rule-on'}
              disabled={a.is_read}
              onClick={() => void handleMarkSingleRead(a)}
            >
              {a.is_read ? 'Đã đọc' : 'Đánh dấu đã đọc'}
            </button>
          </div>
        ))}

        {loading && <p className="empty">Đang tải danh sách cảnh báo...</p>}
        {!loading && !filtered.length && (
          <p className="empty">Chưa có cảnh báo nào phù hợp bộ lọc.</p>
        )}
      </section>
    </>
  )
}