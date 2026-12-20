import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getMcpConfig } from '../services/mcpApi.ts'
import { McpView } from './McpView.tsx'

vi.mock('../services/mcpApi.ts', () => ({
  getMcpConfig: vi.fn(),
}))

const disabledConfig = {
  enabled: false,
  transport: 'stdio' as const,
  host: '127.0.0.1',
  port: 8765,
  auth_required: false,
  remote_allowed: false,
  allowed_hosts_configured: false,
  allowed_origins_configured: false,
  authorized_repository_count: 0,
  repository_allowlist_configured: false,
  require_ollama: true,
  max_file_chars: 20000,
  sdk_version: '2.4.0',
  read_only: true,
  managed_by_app: false,
  tools: [
    'list_repositories',
    'search_repository',
    'get_file_content',
    'find_symbol',
    'get_dependencies',
    'explain_code',
    'verify_claim',
    'get_research_metrics',
  ],
  security_notes: ['Disabled by default.'],
  start_command: '.venv\\Scripts\\python.exe -m mcp_server',
}

describe('McpView', () => {
  beforeEach(() => {
    vi.mocked(getMcpConfig).mockReset()
  })

  it('shows the default-disabled status and tools', async () => {
    vi.mocked(getMcpConfig).mockResolvedValue(disabledConfig)
    render(<McpView />)

    expect(await screen.findByText('Disabled by default')).toBeTruthy()
    expect(screen.getByText('list_repositories')).toBeTruthy()
    expect(screen.getByText('get_research_metrics')).toBeTruthy()
  })

  it('refreshes configuration on demand', async () => {
    const user = userEvent.setup()
    vi.mocked(getMcpConfig).mockResolvedValueOnce(disabledConfig)
    render(<McpView />)
    await screen.findByText('Disabled by default')

    vi.mocked(getMcpConfig).mockResolvedValueOnce({
      ...disabledConfig,
      enabled: true,
      transport: 'streamable-http',
      auth_required: true,
      authorized_repository_count: 2,
    })
    await user.click(screen.getByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(screen.getByText(/Enabled · streamable-http/)).toBeTruthy())
    expect(screen.getByText('2')).toBeTruthy()
  })
})