import { useEffect, useRef, useState } from 'react'

export function usePriceSocket(onUpdate: () => void) {
  const [connected, setConnected] = useState(false)
  const callback = useRef(onUpdate)

  useEffect(() => {
    callback.current = onUpdate
  }, [onUpdate])

  useEffect(() => {
    let socket: WebSocket
    let timer: ReturnType<typeof setTimeout>
    let stopped = false

    function connect() {
      if (stopped) return

      const protocol =
        location.protocol === 'https:' ? 'wss:' : 'ws:'

      socket = new WebSocket(
        `${protocol}//${location.host}/ws/prices`
      )

      socket.onopen = () => {
        if (stopped) return
        setConnected(true)
        callback.current()
      }

      socket.onmessage = (message) => {
        if (stopped) return

        try {
          const data = JSON.parse(message.data)

          if (
            data.event === 'price.updated' ||
            data.event === 'alert.created'
          ) {
            callback.current()
          }
        } catch {
          // Ignore invalid messages
        }
      }

      socket.onerror = () => socket.close()

      socket.onclose = () => {
        if (stopped) return
        setConnected(false)
        timer = setTimeout(connect, 3000)
      }
    }

    connect()

    return () => {
      stopped = true
      clearTimeout(timer)
      socket?.close()
    }
  }, [])

  return connected
}
