import { useEffect, useState } from 'react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  decideRepositoryWorkflowRun,
  listRepositories,
  listRepositoryWorkflowRuns,
} from '../services/repositoryApi.ts'
import type {
  RepositoryMetadata,
  WorkflowRun,
} from '../services/repositoryApi.ts'
import { preferredRepository } from '../services/repositorySelection.ts'

export function ActivityView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [runs, setRuns] = useState<WorkflowRun[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadRuns(id: string, active: boolean) {
    if (!id || !active) return
    try {
      const next = await listRepositoryWorkflowRuns(id)
      if (active) setRuns(next)
    } catch (err) {
      if (active) setError(err instanceof Error ? err.message : 'Unable to load workflow runs.')
    }
  }

  useEffect(() => {
    let active = true
    listRepositories()
      .then(items => {
        if (!active) return
        setRepositories(items)
        if (items.length > 0) {
          const initial = preferredRepository(items)
          setRepositoryId(initial?.id ?? '')
          if (initial) void loadRuns(initial.id, active)
        }
      })
      .catch(err => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load repositories.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  async function decide(runId: string, decision: 'approve' | 'reject') {
    try {
      await decideRepositoryWorkflowRun(repositoryId, runId, decision)
      await loadRuns(repositoryId, true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update workflow run.')
    }
  }

  return (
    <div className="stack">
      <PageHeader
        title="Activity"
        description="Persisted workflow approvals and decisions. No command or code execution is enabled."
      />

      {loading ? (
        <div className="surface">
          <EmptyState title="Loading activity" description="Retrieving workflow runs." />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState title="No repositories" description="Workflow activity will appear after a repository is imported." />
        </div>
      ) : (
        <>
          <label className="field" htmlFor="activity-repository">
            <span>Repository</span>
            <select
              id="activity-repository"
              className="input"
              value={repositoryId}
              onChange={event => {
                setRepositoryId(event.target.value)
                setRuns([])
                void loadRuns(event.target.value, true)
              }}
            >
              {repositories.map(repository => (
                <option value={repository.id} key={repository.id}>
                  {repository.owner}/{repository.name}
                </option>
              ))}
            </select>
          </label>

          {error && <div className="repo-error" role="alert">{error}</div>}

          {runs.length === 0 ? (
            <div className="surface">
              <EmptyState title="No workflow runs" description="Created plans can be submitted for approval here." />
            </div>
          ) : (
            <table className="data">
              <caption className="sr-only">Workflow activity</caption>
              <thead>
                <tr>
                  <th scope="col">Time</th>
                  <th scope="col">Workflow</th>
                  <th scope="col">Status</th>
                  <th scope="col">Decision</th>
                </tr>
              </thead>
              <tbody>
                {runs.map(run => (
                  <tr key={run.run_id}>
                    <td className="mono">{run.created_at}</td>
                    <td>
                      <strong>{run.kind}</strong>
                      <div>{run.summary}</div>
                      {run.details && (
                        <details>
                          <summary>Review draft</summary>
                          <pre><code>{run.details}</code></pre>
                        </details>
                      )}
                    </td>
                    <td>{run.status}</td>
                    <td>
                      {run.status === 'pending_approval' ? (
                        <div className="toolbar toolbar-end">
                          <button className="button" type="button" onClick={() => decide(run.run_id, 'approve')}>
                            Approve
                          </button>
                          <button className="button" type="button" onClick={() => decide(run.run_id, 'reject')}>
                            Reject
                          </button>
                        </div>
                      ) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </div>
  )
}
