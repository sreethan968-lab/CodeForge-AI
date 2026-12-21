const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

type AuthListener = () => void

let authRequired = false
const authListeners = new Set<AuthListener>()

export function isAuthRequired(): boolean {
  return authRequired
}

function setAuthRequired(next: boolean): void {
  if (authRequired === next) return
  authRequired = next
  for (const listener of authListeners) listener()
}

export function markAuthRequired(): void {
  setAuthRequired(true)
}

export function clearAuthRequired(): void {
  setAuthRequired(false)
}

export function subscribeAuthRequired(listener: AuthListener): () => void {
  authListeners.add(listener)
  return () => {
    authListeners.delete(listener)
  }
}

export async function apiResponseError(
  response: Response,
  fallback: string
): Promise<Error> {
  if (response.status === 401) {
    markAuthRequired()
    return new Error(
      'Authentication required. Add the service owner API token in Settings to continue.'
    )
  }
  const body = await response.json().catch(() => null)
  return new Error(
    typeof body?.detail === 'string' ? body.detail : fallback
  )
}

export function apiErrorMessage(cause: unknown, fallback: string): string {
  if (!(cause instanceof Error) || !cause.message) return fallback
  if (/invalid or missing api credentials/i.test(cause.message)) {
    markAuthRequired()
    return 'Authentication required. Add the service owner API token in Settings to continue.'
  }
  return cause.message
}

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
  clearAuthRequired()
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
  }).then((response) => {
    if (response.status === 401) markAuthRequired()
    return response
  })
}
