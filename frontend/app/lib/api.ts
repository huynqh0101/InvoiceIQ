import type { Session } from './types'

export type ApiError = Error & { status?: number }

export async function apiRequest<T>(
  path: string,
  session: Session | null,
  options: RequestInit & { json?: unknown } = {},
  onUnauthorized?: () => void,
): Promise<T> {
  const headers: Record<string, string> = {}
  if (session) headers.Authorization = `Bearer ${session.token}`
  let body = options.body
  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.json)
  }

  const res = await fetch('/api' + path, {
    ...options,
    headers,
    body,
    cache: 'no-store',
  })

  if (!res.ok) {
    if (res.status === 401 && session && onUnauthorized) onUnauthorized()
    const payload = await res.json().catch(() => ({}))
    const detail = Array.isArray(payload.detail)
      ? payload.detail.map((e: { msg: string }) => e.msg).join(', ')
      : payload.detail
    const err = new Error(detail || `Yêu cầu thất bại (${res.status})`) as ApiError
    err.status = res.status
    throw err
  }

  const contentType = res.headers.get('content-type') || ''
  return contentType.includes('json')
    ? ((await res.json()) as T)
    : ((await res.blob()) as T)
}

export async function consumeCaseStream(
  caseId: string,
  token: string,
  signal: AbortSignal,
  onProgress: (tools: { slot: number; tool: string }[], state: string) => void,
): Promise<void> {
  const res = await fetch(`/api/cases/${caseId}/stream`, {
    headers: { Authorization: `Bearer ${token}` },
    signal,
    cache: 'no-store',
  })
  if (!res.ok || !res.body) throw new Error('stream unavailable')

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const chunks = buffer.split('\n\n')
    buffer = chunks.pop() || ''
    for (const chunk of chunks) {
      const dataLine = chunk.split('\n').find((line) => line.startsWith('data:'))
      if (!dataLine) continue
      const payload = JSON.parse(dataLine.slice(5).trim()) as {
        state: string
        tools: { slot: number; tool: string }[]
      }
      onProgress(payload.tools || [], payload.state)
      if (payload.state !== 'processing') return
    }
  }
}
