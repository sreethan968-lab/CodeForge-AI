import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Download } from 'lucide-react'

import '../styles/research.css'

import {
  BarChart,
  ConfusionMatrix,
  DeltaBarChart,
  FilterBar,
  KpiCard,
  ProgressPanel,
  QuestionDrawer,
  ThemeToggle,
  type ResearchFilters,
} from '../components/research/researchComponents.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import {
  exportPayloadJson,
  exportQuestionsCsv,
  exportQuestionsJson,
  getDashboard,
  listExperiments,
  setPaused,
} from '../services/researchApi.ts'
import type {
  DashboardPayload,
  ExperimentSummary,
  QuestionSummary,
} from '../services/researchApi.ts'

const INITIAL_FILTERS: ResearchFilters = {
  search: '',
  suite: 'all',
  config: '',
  repo: '',
  category: '',
  split: 'all',
  correction: '',
}

function estimate(value: unknown): number | null {
  if (typeof value === 'number') return value
  if (value && typeof value === 'object' && 'estimate' in value) {
    const estimate = (value as { estimate?: unknown }).estimate
    return typeof estimate === 'number' ? estimate : null
  }
  return null
}

function formatValue(value: number | null | undefined, digits = 3): string {
  return value === null || value === undefined ? 'N/A' : value.toFixed(digits)
}

function formatMs(value: number | null): string {
  return value === null ? 'N/A' : `${Math.round(value).toLocaleString()} ms`
}

function pickExperiment(
  experiments: ExperimentSummary[],
  current: string,
): ExperimentSummary {
  const find = (query: string) => experiments.find((entry) => entry.query === query)
  const full = find('phase6.2')
  if (full && (full.state === 'complete' || (full.completed_pairs ?? 0) > 0)) return full
  const pilot =
    find('phase6.2/pilot') ??
    experiments.find((entry) => entry.query.startsWith('phase6.2/'))
  if (pilot && ((pilot.completed_pairs ?? 0) > 0 || pilot.state === 'running')) return pilot
  return find('phase6.1-after') ?? experiments[0] ?? {
    name: current,
    query: current,
    path: '',
    experiment_version: null,
    state: 'unknown',
    completed_pairs: null,
    expected_pairs: null,
    percent_complete: null,
    eta_seconds: null,
    model: null,
    index: null,
    frozen_index: null,
    benchmark_rows: 0,
    ablation_rows: 0,
  }
}

function configEntries(payload: DashboardPayload) {
  return Object.entries(payload.summary.by_suite_config).map(([key, aggregate]) => {
    const [suite, config] = key.split(':')
    return { key, suite, config, aggregate }
  })
}

function suiteConfig(
  payload: DashboardPayload,
  suite: string,
  config: string,
) {
  return payload.summary.by_suite_config[`${suite}:${config}`] ?? null
}

function breakdownRows(
  payload: DashboardPayload,
  key: 'by_category' | 'by_repo' | 'by_split',
) {
  return Object.entries(payload.summary[key] ?? {}).map(([name, aggregate]) => ({
    name,
    n: aggregate.n ?? 0,
    abstention: estimate(aggregate.abstention_accuracy),
    recall: estimate(aggregate.reference_recall_mean),
    unsupported: estimate(aggregate.unsupported_claim_rate),
    wall: estimate(aggregate.wall_ms_mean),
  }))
}

function abstentionMatrix(abstention: Record<string, any>): number[][] {
  const matrix = abstention?.matrix
  if (!matrix) return [[0, 0], [0, 0]]
  return [
    [matrix.predicted_abstain?.actual_abstain ?? 0, matrix.predicted_abstain?.actual_answer ?? 0],
    [matrix.predicted_answer?.actual_abstain ?? 0, matrix.predicted_answer?.actual_answer ?? 0],
  ]
}

function claimMatrix(verifier: Record<string, any> | null): number[][] {
  const labels = ['supported', 'contradicted', 'insufficient_evidence']
  const matrix = verifier?.confusion_matrix
  if (!matrix) return labels.map(() => labels.map(() => 0))
  return labels.map((truth) => labels.map((prediction) => Number(matrix[truth]?.[prediction] ?? 0)))
}

