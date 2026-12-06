import { useEffect, useState } from 'react'

import { EmptyState } from '../components/EmptyState.tsx'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { getProviderStatus } from '../services/repositoryApi.ts'
import type { ProviderStatus } from '../services/repositoryApi.ts'

export function SettingsView() {
  const [providers, setProviders] = useState<ProviderStatus | null>(null)
  const [error, setError] = useState('')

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
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to load provider status.'
          )
        }
      })
    return () => { active = false }
  }, [])

  return (
    <div className="stack">
      <PageHeader
        title="Settings"
        description="Provider endpoints and model resource settings are read from local environment configuration."
      />
      {error && <div className="repo-error" role="alert">{error}</div>}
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
