import { useEffect, useState } from 'react'

import { EmptyState } from '../components/EmptyState.tsx'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { getMcpConfig, type McpConfig } from '../services/mcpApi.ts'
import '../styles/research.css'

export function McpView() {
  const [config, setConfig] = useState<McpConfig | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

useEffect(() => {
    let active = true
    getMcpConfig()
      .then((next) => {
        if (!active) return
        setConfig(next)
      })
      .catch((cause: unknown) => {
        if (!active) return
        setError(cause instanceof Error ? cause.message : 'Unable to load MCP configuration.')
        setConfig(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const refresh = () => {
    setLoading(true)
    setError('')
    getMcpConfig()
      .then((next) => {
        setConfig(next)
        setLoading(false)
      })
      .catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : 'Unable to load MCP configuration.')
        setConfig(null)
        setLoading(false)
      })
  }

  return (
    <div className="stack">
      <PageHeader
        title="MCP configuration"
        description="Read-only status for the separate, default-disabled CodeForge MCP server. This page does not start, expose, or configure the server process."
      />

      {error && <div className="repo-error" role="alert">{error}</div>}

      {loading ? (
        <div className="surface" aria-busy="true">
          <EmptyState
            title="Checking MCP configuration"
            description="Reading the local MCP transport, authorization, and allowlist settings."
          />
        </div>
      ) : !config ? (
        <div className="surface">
          <EmptyState
            title="MCP configuration unavailable"
            description="The MCP status endpoint could not be reached. Check the backend and try again."
          />
        </div>
      ) : (
        <>
          <section className="block">
            <h2>Server status</h2>
            <p className="muted" style={{ margin: '12px 16px 0' }}>
              The MCP server is a separate process. CodeForge AI does not manage its lifecycle.
              {config.enabled ? ` Current status: ${config.transport}.` : ' Disabled by default; start it manually when needed.'}
            </p>
            <div style={{ padding: '0 16px 12px' }}>
              <span className="research-badge">
                {config.enabled ? `Enabled · ${config.transport}` : 'Disabled by default'}
              </span>
            </div>
            <div className="button-row" style={{ margin: '12px 16px' }}>
              <button type="button" className="button" onClick={refresh}>
                Refresh
              </button>
            </div>
            <KeyValueTable
              label="MCP transport and access"
              rows={[
                { label: 'Enabled', value: config.enabled ? 'Yes' : 'No' },
                { label: 'Transport', value: config.transport },
                { label: 'Bind address', value: `${config.host}:${config.port}` },
                { label: 'Authentication required', value: config.auth_required ? 'Bearer token' : 'Not applicable (stdio)' },
                { label: 'Remote access allowed', value: config.remote_allowed ? 'Yes (explicit settings required)' : 'No' },
                { label: 'Allowed hosts configured', value: config.allowed_hosts_configured ? 'Yes' : 'No' },
                { label: 'Allowed origins configured', value: config.allowed_origins_configured ? 'Yes' : 'No' },
                { label: 'Authorized repositories', value: String(config.authorized_repository_count) },
                { label: 'Require Ollama', value: config.require_ollama ? 'Yes' : 'No' },
                { label: 'Max file chars', value: config.max_file_chars.toLocaleString() },
                { label: 'Read-only', value: config.read_only ? 'Yes' : 'No' },
                { label: 'Managed by app', value: config.managed_by_app ? 'Yes' : 'No (start manually)' },
                { label: 'SDK version', value: config.sdk_version, mono: true },
              ]}
            />
          </section>

          <section className="block">
            <h2>Tools</h2>
            <div className="research-table-note">
              <p className="research-muted">
                All tools are read-only. No tool writes files, executes code, or exposes shell access.
              </p>
            </div>
            <table className="data">
              <caption className="sr-only">MCP tools</caption>
              <thead>
                <tr>
                  <th scope="col">Tool</th>
                  <th scope="col">Purpose</th>
                </tr>
              </thead>
              <tbody>
                {config.tools.map((tool) => (
                  <tr key={tool}>
                    <td className="mono">{tool}</td>
                    <td>Read-only repository or research metadata operation</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="block">
            <h2>Security boundaries</h2>
            <div className="research-table-note">
              <ul>
                {config.security_notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
            <div className="research-table-note">
              <p className="mono">{config.start_command}</p>
              <p className="research-muted">
                Start it manually only after setting the enabled flag, repository allowlist,
                and (for HTTP) a strong bearer token. Keep it local/private unless remote access
                has been explicitly authorized and secured. Do not expose it publicly.
              </p>
            </div>
          </section>
        </>
      )}
    </div>
  )
}