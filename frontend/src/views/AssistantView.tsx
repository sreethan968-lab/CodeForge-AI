import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ModelSelector } from '../components/ModelSelector.tsx'
import {
  listRepositories,
  queryRepositoryRAG,
  indexRepositoryEmbeddings,
  getProviderStatus,
} from '../services/repositoryApi.ts'
import { preferredRepository } from '../services/repositorySelection.ts'
import type {
  RAGResponse,
  ProviderStatus,
  RepositoryMetadata,
} from '../services/repositoryApi.ts'
import type { AIProvider } from '../types.ts'

export function AssistantView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [message, setMessage] = useState('')
  const [response, setResponse] = useState<RAGResponse | null>(null)
  const [comparisonResponse, setComparisonResponse] = useState<RAGResponse | null>(null)
  const [providerStatus, setProviderStatus] = useState<ProviderStatus | null>(null)
  const [selectedProvider, setSelectedProvider] = useState<AIProvider>('ollama')
  const [comparisonMode, setComparisonMode] = useState(false)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [providerError, setProviderError] = useState('')
  const [indexing, setIndexing] = useState(false)
  const [showVerification, setShowVerification] = useState(false)
  const comparisonAvailable = Boolean(
    providerStatus?.openai_configured && providerStatus?.llm_available,
  )
  const comparisonActive = comparisonMode && comparisonAvailable

  useEffect(() => {
    let active = true
    listRepositories()
      .then(items => {
        if (!active) return
        setRepositories(items)
        if (items.length > 0) setRepositoryId(preferredRepository(items)?.id ?? '')
      })
      .catch(err => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load repositories.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true
    getProviderStatus()
      .then(value => {
        if (active) {
          setProviderStatus(value)
          setProviderError('')
          const preferred: AIProvider =
            value.openai_configured && value.llm_available ? 'openai' : 'ollama'
          setSelectedProvider(preferred)
        }
      })
      .catch(err => {
        if (active) {
          setProviderError(
            err instanceof Error
              ? err.message
              : 'Unable to load provider availability.'
          )
        }
      })
    return () => { active = false }
  }, [])

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!repositoryId || message.trim().length < 2 || sending) return
    setSending(true)
    setError('')
    setResponse(null)
    setComparisonResponse(null)
    try {
      if (comparisonActive) {
        await runComparison()
      } else {
        await runQuery(selectedProvider)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to query the assistant.')
    } finally {
      setSending(false)
    }
  }

  async function runQuery(provider: AIProvider) {
    if (!repositoryId || message.trim().length < 2) return
    const result = await queryRepositoryRAG(repositoryId, message.trim(), provider)
    setResponse(result)
  }

  async function runComparison() {
    if (!repositoryId || message.trim().length < 2) return
    const providers: AIProvider[] = ['ollama', 'openai']
    let failed = ''
    for (const provider of providers) {
      const usable =
        provider === 'ollama'
          ? Boolean(providerStatus?.llm_available)
          : Boolean(providerStatus?.openai_configured && providerStatus?.llm_available)
      if (!usable) continue
      try {
        const result = await queryRepositoryRAG(repositoryId, message.trim(), provider)
        if (provider === 'ollama') setResponse(result)
        else setComparisonResponse(result)
      } catch (err) {
        failed += `${provider}: ${err instanceof Error ? err.message : 'failed'}. `
      }
    }
    if (failed) setError(failed)
  }

  async function handleEmbeddingIndex() {
    if (!repositoryId || indexing) return
    setIndexing(true)
    setError('')
    try {
      const summary = await indexRepositoryEmbeddings(repositoryId)
      const continuation = summary.more_chunks_available
        ? ' More chunks remain; click Index embeddings again to continue.'
        : ' All available chunks are indexed.'
      setResponse({
        repository_id: repositoryId,
        answer: `Indexed ${summary.indexed_chunks} real embedding chunks in ${summary.duration_ms.toFixed(1)} ms; ${summary.skipped_chunks} skipped.${continuation}`,
        citations: [],
        provider: summary.provider,
        model: summary.model,
        retrieval_mode: 'none',
        retrieval_ms: 0,
        generation_ms: 0,
        context_chars: 0,
        input_tokens: 0,
        output_tokens: 0,
        total_tokens: 0,
        verification_report: null,
        retry_count: 0,
        sufficient_evidence: null,
        abstained: false,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to index embeddings.')
    } finally {
      setIndexing(false)
    }
  }

  return (
    <div className="stack stack-fill">
      <PageHeader
        title="Assistant"
        description="A repository-grounded assistant with verified source locations. Generated advice and patches remain review-only."
      />

      {loading ? (
        <div className="surface">
          <EmptyState title="Loading repositories" description="Retrieving repository metadata." />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState title="No repositories" description="Import and index a repository before asking a question." />
        </div>
      ) : (
        <section className="assistant" aria-label="Assistant thread">
          <div className="toolbar">
            <label className="field" htmlFor="assistant-repository">
              <span>Repository</span>
              <select
                id="assistant-repository"
                className="input"
                value={repositoryId}
                onChange={event => {
                  setRepositoryId(event.target.value)
                  setResponse(null)
                  setComparisonResponse(null)
                  setError('')
                }}
              >
                {repositories.map(repository => (
                  <option value={repository.id} key={repository.id}>
                    {repository.owner}/{repository.name}
                  </option>
                ))}
              </select>
            </label>
            {providerStatus && (
              <>
                <ModelSelector
                  status={providerStatus}
                  value={selectedProvider}
                  onChange={setSelectedProvider}
                  disabled={sending}
                />
                <div className="provider-status mono">
                  LLM: {providerStatus.llm_available
                    ? `${providerStatus.llm_provider}/${providerStatus.llm_model}`
                    : `${providerStatus.llm_provider} unavailable`}
                  {' · '}Embeddings: {providerStatus.embedding_available
                    ? `${providerStatus.embedding_provider}/${providerStatus.embedding_model}`
                    : `${providerStatus.embedding_provider} unavailable`}
                  {' · '}OpenAI: {providerStatus.openai_configured ? 'configured' : 'not configured'}
                  {' · '}Qdrant: {providerStatus.qdrant_configured ? 'available' : 'unavailable'}
                </div>
              </>
            )}
            <button
              className="button"
              type="button"
              onClick={handleEmbeddingIndex}
              disabled={!repositoryId || indexing}
            >
              {indexing && <LoaderCircle size={15} className="repo-spinner" />}
              Index embeddings
            </button>
          </div>

          <div className="toolbar" style={{ marginTop: 10, gap: 8 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '12px', color: 'var(--muted)' }}>
              <input
                type="checkbox"
                checked={comparisonActive}
                disabled={!comparisonAvailable}
                onChange={() => {
                  setComparisonMode(!comparisonMode)
                  setResponse(null)
                  setComparisonResponse(null)
                }}
              />
              <span
                style={{ cursor: comparisonAvailable ? 'pointer' : 'not-allowed' }}
                onClick={() => {
                  if (comparisonAvailable) {
                    setComparisonMode(!comparisonMode)
                    setResponse(null)
                    setComparisonResponse(null)
                  }
                }}
              >
                Model comparison
              </span>
            </label>
            {!comparisonAvailable && (
              <span className="muted" style={{ fontSize: 11 }}>
                Comparison needs Ollama + OpenAI; only Ollama is available here.
              </span>
            )}
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '12px', color: 'var(--muted)' }}>
              <input
                type="checkbox"
                checked={showVerification}
                onChange={() => setShowVerification(!showVerification)}
              />
              <span>Show verification</span>
            </label>
          </div>

          <div className="assistant-thread">
            {providerError && (
              <div className="repo-error" role="alert">{providerError}</div>
            )}
            {error && <div className="repo-error" role="alert">{error}</div>}
            {!response && !comparisonResponse ? (
              <EmptyState
                title="No grounded answer"
                description="Ask about a symbol or implementation concept. Build the Code Search index first."
              />
            ) : (
              <>
                {comparisonActive && comparisonResponse ? (
                  <div className="split">
                    <div className="surface pane">
                      <div style={{ fontSize: '11px', color: 'var(--muted)', marginBottom: 8 }}>Local Ollama</div>
                      <RenderAnswer answer={response} showVerification={showVerification} />
                    </div>
                    <div className="surface pane">
                      <div style={{ fontSize: '11px', color: 'var(--muted)', marginBottom: 8 }}>OpenAI (cloud)</div>
                      <RenderAnswer answer={comparisonResponse} showVerification={showVerification} />
                    </div>
                  </div>
                ) : (
                  <RenderAnswer answer={response} showVerification={showVerification} />
                )}
              </>
            )}
          </div>

          <form className="composer" onSubmit={handleSend}>
            <label className="field" htmlFor="assistant-message">
              <span>Message</span>
              <textarea
                id="assistant-message"
                value={message}
                onChange={event => setMessage(event.target.value)}
                placeholder="Ask about a symbol or implementation concept"
              />
            </label>
            <button
              className="button"
              type="submit"
              disabled={!repositoryId || message.trim().length < 2 || sending}
            >
              {sending && <LoaderCircle size={15} className="repo-spinner" />}
              {comparisonActive ? 'Compare models' : 'Send'}
            </button>
          </form>
        </section>
      )}
    </div>
  )
}

