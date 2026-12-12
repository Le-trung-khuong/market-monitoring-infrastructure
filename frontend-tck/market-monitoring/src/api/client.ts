export interface PriceItem {
  item_code: string
  item_name: string
  market: string
  buy_price: number | null
  sell_price: number
  spread: number | null
  change_percent: number
  currency: string
  unit: string
  source: string
  observed_at: string
}

export interface PriceHistoryPoint {
  observed_at: string
  buy_price: number | null
  sell_price: number
  source: string
}

export interface AlertItem {
  id: string
  rule_id: string | null
  item_code: string
  item_name: string
  direction: 'UP' | 'DOWN'
  old_price: number
  new_price: number
  change_percent: number
  threshold_pct: number
  message: string
  is_read: boolean
  triggered_at: string
}

export interface AlertRule {
  id: string
  item_code: string
  direction: 'UP' | 'DOWN' | 'BOTH'
  threshold_pct: number
  comparison_window: string
  cooldown_seconds: number
  is_active: boolean
}

export interface AlertRulePayload {
  item_code: string
  direction: 'UP' | 'DOWN' | 'BOTH'
  threshold_pct: number
  comparison_window: string
  cooldown_seconds: number
  is_active: boolean
}

export type WsIncomingMessage =
  | { event: 'connected'; timestamp?: string }
  | { event: 'ping'; timestamp?: string }
  | { event: 'price.updated'; data?: unknown; items?: unknown[]; item?: unknown }
  | { event: 'alert.triggered'; data?: unknown; alert?: unknown }
  | Record<string, unknown>

const API_ORIGIN = (import.meta.env.VITE_API_ORIGIN ?? '').replace(/\/$/, '')

function buildApiUrl(path: string): string {
  return `${API_ORIGIN}${path}`
}

