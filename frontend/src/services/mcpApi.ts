import { apiFetch } from './apiClient.ts'

export type McpConfig = {
  enabled: boolean
  transport: 'stdio' | 'streamable-http'
  host: string
  port: number
  auth_required: boolean
  remote_allowed: boolean
  allowed_hosts_configured: boolean
  allowed_origins_configured: boolean
  authorized_repository_count: number
  repository_allowlist_configured: boolean
  require_ollama: boolean
  max_file_chars: number
  sdk_version: string
  read_only: boolean
  managed_by_app: boolean
  tools: string[]
  security_notes: string[]
  start_command: string
}

export async function getMcpConfig(): Promise<McpConfig> {
  const response = await apiFetch('/api/mcp/config')
  if (!response.ok) {
    const detail = await response.json().catch(() => null)
    throw new Error(
      typeof detail?.detail === 'string'
        ? detail.detail
        : 'Unable to load MCP configuration.',
    )
  }
  return (await response.json()) as McpConfig
}