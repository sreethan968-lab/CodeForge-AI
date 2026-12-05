import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  listRepositories,
  queryRepositoryAssistant,
} from '../services/repositoryApi.ts'
import type {
  AssistantResponse,
  RepositoryMetadata,
} from '../services/repositoryApi.ts'

export function AssistantView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [message, setMessage] = useState('')
  const [response, setResponse] = useState<AssistantResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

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

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!repositoryId || message.trim().length < 2 || sending) return
    setSending(true)
    setError('')
    try {
      setResponse(await queryRepositoryAssistant(repositoryId, message.trim()))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to query the assistant.')
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="stack stack-fill">
      <PageHeader
        title="Assistant"
        description="A local evidence-grounded assistant that only cites indexed repository matches. No model provider or code changes."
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
          </div>

          <div className="assistant-thread">
            {error && <div className="repo-error" role="alert">{error}</div>}
            {!response ? (
              <EmptyState
                title="No grounded answer"
                description="Ask about a symbol or implementation concept. Build the Code Search index first."
              />
            ) : (
              <div className="assistant-answer">
                <p>{response.answer}</p>
                {response.evidence.map(item => (
                  <article className="surface search-result" key={`${item.path}:${item.object_id}`}>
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
