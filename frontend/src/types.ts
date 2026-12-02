export type ConnectionState = 'loading' | 'connected' | 'unreachable'

export type BackendStatus = {
  connection: ConnectionState
  serviceName: string
  serviceVersion: string
}

export type ViewId =
  | 'overview'
  | 'repositories'
  | 'assistant'
  | 'analysis'
  | 'tests'
  | 'activity'
  | 'settings'
