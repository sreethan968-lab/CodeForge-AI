import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { EmptyState } from '../components/EmptyState.tsx'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useAuthRequired } from '../hooks/useAuthRequired.ts'
import { getProviderStatus } from '../services/repositoryApi.ts'
import type { ProviderStatus } from '../services/repositoryApi.ts'
import {
  apiErrorMessage,
  createApiSession,
  deleteApiSession,
} from '../services/apiClient.ts'

export function SettingsView() {
  const authRequired = useAuthRequired()
  const [providers, setProviders] = useState<ProviderStatus | null>(null)
  const [error, setError] = useState('')
  const [apiToken, setApiTokenInput] = useState('')
  const [tokenSaved, setTokenSaved] = useState(false)
  const [authBusy, setAuthBusy] = useState(false)
  const [providerRequest, setProviderRequest] = useState(0)

  async function saveApiToken(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthBusy(true)
    try {
      await createApiSession(apiToken)
      setApiTokenInput('')
      setProviders(null)
      setError('')
      setTokenSaved(true)
      setProviderRequest(previous => previous + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setAuthBusy(false)
    }
  }

  async function clearApiSession() {
    setAuthBusy(true)
    try {
      await deleteApiSession()
      setProviders(null)
      setError('API session cleared.')
      setTokenSaved(false)
      setProviderRequest(previous => previous + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to clear session.')
    } finally {
      setAuthBusy(false)
    }
  }

  useEffect(() => {
    let active = true
    getProviderStatus()
      .then(status => {
        if (active) {
          setProviders(status)
          setError('')
        }
      })
      .catch(err => {
        if (active) {
          setError(apiErrorMessage(err, 'Unable to load provider status.'))
        }
      })
    return () => { active = false }
  }, [providerRequest])

  return (
    <div className="stack">
      <PageHeader
        title="Settings"
        description="Provider configuration is read from the backend environment. Credentials are never sent to the browser."
      />
      {error && <div className="repo-error" role="alert">{error}</div>}
      <section className="block">
        <h2>API Authentication</h2>
        {authRequired && (
          <p className="muted auth-required-hint" role="status">
            Authentication required. Enter the service owner API token below to load protected
            repository and research data in this browser session.
          </p>
        )}
        <form className="stack" onSubmit={saveApiToken}>
          <label className="stack">
            <span>Service owner API token</span>
            <input
              type="password"
              value={apiToken}
              onChange={event => {
                setApiTokenInput(event.target.value)
                setTokenSaved(false)
              }}
              placeholder="Enter the token configured in the hosting dashboard"
              autoComplete="off"
            />
          </label>
          <div className="button-row">
            <button type="submit" className="button" disabled={authBusy || !apiToken}>
              {authBusy ? 'Authenticating...' : 'Create secure session'}
            </button>
            <button
              type="button"
              className="button button-secondary"
              onClick={clearApiSession}
              disabled={authBusy}
            >
              Clear session
            </button>
          </div>
          {tokenSaved && (
            <p className="muted">Authenticated with an HTTP-only session cookie.</p>
          )}
          {error === 'API session cleared.' && (
            <p className="muted" role="status">{error}</p>
          )}
        </form>
        <p className="muted">
          The token is sent once over HTTPS and is not stored in browser
          storage. The server issues a short-lived HttpOnly, SameSite session.
        </p>
      </section>
      {!providers ? (
        <div className="surface">
          <EmptyState
            title={error ? 'Provider status unavailable' : 'Checking providers'}
            description={error || 'Probing configured local AI services.'}
          />
        </div>
      ) : (
        <>
          <section className="block">
            <h2>AI Providers</h2>
            <KeyValueTable
              label="Configured provider availability"
              rows={[
                {
                  label: 'LLM',
                  value: `${providers.llm_provider}/${providers.llm_model} · ${providers.llm_available ? 'available' : 'unavailable'}`,
                },
                {
                  label: 'Embeddings',
                  value: `${providers.embedding_provider}/${providers.embedding_model} · ${providers.embedding_available ? 'available' : 'unavailable'}`,
                },
                {
                  label: 'Qdrant',
                  value: `${providers.qdrant_url} · ${providers.qdrant_configured ? 'available' : 'unavailable'}`,
                  mono: true,
                },
              ]}
            />
          </section>
          <section className="block">
            <h2>Local Model Budget</h2>
            <KeyValueTable
              label="Effective local LLM limits"
              rows={[
                { label: 'Ollama context window', value: `${providers.llm_num_ctx} tokens` },
                { label: 'Maximum output', value: `${providers.llm_num_predict} tokens` },
                { label: 'Retrieved context', value: `${providers.llm_max_context_chars.toLocaleString()} characters` },
                { label: 'Temperature', value: String(providers.llm_temperature) },
              ]}
            />
            <p className="muted">
              Override these values with LLM_NUM_CTX, LLM_NUM_PREDICT,
              LLM_MAX_CONTEXT_CHARS, and LLM_TEMPERATURE in the local .env file.
            </p>
          </section>
        </>
      )}
    </div>
  )
}
