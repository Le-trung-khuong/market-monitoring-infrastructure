import { useCallback, useEffect, useState } from 'react'

export function useApiData<T>(loader: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    try {
      const result = await loader()
      setData(result)
      setError('')
    } catch {
      setError('Không thể kết nối Backend')
    } finally {
      setLoading(false)
    }
  }, [loader])

  useEffect(() => {
    void refresh()

    const timer = setInterval(() => {
      void refresh()
    }, 15000)

    return () => clearInterval(timer)
  }, [refresh])

  return { data, loading, error, refresh }
}
