const API_BASE = '/api/v1'

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(path, {
    ...options,
    signal: AbortSignal.timeout(10000),
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }

  return response.json() as Promise<T>
}

export const api = {
  health: () =>
    request<unknown>('/api/health'),

  markets: () =>
    request<unknown[]>(`${API_BASE}/markets`),

  prices: () =>
    request<unknown[]>(`${API_BASE}/prices`),

  history: (itemCode: string) =>
    request<unknown[]>(
      `${API_BASE}/prices/${encodeURIComponent(itemCode)}/history`
    ),

  alerts: () =>
    request<unknown[]>(`${API_BASE}/alerts`),

  alertRules: () =>
    request<unknown[]>(`${API_BASE}/alert-rules`),

  createAlertRule: (data: unknown) =>
    request<unknown>(`${API_BASE}/alert-rules`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
}
