import { useEffect, useState } from 'react'
import { api } from '../services/api'

export function useBackendStatus() {
  const [online, setOnline] = useState(false)
  const [checking, setChecking] = useState(true)

  useEffect(() => {
    let active = true
    let running = false

    const check = async () => {
      if (running) return
      running = true

      try {
        await api.health()
        if (active) setOnline(true)
      } catch {
        if (active) setOnline(false)
      } finally {
        running = false
        if (active) setChecking(false)
      }
    }

    void check()
    const timer = setInterval(check, 10000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  return { online, checking }
}