function RenderAnswer({ answer, showVerification }: { answer: RAGResponse | null; showVerification: boolean }) {
  if (!answer) return <EmptyState title="No answer" description="Provider unavailable for this model." />
  return (
    <div className="assistant-answer">
      <p>{answer.answer}</p>
      <p className="mono" style={{ fontSize: '11px', color: 'var(--muted)' }}>
        Retrieval {answer.retrieval_ms.toFixed(1)} ms ·
        LLM {answer.generation_ms.toFixed(1)} ms ·
        Context {answer.context_chars} chars ·
        Tokens {answer.total_tokens} ({answer.input_tokens} in / {answer.output_tokens} out)
      </p>
      {answer.abstained && (
        <p className="mono" style={{ fontSize: '11px', color: '#fca5a5' }}>
          Evidence-aware abstention: insufficient grounded evidence after {answer.retry_count} bounded retrieval attempt(s).
        </p>
      )}
      {!answer.abstained && answer.retry_count > 0 && (
        <p className="mono" style={{ fontSize: '11px', color: 'var(--muted)' }}>
          Adaptive retrieval: {answer.retry_count} bounded retry attempt(s).
        </p>
      )}
      {showVerification && answer.verification_report && (
        <div style={{ marginTop: 12, borderTop: '1px solid var(--border)', paddingTop: 10 }}>
          <p style={{ fontSize: '11px', color: 'var(--muted)', marginBottom: 6 }}>Claim verification</p>
          <VerificationPanel report={answer.verification_report} />
        </div>
      )}
      {answer.citations.map(item => (
        <article
          className="surface search-result"
          key={`${item.path}:${item.object_id}:${item.start_line}`}
        >
          <div className="search-result-heading">
            <strong className="mono">{item.path}</strong>
            <span>{item.language} · line {item.start_line}</span>
          </div>
          <pre><code>{item.snippet}</code></pre>
        </article>
      ))}
    </div>
  )
}

