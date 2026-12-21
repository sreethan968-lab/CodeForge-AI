import { primaryNav, secondaryNav } from '../navigation.ts'
import type { BackendStatus, ViewId } from '../types.ts'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useEffect, useState } from 'react'
import { getEvaluationSummary } from '../services/repositoryApi.ts'
import type { EvaluationSummary } from '../services/repositoryApi.ts'

const statusLabels = {
  loading: 'Checking',
  connected: 'Connected',
  unreachable: 'Unreachable',
} as const

type OverviewViewProps = {
  status: BackendStatus
  onOpen: (view: ViewId) => void
}

export function OverviewView({ status, onOpen }: OverviewViewProps) {
  const areas = [...primaryNav, ...secondaryNav]
  const [evaluation, setEvaluation] = useState<EvaluationSummary | null>(null)
  const [evaluationError, setEvaluationError] = useState('')

  function loadEvaluation() {
    getEvaluationSummary()
      .then(value => {
        setEvaluation(value)
        setEvaluationError('')
      })
      .catch(() => {
        setEvaluation(null)
        setEvaluationError('Unable to load workspace coverage from the evaluation API.')
      })
  }

  useEffect(() => {
    loadEvaluation()
  }, [])

  return (
    <div className="stack">
      <PageHeader
        title="Workspace"
        description="Local code workspace with read-only repository snapshots, symbol indexing, hybrid search, provider-backed RAG, and review-only AI drafts."
      />
      <section className="block" aria-labelledby="connection-heading">
        <h2 id="connection-heading">Connection</h2>
        <KeyValueTable
          label="Backend connection"
          rows={[
            { label: 'Service', value: status.serviceName },
            { label: 'Version', value: status.serviceVersion, mono: true },
            { label: 'Health', value: statusLabels[status.connection] },
            { label: 'Proxy', value: '/api', mono: true },
          ]}
        />
      </section>
      {evaluationError && (
        <div className="repo-error" role="alert">
          {evaluationError}{' '}
          <button type="button" className="button" onClick={loadEvaluation}>
            Retry
          </button>
        </div>
      )}
      {!evaluation && !evaluationError && (
        <div className="surface">
          <p className="muted" style={{ padding: 16 }}>Loading workspace coverage…</p>
        </div>
      )}
      {evaluation && (
        <section className="block" aria-labelledby="coverage-heading">
          <h2 id="coverage-heading">Workspace Coverage</h2>
          <KeyValueTable
            label="Local indexing and workflow coverage"
            rows={[
              { label: 'Repositories', value: String(evaluation.repositories) },
              { label: 'Indexed files', value: String(evaluation.indexed_files) },
              { label: 'Readable files', value: String(evaluation.readable_files) },
              { label: 'Analyzed files', value: String(evaluation.analyzed_files) },
              { label: 'Symbols', value: String(evaluation.symbols) },
              { label: 'Search documents', value: String(evaluation.search_documents) },
              { label: 'Workflow runs', value: String(evaluation.workflow_runs) },
            ]}
          />
        </section>
      )}
      <section className="block" aria-labelledby="areas-heading">
        <h2 id="areas-heading">Areas</h2>
        <table className="data data-nav">
          <caption className="sr-only">Workspace areas</caption>
          <thead>
            <tr>
              <th scope="col">Area</th>
              <th scope="col">Availability</th>
            </tr>
          </thead>
          <tbody>
            {areas.map((area) => (
              <tr key={area.id}>
                <td>
                  <button type="button" className="row-link" onClick={() => onOpen(area.id)}>
                    {area.label}
                  </button>
                </td>
                <td>{area.availability}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}