export function buildWsUrl(path = '/ws/prices'): string {
  if (API_ORIGIN) {
    return `${API_ORIGIN.replace(/^http/, 'ws')}${path}`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}${path}`
}

export function normalizePriceItem(raw: Record<string, unknown>): PriceItem {
  const buyRaw = raw.buy_price
  const spreadRaw = raw.spread
  return {
    item_code: String(raw.item_code ?? ''),
    item_name: String(raw.item_name ?? raw.item_code ?? ''),
    market: String(raw.market ?? 'VN-HCM'),
    buy_price: buyRaw !== null && buyRaw !== undefined && buyRaw !== '' ? Number(buyRaw) : null,
    sell_price: Number(raw.sell_price ?? 0),
    spread: spreadRaw !== null && spreadRaw !== undefined && spreadRaw !== '' ? Number(spreadRaw) : null,
    change_percent: Number(raw.change_percent ?? raw.change_pct ?? 0),
    currency: String(raw.currency ?? 'VND'),
    unit: String(raw.unit ?? 'luong'),
    source: String(raw.source ?? 'collector'),
    observed_at: String(raw.observed_at ?? raw.timestamp ?? raw.collected_at ?? new Date().toISOString()),
  }
}

export function normalizeAlertItem(raw: Record<string, unknown>): AlertItem {
  return {
    id: String(raw.id ?? Date.now()),
    rule_id: raw.rule_id !== null && raw.rule_id !== undefined ? String(raw.rule_id) : null,
    item_code: String(raw.item_code ?? ''),
    item_name: String(raw.item_name ?? raw.item_code ?? 'Biến động giá vàng'),
    direction: raw.direction === 'DOWN' ? 'DOWN' : 'UP',
    old_price: Number(raw.old_price ?? raw.previous_price ?? 0),
    new_price: Number(raw.new_price ?? raw.current_price ?? 0),
    change_percent: Number(raw.change_percent ?? raw.change_pct ?? 0),
    threshold_pct: Number(raw.threshold_pct ?? 0),
    message: String(raw.message ?? ''),
    is_read: Boolean(raw.is_read ?? raw.read ?? false),
    triggered_at: String(raw.triggered_at ?? raw.created_at ?? new Date().toISOString()),
  }
}

function normalizeRule(raw: Record<string, unknown>): AlertRule {
  return {
    id: String(raw.id ?? ''),
    item_code: String(raw.item_code ?? 'SJC_1L'),
    direction: (raw.direction === 'DOWN' || raw.direction === 'BOTH' ? raw.direction : 'UP'),
    threshold_pct: Number(raw.threshold_pct ?? 1),
    comparison_window: String(raw.comparison_window ?? 'previous'),
    cooldown_seconds: Number(raw.cooldown_seconds ?? 60),
    is_active: Boolean(raw.is_active ?? raw.enabled ?? true),
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(buildApiUrl(path), {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`HTTP ${res.status}: ${detail || res.statusText}`)
  }
  if (res.status === 204) {
    return undefined as T
  }
  return res.json() as Promise<T>
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const data = await requestJson<{ status?: string }>('/health')
    return data?.status === 'ok'
  } catch {
    return false
  }
}

export async function fetchLatestPrices(params?: {
  market?: string
  search?: string
}): Promise<PriceItem[]> {
  const query = new URLSearchParams()
  if (params?.market && params.market !== 'ALL') query.set('market', params.market)
  if (params?.search?.trim()) query.set('search', params.search.trim())
  const suffix = query.toString() ? `?${query.toString()}` : ''

  const data = await requestJson<unknown>(`/api/v1/prices${suffix}`)
  const list = Array.isArray(data)
    ? data
    : ((data as { items?: unknown[]; prices?: unknown[] })?.items ??
       (data as { prices?: unknown[] })?.prices ??
       [])

  return list.map((item) => normalizePriceItem(item as Record<string, unknown>))
}

export async function fetchPriceHistory(
  itemCode: string,
  range = '7d',
): Promise<PriceHistoryPoint[]> {
  const query = new URLSearchParams({ range, limit: '200' })
  const data = await requestJson<unknown>(
    `/api/v1/prices/${encodeURIComponent(itemCode)}/history?${query.toString()}`,
  )
  const list = Array.isArray(data)
    ? data
    : ((data as { points?: unknown[]; items?: unknown[]; history?: unknown[] })?.points ??
       (data as { items?: unknown[] })?.items ??
       (data as { history?: unknown[] })?.history ??
       [])

  return list.map((row) => {
    const r = row as Record<string, unknown>
    return {
      observed_at: String(r.observed_at ?? r.timestamp ?? r.collected_at ?? ''),
      buy_price: r.buy_price !== null && r.buy_price !== undefined ? Number(r.buy_price) : null,
      sell_price: Number(r.sell_price ?? 0),
      source: String(r.source ?? 'collector'),
    }
  })
}

export async function fetchAlerts(params?: {
  direction?: string
  isRead?: boolean
}): Promise<AlertItem[]> {
  const query = new URLSearchParams({ limit: '100' })
  if (params?.direction && params.direction !== 'ALL') query.set('direction', params.direction)
  if (typeof params?.isRead === 'boolean') query.set('is_read', String(params.isRead))

  const data = await requestJson<unknown>(`/api/v1/alerts?${query.toString()}`)
  const list = Array.isArray(data)
    ? data
    : ((data as { items?: unknown[]; alerts?: unknown[] })?.items ??
       (data as { alerts?: unknown[] })?.alerts ??
       [])

  return list.map((item) => normalizeAlertItem(item as Record<string, unknown>))
}

export async function markAlertAsRead(alertId: string): Promise<void> {
  await requestJson(`/api/v1/alerts/${encodeURIComponent(alertId)}/read`, {
    method: 'PATCH',
    body: JSON.stringify({ is_read: true }),
  })
}

export async function markAllAlertsAsRead(unreadIds: string[]): Promise<void> {
  try {
    await requestJson('/api/v1/alerts/read-all', { method: 'POST' })
  } catch {
    await Promise.all(unreadIds.map((id) => markAlertAsRead(id)))
  }
}

export async function fetchAlertRules(): Promise<AlertRule[]> {
  const data = await requestJson<unknown>('/api/v1/alert-rules')
  const list = Array.isArray(data)
    ? data
    : ((data as { items?: unknown[]; rules?: unknown[] })?.items ??
       (data as { rules?: unknown[] })?.rules ??
       [])

  return list.map((item) => normalizeRule(item as Record<string, unknown>))
}

export async function createAlertRule(payload: AlertRulePayload): Promise<AlertRule> {
  const body = {
    item_code: payload.item_code,
    direction: payload.direction,
    threshold_pct: payload.threshold_pct.toFixed(2),
    comparison_window: payload.comparison_window,
    cooldown_seconds: Math.round(payload.cooldown_seconds),
    is_active: payload.is_active,
    enabled: payload.is_active,
  }
  const data = await requestJson<Record<string, unknown>>('/api/v1/alert-rules', {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return normalizeRule(data)
}

export async function updateAlertRule(
  ruleId: string,
  payload: Partial<AlertRulePayload>,
): Promise<AlertRule> {
  const body: Record<string, unknown> = {}
  if (payload.item_code !== undefined) body.item_code = payload.item_code
  if (payload.direction !== undefined) body.direction = payload.direction
  if (payload.threshold_pct !== undefined) body.threshold_pct = payload.threshold_pct.toFixed(2)
  if (payload.comparison_window !== undefined) body.comparison_window = payload.comparison_window
  if (payload.cooldown_seconds !== undefined) body.cooldown_seconds = Math.round(payload.cooldown_seconds)
  if (payload.is_active !== undefined) {
    body.is_active = payload.is_active
    body.enabled = payload.is_active
  }

  const data = await requestJson<Record<string, unknown>>(
    `/api/v1/alert-rules/${encodeURIComponent(ruleId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(body),
    },
  )
  return normalizeRule(data)
}

export async function deleteAlertRule(ruleId: string): Promise<void> {
  await requestJson(`/api/v1/alert-rules/${encodeURIComponent(ruleId)}`, {
    method: 'DELETE',
  })
}

export function formatMoney(value: number | null, currency = 'VND'): string {
  if (value === null || Number.isNaN(value)) return '—'
  if (currency.toUpperCase() === 'USD') {
    return value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }
  return value.toLocaleString('vi-VN', { maximumFractionDigits: 0 })
}

export function formatUnit(unit: string, currency = 'VND'): string {
  const u = unit.toLowerCase()
  if (u === 'luong') return 'VND/lượng'
  if (u === 'chi') return 'VND/chỉ'
  if (u === 'oz') return 'USD/oz'
  return `${currency}/${unit}`
}

export function formatDateTime(isoString: string): string {
  if (!isoString) return '—'
  const d = new Date(isoString)
  if (Number.isNaN(d.getTime())) return isoString
  return d.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export function formatShortTime(isoString: string): string {
  if (!isoString) return ''
  const d = new Date(isoString)
  if (Number.isNaN(d.getTime())) return isoString
  return d.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}