function BreakdownTable({
  title,
  rows,
  ariaLabel,
}: {
  title: string
  rows: Array<{ name: string; n: number; abstention: number | null; recall: number | null; unsupported: number | null; wall: number | null }>
  ariaLabel: string
}) {
  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>{title}</h2>
      </header>
      {rows.length === 0 ? (
        <p className="research-empty">{ariaLabel}</p>
      ) : (
        <div className="research-table-scroll">
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Category / repo / split</th>
                <th scope="col">n</th>
                <th scope="col">Abstention acc.</th>
                <th scope="col">Reference recall</th>
                <th scope="col">Unsupported rate</th>
                <th scope="col">Wall ms mean</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.name}>
                  <td>{row.name}</td>
                  <td>{row.n}</td>
                  <td>{formatValue(row.abstention)}</td>
                  <td>{formatValue(row.recall)}</td>
                  <td>{formatValue(row.unsupported)}</td>
                  <td>{formatMs(row.wall)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function BeforeAfterTable({ payload }: { payload: DashboardPayload }) {
  const byConfig = payload.before_after_phase61_after.by_config
  const configs = Object.keys(byConfig)
  if (configs.length === 0) {
    return (
      <section className="research-card">
        <div className="research-empty">No Phase 6.1 after rows are available for paired comparison.</div>
      </section>
    )
  }
  const metrics = [
    'reference_recall',
    'citation_precision',
    'unsupported_claim_rate',
    'wall_ms',
    'retry_count',
  ]
  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>Before/after by configuration</h2>
        <span className="research-muted">Paired bootstrap over common question/config pairs</span>
      </header>
      <div className="research-table-scroll">
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Config</th>
              <th scope="col">Metric</th>
              <th scope="col">Before</th>
              <th scope="col">After</th>
              <th scope="col">Delta</th>
              <th scope="col">95% CI</th>
              <th scope="col">Pairs</th>
            </tr>
          </thead>
          <tbody>
            {configs.flatMap((config) =>
              byConfig[config].comparisons
                .filter((comparison) => metrics.includes(comparison.metric))
                .map((comparison) => (
                  <tr key={`${config}-${comparison.metric}`}>
                    <td>{config}</td>
                    <td>{comparison.metric}</td>
                    <td>{formatValue(comparison.before)}</td>
                    <td>{formatValue(comparison.after)}</td>
                    <td>{formatValue(comparison.delta)}</td>
                    <td>
                      {comparison.ci_low == null || comparison.ci_high == null
                        ? 'N/A'
                        : `${formatValue(comparison.ci_low)} to ${formatValue(comparison.ci_high)}`}
                    </td>
                    <td>{comparison.n_pairs}</td>
                  </tr>
                ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}

type FailureExample = {
  question_id: string
  config: string
  suite: string
  reasons: string[]
  [key: string]: unknown
}

function FailuresTable({
  payload,
  onInspect,
}: {
  payload: DashboardPayload
  onInspect: (questionId: string, config: string) => void
}) {
  const examples: FailureExample[] = payload.summary.failures.examples ?? []
  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>Failure analysis</h2>
        <span className="research-muted">
          {payload.summary.failures.total_failure_rows} flagged rows · per suite/config
        </span>
      </header>
      {examples.length === 0 ? (
        <p className="research-empty">No flagged rows for this experiment.</p>
      ) : (
        <div className="research-table-scroll">
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Question</th>
                <th scope="col">Config</th>
                <th scope="col">Suite</th>
                <th scope="col">Reasons</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {examples.map((example, index) => {
                const match = payload.questions.find(
                  (row) =>
                    row.question_id === example.question_id &&
                    row.config === example.config,
                )
                return (
                  <tr key={`${example.question_id}-${example.config}-${index}`}>
                    <td>{example.question_id}</td>
                    <td>{example.config}</td>
                    <td>{example.suite}</td>
                    <td>{example.reasons.join('; ')}</td>
                    <td>
                      <button
                        type="button"
                        className="research-small-button"
                        onClick={() => match && onInspect(match.question_id, match.config)}
                        disabled={!match}
                      >
                        {match ? 'Inspect' : 'Not loaded'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export function ResearchDashboardView() {
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([])
  const [experimentQuery, setExperimentQuery] = useState('phase6.1-after')
  const [payload, setPayload] = useState<DashboardPayload | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [ready, setReady] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const [filters, setFilters] = useState<ResearchFilters>(INITIAL_FILTERS)
  const [selectedRow, setSelectedRow] = useState<QuestionSummary | null>(null)
  const [pauseBusy, setPauseBusy] = useState(false)
  const [pauseOverride, setPauseOverride] = useState<boolean | null>(null)
  const [theme, setTheme] = useState<'light' | 'dark'>(() =>
    window.localStorage.getItem('codeforge-research-theme') === 'light' ? 'light' : 'dark',
  )
  const initialQuery = useRef(experimentQuery)

  useEffect(() => {
    let active = true
    listExperiments()
      .then((data) => {
        if (!active) return
        setExperiments(data.experiments)
        const preferred = pickExperiment(data.experiments, initialQuery.current)
        setExperimentQuery(preferred.query)
        setReady(true)
      })
      .catch((cause: unknown) => {
        if (!active) return
        setError(cause instanceof Error ? cause.message : 'Unable to load experiments.')
        setReady(true)
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!ready) return
    let active = true
    getDashboard(experimentQuery)
      .then((data) => {
        if (active) setPayload(data)
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Unable to load dashboard data.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [ready, experimentQuery, refreshKey])

  const filteredRows = useMemo(() => {
    if (!payload) return []
    const search = filters.search.trim().toLowerCase()
    return payload.questions.filter((row) => {
      if (filters.suite !== 'all' && row.suite !== filters.suite) return false
      if (filters.split !== 'all' && row.split !== filters.split) return false
      if (filters.config && !row.config.toLowerCase().includes(filters.config.toLowerCase())) return false
      if (filters.repo && !row.repo.toLowerCase().includes(filters.repo.toLowerCase())) return false
      if (filters.category && !row.category.toLowerCase().includes(filters.category.toLowerCase())) return false
      if (filters.correction && !(row.correction_id ?? '').toLowerCase().includes(filters.correction.toLowerCase())) return false
      if (search) {
        const haystack = [
          row.question_id,
          row.question,
          row.question_original,
          row.config,
          row.suite,
          row.repo,
          row.category,
        ]
          .filter((value): value is string => Boolean(value))
          .join(' ')
          .toLowerCase()
        if (!haystack.includes(search)) return false
      }
      return true
    })
  }, [payload, filters])

  const entries = useMemo(() => (payload ? configEntries(payload) : []), [payload])
  const benchmarkEntries = entries.filter((entry) => entry.suite === 'benchmark')
  const ablationEntries = entries.filter((entry) => entry.suite === 'ablations')
  const verifiedEntries = entries.filter((entry) => (entry.aggregate.claims_total ?? 0) > 0)

  const adaptiveBenchmark = payload ? suiteConfig(payload, 'benchmark', 'adaptive_hybrid_verified') : null
  const adaptiveAblation = payload ? suiteConfig(payload, 'ablations', 'full_adaptive_verified') : null
  const adaptiveAbstention = payload?.summary.abstention_adaptive
  const verifier = payload?.summary.claim_verification_confusion
  const verifierF1 = verifier?.macro?.f1 ?? null
  const heldOutCount = payload
    ? payload.questions.filter((row) => row.split === 'held_out').length
    : 0
  const heldOutExperimentCount = payload
    ? (payload.experiment.held_out_question_ids?.length ||
        payload.experiment.split_counts?.held_out ||
        0)
    : 0

  const beforeAfter = payload?.before_after_phase61_after.by_config ?? {}
  const deltaLabels = Object.keys(beforeAfter).filter((config) =>
    beforeAfter[config].comparisons.some(
      (comparison) => comparison.metric === 'reference_recall' && comparison.delta !== null,
    ),
  )
  const deltaValues = deltaLabels.map(
    (config) =>
      beforeAfter[config].comparisons.find(
        (comparison) => comparison.metric === 'reference_recall',
      )?.delta ?? 0,
  )
  const deltaLows = deltaLabels.map(
    (config) =>
      beforeAfter[config].comparisons.find(
        (comparison) => comparison.metric === 'reference_recall',
      )?.ci_low ?? null,
  )
  const deltaHighs = deltaLabels.map(
    (config) =>
      beforeAfter[config].comparisons.find(
        (comparison) => comparison.metric === 'reference_recall',
      )?.ci_high ?? null,
  )

  const paused = pauseOverride ?? (payload
    ? Boolean(payload.experiment.pause_file) || payload.experiment.state === 'paused'
    : false)
  const canControl = payload
    ? payload.experiment.state !== 'complete' &&
      (payload.experiment.state === 'running' || paused)
    : false

  async function refresh() {
    setLoading(true)
    setError('')
    setRefreshKey((value) => value + 1)
  }

  async function togglePause() {
    if (!payload || !canControl) return
    const next = !paused
    setPauseOverride(next)
    setPauseBusy(true)
    try {
      await setPaused(experimentQuery, next)
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to change execution state.')
    } finally {
      setPauseBusy(false)
    }
  }

  function inspect(questionId: string, config: string) {
    const match = payload?.questions.find(
      (row) => row.question_id === questionId && row.config === config,
    )
    if (match) setSelectedRow(match)
  }

  function resetFilters() {
    setFilters(INITIAL_FILTERS)
  }

  function handleExperimentChange(query: string) {
    setPauseOverride(null)
    setLoading(true)
    setError('')
    setExperimentQuery(query)
  }

  function updateFilter(key: keyof ResearchFilters, value: string) {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  return (
    <div className="research-dashboard" data-research-theme={theme}>
      <div className="research-topbar">
        <div>
          <span className="research-eyebrow">Phase 7 · Research analytics</span>
          <h1>Research Dashboard</h1>
          <p>
            Actual evaluation rows, confidence intervals, failure analysis, and evidence provenance
            from the frozen-index runs. No placeholder metrics.
          </p>
        </div>
        <div className="research-topbar-actions">
          <span
            className={`research-badge ${payload?.scope.is_preliminary ? 'is-preliminary' : 'is-final'}`}
          >
            {payload?.scope.is_preliminary ? 'Preliminary n=30' : 'Final Phase 6.2'}
            {payload && !payload.scope.complete ? ' · partial' : ''}
          </span>
          <ThemeToggle
            theme={theme}
            onToggle={() => {
              const next = theme === 'dark' ? 'light' : 'dark'
              setTheme(next)
              window.localStorage.setItem('codeforge-research-theme', next)
            }}
          />
          <button
            type="button"
            className="research-small-button"
            onClick={() => payload && exportPayloadJson(payload, experimentQuery)}
            disabled={!payload}
          >
            <Download size={14} aria-hidden="true" /> Payload JSON
          </button>
        </div>
      </div>

      {loading && <div className="research-loading-panel">Loading evaluation results…</div>}
      {error && (
        <div className="research-error-banner" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{error}</span>
          <button type="button" className="research-small-button" onClick={refresh}>
            Retry
          </button>
        </div>
      )}

      {payload && (
        <>
          <div className="research-callout">
            <strong>Held-out isolation.</strong>{' '}
            {heldOutExperimentCount} held-out questions are reported separately
            and were not used for pilot/algorithm tuning. This view has {heldOutCount} held-out rows.
            {payload.scope.is_preliminary
              ? ' This is the preliminary n=30 subset, not the full 100-question benchmark.'
              : ' This is the Phase 6.2 experiment; incomplete pairs remain resumable.'}
          </div>

          <ProgressPanel
            payload={payload}
            pausedOverride={paused}
            canControl={canControl}
            onRefresh={refresh}
            onTogglePause={togglePause}
            pauseBusy={pauseBusy}
          />

          <FilterBar
            experiments={experiments}
            selectedExperiment={experimentQuery}
            onExperimentChange={handleExperimentChange}
            filters={filters}
            onFilterChange={updateFilter}
            onReset={resetFilters}
          />

          <div className="research-kpi-grid">
            <KpiCard
              label="Execution"
              value={`${payload.scope.completed_pairs ?? 0} / ${payload.scope.expected_pairs ?? 0}`}
              detail={`${payload.experiment.state} · ${Math.round(payload.experiment.percent_complete * 100)}%`}
              tone="purple"
            />
            <KpiCard
              label="Adaptive abstention F1"
              value={formatValue(adaptiveAbstention?.f1 ?? null)}
              detail={`P ${formatValue(adaptiveAbstention?.precision ?? null)} · R ${formatValue(adaptiveAbstention?.recall ?? null)} · support ${adaptiveAbstention?.support?.abstain ?? 0} abstain / ${adaptiveAbstention?.support?.answer ?? 0} answer`}
            />
            <KpiCard
              label="Adaptive reference recall"
              value={formatValue(
                estimate(adaptiveBenchmark?.reference_recall_mean) ??
                  estimate(adaptiveAblation?.reference_recall_mean),
              )}
              detail={`Benchmark ${formatValue(estimate(adaptiveBenchmark?.reference_recall_mean))} · full adaptive ${formatValue(estimate(adaptiveAblation?.reference_recall_mean))}`}
            />
            <KpiCard
              label="Adaptive citation precision"
              value={formatValue(estimate(adaptiveBenchmark?.citation_precision_mean))}
              detail={`Full adaptive ${formatValue(estimate(adaptiveAblation?.citation_precision_mean))} · citations must point to indexed files`}
            />
            <KpiCard
              label="Adaptive unsupported claims"
              value={formatValue(estimate(adaptiveBenchmark?.unsupported_claim_rate))}
              detail={`Full adaptive ${formatValue(estimate(adaptiveAblation?.unsupported_claim_rate))} · verified claims only; N/A when not verified`}
              tone="purple"
            />
            <KpiCard
              label="Adaptive wall latency"
              value={formatMs(estimate(adaptiveBenchmark?.wall_ms_mean))}
              detail={`Full adaptive ${formatMs(estimate(adaptiveAblation?.wall_ms_mean))} · retrieval/generation means in charts`}
            />
            <KpiCard
              label="Adaptive retries"
              value={String(adaptiveBenchmark?.retry_rows ?? 0)}
              detail={`Mean retries ${formatValue(estimate(adaptiveBenchmark?.retry_count_mean), 2)} · full adaptive ${adaptiveAblation?.retry_rows ?? 0} rows`}
            />
            <KpiCard
              label="Claim verifier set"
              value={verifier ? String(verifier.n_examples ?? 'N/A') : 'N/A'}
              detail={`Macro F1 ${formatValue(verifierF1)} · labelled verification set, not the n=30 benchmark`}
              tone="muted"
            />
          </div>

          <div className="research-grid">
            <BarChart
              title="Benchmark architecture and retrieval"
              labels={benchmarkEntries.map((entry) => entry.config)}
              series={[
                {
                  label: 'Reference recall',
                  values: benchmarkEntries.map((entry) => estimate(entry.aggregate.reference_recall_mean)),
                },
                {
                  label: 'Citation precision',
                  values: benchmarkEntries.map((entry) => estimate(entry.aggregate.citation_precision_mean)),
                },
                {
                  label: 'Abstention accuracy',
                  values: benchmarkEntries.map((entry) => estimate(entry.aggregate.abstention_accuracy)),
                },
              ]}
              ariaLabel="Benchmark architecture reference recall, citation precision, and abstention accuracy"
              yLabel="Score"
            />
            <BarChart
              title="Ablation retrieval and verification"
              labels={ablationEntries.map((entry) => entry.config)}
              series={[
                {
                  label: 'Reference recall',
                  values: ablationEntries.map((entry) => estimate(entry.aggregate.reference_recall_mean)),
                },
                {
                  label: 'Unsupported claim rate',
                  values: ablationEntries.map((entry) => estimate(entry.aggregate.unsupported_claim_rate)),
                },
                {
                  label: 'Mean retries',
                  values: ablationEntries.map((entry) => estimate(entry.aggregate.retry_count_mean)),
                },
              ]}
              ariaLabel="Ablation reference recall, unsupported claim rate, and mean retries"
              yLabel="Score / mean"
            />
            <BarChart
              title="Latency by configuration"
              labels={entries.map((entry) => `${entry.suite === 'benchmark' ? 'bench' : 'abl'}: ${entry.config}`)}
              series={[
                {
                  label: 'Wall ms',
                  values: entries.map((entry) => estimate(entry.aggregate.wall_ms_mean)),
                },
                {
                  label: 'Retrieval ms',
                  values: entries.map((entry) => estimate(entry.aggregate.retrieval_ms_mean)),
                },
                {
                  label: 'Generation ms',
                  values: entries.map((entry) => estimate(entry.aggregate.generation_ms_mean)),
                },
              ]}
              ariaLabel="Mean wall, retrieval, and generation latency by configuration"
              yLabel="Milliseconds"
            />
            <BarChart
              title="Retries and evidence coverage"
              labels={entries.map((entry) => `${entry.suite === 'benchmark' ? 'bench' : 'abl'}: ${entry.config}`)}
              series={[
                {
                  label: 'Retry rows',
                  values: entries.map((entry) => entry.aggregate.retry_rows ?? 0),
                },
                {
                  label: 'Mean retries',
                  values: entries.map((entry) => estimate(entry.aggregate.retry_count_mean)),
                },
                {
                  label: 'Rows with citations',
                  values: entries.map((entry) => entry.aggregate.rows_with_citations ?? 0),
                },
              ]}
              ariaLabel="Retry rows, mean retries, and rows with citations by configuration"
              yLabel="Count / mean"
            />
            <BarChart
              title="Claims and unsupported claims"
              labels={verifiedEntries.map((entry) => entry.config)}
              series={[
                {
                  label: 'Supported',
                  values: verifiedEntries.map((entry) => entry.aggregate.claims_supported ?? 0),
                },
                {
                  label: 'Unsupported',
                  values: verifiedEntries.map((entry) => entry.aggregate.claims_unsupported ?? 0),
                },
              ]}
              ariaLabel="Claim verification supported and unsupported totals for verified configurations"
              yLabel="Claims"
            />
            <ConfusionMatrix
              title="Abstention confusion matrix (adaptive configurations)"
              matrix={abstentionMatrix(adaptiveAbstention ?? {})}
              rowLabels={['Predicted abstain', 'Predicted answer']}
              colLabels={['Actual abstain', 'Actual answer']}
              ariaLabel="Adaptive abstention confusion matrix"
            />
            <ConfusionMatrix
              title="Claim verification confusion matrix (labelled verifier)"
              matrix={claimMatrix(verifier ?? null)}
              rowLabels={['supported', 'contradicted', 'insufficient_evidence']}
              colLabels={['supported', 'contradicted', 'insufficient_evidence']}
              ariaLabel="Claim verification confusion matrix from the labelled verifier set"
            />
            <DeltaBarChart
              title="Before/after: reference recall delta"
              labels={deltaLabels}
              deltas={deltaValues}
              ciLows={deltaLows}
              ciHighs={deltaHighs}
              ariaLabel="Paired before/after reference recall deltas with confidence intervals"
            />
          </div>

          <div className="research-grid research-grid-tables">
            <BeforeAfterTable payload={payload} />
            <BreakdownTable
              title="By category"
              rows={breakdownRows(payload, 'by_category')}
              ariaLabel="Aggregate metrics by question category"
            />
            <BreakdownTable
              title="By repository"
              rows={breakdownRows(payload, 'by_repo')}
              ariaLabel="Aggregate metrics by repository"
            />
            <BreakdownTable
              title="By split"
              rows={breakdownRows(payload, 'by_split')}
              ariaLabel="Aggregate metrics by development and held-out split"
            />
            <FailuresTable payload={payload} onInspect={inspect} />
          </div>

          <section className="research-card">
            <header className="research-card-header">
              <div>
                <h2>Question and response inspection</h2>
                <span className="research-muted">
                  {filteredRows.length} of {payload.questions.length} rows · click a question for the
                  full answer, citations/snippets, object IDs, retrieval trace, and evidence assessment
                </span>
              </div>
              <div className="research-progress-actions">
                <button
                  type="button"
                  className="research-small-button"
                  onClick={() => exportQuestionsCsv(filteredRows, experimentQuery)}
                  disabled={filteredRows.length === 0}
                >
                  <Download size={14} aria-hidden="true" /> CSV
                </button>
                <button
                  type="button"
                  className="research-small-button"
                  onClick={() => exportQuestionsJson(filteredRows, experimentQuery)}
                  disabled={filteredRows.length === 0}
                >
                  <Download size={14} aria-hidden="true" /> JSON
                </button>
              </div>
            </header>
            {filteredRows.length === 0 ? (
              <EmptyState
                title="No matching rows"
                description="Adjust the filters or reset them to see the loaded evaluation rows."
              />
            ) : (
              <>
                <div className="research-table-scroll">
                  <table className="data research-questions-table">
                    <thead>
                      <tr>
                        <th scope="col">Question</th>
                        <th scope="col">Config</th>
                        <th scope="col">Suite</th>
                        <th scope="col">Repo</th>
                        <th scope="col">Category</th>
                        <th scope="col">Split</th>
                        <th scope="col">Abstain</th>
                        <th scope="col">Recall</th>
                        <th scope="col">Citation precision</th>
                        <th scope="col">Unsupported</th>
                        <th scope="col">Retries</th>
                        <th scope="col">Wall ms</th>
                        <th scope="col">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredRows.slice(0, 500).map((row) => (
                        <tr key={`${row.question_id}-${row.config}-${row.suite}`}>
                          <td>
                            <button
                              type="button"
                              className="row-link"
                              onClick={() => setSelectedRow(row)}
                            >
                              {row.question_id}
                            </button>
                            <span className="research-question-text">{row.question}</span>
                          </td>
                          <td>{row.config}</td>
                          <td>{row.suite}</td>
                          <td>{row.repo}</td>
                          <td>{row.category}</td>
                          <td>{row.split}</td>
                          <td>
                            {row.abstained ? 'Abstained' : 'Answered'} / expected{' '}
                            {row.abstain_expected ? 'yes' : 'no'} · {row.abstention_correct ? 'correct' : 'incorrect'}
                          </td>
                          <td>{formatValue(row.reference_recall)}</td>
                          <td>{formatValue(row.citation_precision)}</td>
                          <td>
                            {row.claims_total > 0
                              ? `${row.claims_unsupported}/${row.claims_total}`
                              : 'N/A'}
                            {row.has_blocking_unsupported_claims ? ' · blocking' : ''}
                          </td>
                          <td>{row.retry_count}</td>
                          <td>{Math.round(row.wall_ms)}</td>
                          <td>
                            {row.error ? (
                              <span className="research-error-text">error</span>
                            ) : row.abstained ? (
                              <span className="research-muted">abstained</span>
                            ) : (
                              <span className="research-ok">answered</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {filteredRows.length > 500 && (
                  <p className="research-muted research-table-note">
                    Showing the first 500 of {filteredRows.length} filtered rows. Use filters or export
                    for the complete set.
                  </p>
                )}
              </>
            )}
          </section>
        </>
      )}

{selectedRow && (
          <QuestionDrawer
            key={`${experimentQuery}:${selectedRow.question_id}:${selectedRow.config}`}
            experiment={experimentQuery}
            row={selectedRow}
            onClose={() => setSelectedRow(null)}
          />
        )}
    </div>
  )
}