function VerificationPanel({ report }: { report: any }) {
  const summary = {
    total: report.total_claims ?? 0,
    supported: report.summary?.supported ?? 0,
    contradicted: report.summary?.contradicted ?? 0,
    insufficient: report.summary?.insufficient_evidence ?? 0,
  }
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, fontSize: '11px' }}>
      <div style={{ padding: 6, border: '1px solid var(--border)', borderRadius: 4, background: 'var(--surface)' }}>
        <div style={{ color: 'var(--muted)', fontSize: '10px' }}>Claims</div>
        <div style={{ color: 'var(--text)' }}>{summary.total}</div>
      </div>
      <div style={{ padding: 6, border: '1px solid var(--border)', borderRadius: 4, background: 'var(--surface)' }}>
        <div style={{ color: '#4ade80', fontSize: '10px' }}>Supported</div>
        <div style={{ color: 'var(--text)' }}>{summary.supported}</div>
      </div>
      <div style={{ padding: 6, border: '1px solid var(--border)', borderRadius: 4, background: 'var(--surface)' }}>
        <div style={{ color: '#fca5a5', fontSize: '10px' }}>Contradicted / insufficient</div>
        <div style={{ color: 'var(--text)' }}>{summary.contradicted + summary.insufficient}</div>
      </div>
    </div>
  )
}
