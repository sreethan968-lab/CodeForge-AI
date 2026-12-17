export type ConnectionState = 'loading' | 'connected' | 'unreachable'

export type BackendStatus = {
  connection: ConnectionState
  serviceName: string
  serviceVersion: string
}

export type ViewId =
  | 'overview'
  | 'demo'
  | 'repositories'
  | 'assistant'
  | 'analysis'
  | 'tests'
  | 'activity'
  | 'settings'

export type AIProvider = 'ollama' | 'openai'

export type ModelAvailability = {
  provider: AIProvider
  label: string
  available: boolean
  configured: boolean
  local: boolean
}
