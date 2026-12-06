import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  listRepositories,
  queryRepositoryRAG,
  indexRepositoryEmbeddings,
  getProviderStatus,
} from '../services/repositoryApi.ts'
import type {
  RAGResponse,
  ProviderStatus,
  RepositoryMetadata,
} from '../services/repositoryApi.ts'

export function AssistantView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [message, setMessage] = useState('')
  const [response, setResponse] = useState<RAGResponse | null>(null)
  const [providerStatus, setProviderStatus] = useState<ProviderStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [providerError, setProviderError] = useState('')
  const [indexing, setIndexing] = useState(false)

  useEffect(() => {
    let active = true
    listRepositories()
      .then(items => {
        if (!active) return
        setRepositories(items)
        if (items.length > 0) setRepositoryId(items[0].id)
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
    try {
      setResponse(await queryRepositoryRAG(repositoryId, message.trim()))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to query the assistant.')
    } finally {
      setSending(false)
    }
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
              <div className="provider-status mono">
                LLM: {providerStatus.llm_available
                  ? `${providerStatus.llm_provider}/${providerStatus.llm_model}`
                  : `${providerStatus.llm_provider} unavailable`}
                {' · '}Embeddings: {providerStatus.embedding_available
                  ? `${providerStatus.embedding_provider}/${providerStatus.embedding_model}`
                  : `${providerStatus.embedding_provider} unavailable`}
                {' · '}Qdrant: {providerStatus.qdrant_configured ? 'available' : 'unavailable'}
              </div>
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

          <div className="assistant-thread">
            {providerError && (
              <div className="repo-error" role="alert">{providerError}</div>
            )}
            {error && <div className="repo-error" role="alert">{error}</div>}
            {!response ? (
              <EmptyState
                title="No grounded answer"
                description="Ask about a symbol or implementation concept. Build the Code Search index first."
              />
            ) : (
              <div className="assistant-answer">
                <p>{response.answer}</p>
                {(response.retrieval_ms > 0 || response.generation_ms > 0) && (
                  <p className="mono">
                    Retrieval {response.retrieval_ms.toFixed(1)} ms ·
                    LLM {response.generation_ms.toFixed(1)} ms ·
                    Context {response.context_chars} chars
                  </p>
                )}
                {response.citations.map(item => (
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
              Send
            </button>
          </form>
        </section>
      )}
    </div>
  )
}
