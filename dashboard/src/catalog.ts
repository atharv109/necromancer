import { useEffect, useState } from 'react'

export function useData<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string }>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    fetch(`/data/${path}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.json() as Promise<T>
      })
      .then((data) => setResult({ path, data }))
      .catch((error: Error) => {
        if (!controller.signal.aborted) setResult({ path, error: error.message })
      })
    return () => controller.abort()
  }, [path])
  return result?.path === path ? result : undefined
}

export const packageUrl = (name: string) => `/pkg/${encodeURIComponent(name)}`

export function packageKey(name: string) {
  return name.toLowerCase().replace(/[-_.]+/g, '-')
}

export function packageShard(key: string) {
  return [...key].reduce((hash, char) => (Math.imul(hash, 31) + char.charCodeAt(0)) >>> 0, 0) % 64
}
