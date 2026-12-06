import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  createRepositoryAgentDraft,
  createRepositoryWorkflowRun,
  createRepositoryWorkflowPlan,
  listRepositories,
} from '../services/repositoryApi.ts'
import type {
  AgentDraft,
  RepositoryMetadata,
  WorkflowKind,
  WorkflowPlan,
} from '../services/repositoryApi.ts'

export function TestsView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [kind, setKind] = useState<WorkflowKind>('test')
  const [query, setQuery] = useState('')
  const [plan, setPlan] = useState<WorkflowPlan | null>(null)
  const [draft, setDraft] = useState<AgentDraft | null>(null)
  const [submittedRunId, setSubmittedRunId] = useState('')
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState('')

  function clearDraft() {
    setPlan(null)
    setDraft(null)
    setSubmittedRunId('')
  }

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

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!repositoryId || query.trim().length < 2 || creating) return
    setCreating(true)
    setError('')
    try {
      setPlan(await createRepositoryWorkflowPlan(
        repositoryId,
        kind,
        query.trim(),
      ))
      setDraft(await createRepositoryAgentDraft(
        repositoryId,
        kind,
        query.trim(),
      ))
      setSubmittedRunId('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create workflow plan.')
    } finally {
      setCreating(false)
    }
  }

  async function submitForApproval() {
    if (!plan || !draft || !repositoryId) return
    try {
      const run = await createRepositoryWorkflowRun(
        repositoryId,
        kind,
        `${plan.summary} Query: ${query.trim()}`,
        draft.draft,
      )
      setSubmittedRunId(run.run_id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit for approval.')
    }
  }

  return (
    <div className="stack">
      <PageHeader
        title="Workflow Plans"
        description="Create read-only debugging, refactoring, or test plans from grounded repository matches."
      />

      {loading ? (
        <div className="surface">
          <EmptyState title="Loading repositories" description="Retrieving repository metadata." />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState title="No repositories" description="Import a repository before creating a workflow plan." />
        </div>
      ) : (
        <>
          <form className="toolbar" onSubmit={handleCreate}>
            <label className="field" htmlFor="workflow-repository">
              <span>Repository</span>
              <select
                id="workflow-repository"
                className="input"
                value={repositoryId}
                onChange={event => {
                  setRepositoryId(event.target.value)
                  clearDraft()
                }}
              >
                {repositories.map(repository => (
                  <option value={repository.id} key={repository.id}>
                    {repository.owner}/{repository.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="field" htmlFor="workflow-kind">
              <span>Workflow</span>
              <select
                id="workflow-kind"
                className="input"
                value={kind}
                onChange={event => {
                  setKind(event.target.value as WorkflowKind)
                  clearDraft()
                }}
              >
                <option value="debug">Debug</option>
                <option value="refactor">Refactor</option>
                <option value="test">Test</option>
              </select>
            </label>

            <label className="field" htmlFor="workflow-query">
              <span>Symbol or behavior</span>
              <input
                id="workflow-query"
                className="input"
                value={query}
                onChange={event => {
                  setQuery(event.target.value)
                  clearDraft()
                }}
                placeholder="SearchEngine.findRelevantDocument"
              />
            </label>

            <button
              className="button"
              type="submit"
              disabled={!repositoryId || query.trim().length < 2 || creating}
            >
              {creating && <LoaderCircle size={15} className="repo-spinner" />}
              Create plan
            </button>
          </form>

          {error && <div className="repo-error" role="alert">{error}</div>}

          {!plan ? (
            <div className="surface">
              <EmptyState
                title="No workflow plan"
                description="Plans are generated only from repository evidence and do not execute or modify code."
              />
            </div>
          ) : (
            <>
              <section className="block">
                <h2>{plan.summary}</h2>
                <ol className="workflow-steps">
                  {plan.steps.map(step => (
                    <li key={step.title}>
                      <strong>{step.title}</strong>
                      <p>{step.description}</p>
                    </li>
                  ))}
                </ol>
                {plan.evidence.length > 0 && (
                  <div className="search-results">
                    {plan.evidence.map(item => (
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
              </section>
              {draft && (
                <section className="block">
                  <h2>{draft.summary}</h2>
                  <div className="agent-draft">
                    <span className="mono">
                      {draft.provider}/{draft.model} · review only · retrieval {draft.retrieval_ms.toFixed(1)} ms · generation {draft.generation_ms.toFixed(1)} ms · context {draft.context_chars} chars
                    </span>
                    <p className="muted">
                      Model output may be incorrect. Verify each claim and source before using it.
                    </p>
                    <pre><code>{draft.draft}</code></pre>
                    {draft.evidence.length > 0 && (
                      <div className="search-results">
                        {draft.evidence.map(item => (
                          <article
                            className="surface search-result"
                            key={`${item.path}:${item.object_id}:${item.start_line}`}
                          >
                            <div className="search-result-heading">
                              <strong className="mono">{item.path}</strong>
                              <span>{item.language} · lines {item.start_line}-{item.end_line}</span>
                            </div>
                            <pre><code>{item.snippet}</code></pre>
                          </article>
                        ))}
                      </div>
                    )}
                    <div className="toolbar">
                      <button
                        className="button"
                        type="button"
                        onClick={submitForApproval}
                        disabled={!!submittedRunId}
                      >
                        {submittedRunId ? 'Pending approval' : 'Submit for approval'}
                      </button>
                      {submittedRunId && (
                        <span className="mono">
                          Run {submittedRunId.slice(0, 12)} · review in Activity
                        </span>
                      )}
                    </div>
                  </div>
                </section>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}
