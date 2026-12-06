const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export async function createApiSession(token: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/auth/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
    credentials: 'include',
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to authenticate with the API.'
    )
  }
}

export async function deleteApiSession(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/auth/session`, {
    method: 'DELETE',
    credentials: 'include',
  })
  if (!response.ok) {
    throw new Error('Unable to clear the API session.')
  }
}

export function apiFetch(
  input: RequestInfo | URL,
  init?: RequestInit
): Promise<Response> {
  const target = typeof input === 'string' && input.startsWith('/api/')
    ? `${API_BASE_URL}${input}`
    : input
  return fetch(target, {
    ...init,
    credentials: 'include',
  })
}
