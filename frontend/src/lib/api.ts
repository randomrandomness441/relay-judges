export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // Nothing waits for ever: a screen must always be able to ask again.
  const res = await fetch('/api' + path, { credentials: 'same-origin', signal: AbortSignal.timeout(20_000), ...init })
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = typeof body?.detail === 'string' ? body.detail : `Something went wrong (${res.status}).`
    throw new ApiError(res.status, detail)
  }
  return body as T
}

export const get = <T,>(path: string) => request<T>(path)

export const post = <T = any,>(path: string, body: unknown = {}) =>
  request<T>(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
