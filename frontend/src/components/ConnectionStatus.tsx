import type { BackendStatus } from '../types.ts'

const labels = {
  loading: 'Checking backend',
  connected: 'Backend connected',
  unreachable: 'Backend unreachable',
} as const

export function ConnectionStatus({ connection, serviceVersion }: BackendStatus) {
  return (
    <p className={`status status-${connection}`} role="status">
      <span className="status-dot" aria-hidden="true" />
      <span>{labels[connection]}</span>
      <span className="mono status-version">{serviceVersion}</span>
    </p>
  )
}
