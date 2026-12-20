import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  GitBranch,
  Moon,
  Pause,
  Play,
  RefreshCw,
  Server,
  Sun,
  X,
} from 'lucide-react'

import type {
  DashboardPayload,
  ExperimentSummary,
  QuestionSummary,
} from '../../services/researchApi.ts'
import { downloadFile, exportPayloadJson, getRow } from '../../services/researchApi.ts'

const PURPLE = {
  dark: ['#a78bfa', '#8b5cf6', '#c4b5fd', '#6d28d9', '#52525b'],
  light: ['#6d28d9', '#7c3aed', '#a78bfa', '#c4b5fd', '#52525b'],
}

export function ThemeToggle({
  theme,
  onToggle,
}: {
  theme: 'light' | 'dark'
  onToggle: () => void
}) {
  return (
    <button
      type="button"
      className="research-theme-toggle"
      onClick={onToggle}
      aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} dashboard theme`}
    >
      {theme === 'dark' ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
      <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
    </button>
  )
}

export function KpiCard({
  label,
  value,
  detail,
  tone = 'default',
  loading = false,
}: {
  label: string
  value: string
  detail: string
  tone?: 'default' | 'purple' | 'muted'
  loading?: boolean
}) {
  return (
    <article className={`research-kpi ${tone === 'purple' ? 'research-kpi-purple' : ''}`}>
      <span className="research-kpi-label">{label}</span>
      <strong className="research-kpi-value">
        {loading ? <span className="research-muted">Loading…</span> : value}
      </strong>
      <span className="research-kpi-detail">{detail}</span>
    </article>
  )
}

type ChartSeries = {
  label: string
  values: Array<number | null>
  color?: string
}

export function BarChart({
  title,
  labels,
  series,
  ariaLabel,
  yLabel = 'Score',
  height = 320,
}: {
  title: string
  labels: string[]
  series: ChartSeries[]
  ariaLabel: string
  yLabel?: string
  height?: number
}) {
  const [showTable, setShowTable] = useState(false)
  const width = 760
  const margin = { top: 24, right: 20, bottom: 64, left: 64 }
  const chartWidth = width - margin.left - margin.right
  const chartHeight = height - margin.top - margin.bottom
  const allValues = series.flatMap((item) => item.values).filter((value): value is number => typeof value === 'number')
  const maxValue = Math.max(1, ...allValues)
  const band = chartWidth / Math.max(1, labels.length)
  const groupWidth = band / Math.max(1, series.length)
  const barWidth = Math.max(2, groupWidth * 0.68)

  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>{title}</h2>
        <button type="button" className="research-small-button" onClick={() => setShowTable((value) => !value)}>
          {showTable ? 'Hide data table' : 'Data table'}
        </button>
      </header>
      {labels.length === 0 || allValues.length === 0 ? (
        <p className="research-empty">{ariaLabel}</p>
      ) : (
        <>
          <svg
            className="research-chart"
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label={ariaLabel}
            style={{ height }}
          >
            {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
              const y = margin.top + chartHeight * tick
              return (
                <g key={tick}>
                  <line x1={margin.left} x2={width - margin.right} y1={y} y2={y} className="research-grid-line" />
                  <text
                    x={margin.left - 10}
                    y={y + 4}
                    textAnchor="end"
                    className="research-axis-label"
                  >
                    {Math.round(maxValue * (1 - tick))}
                  </text>
                </g>
              )
            })}
            {labels.map((label, index) => {
              const center = margin.left + band * index + band / 2
              return (
                <text
                  key={label}
                  x={center}
                  y={height - margin.bottom + 22}
                  textAnchor="middle"
                  className="research-axis-label research-axis-label-long"
                >
                  {label}
                </text>
              )
            })}
            {series.map((item, seriesIndex) => (
              <g key={item.label}>
                {item.values.map((value, index) => {
                  if (typeof value !== 'number') return null
                  const barHeight = (value / maxValue) * chartHeight
                  const x = margin.left + band * index + band / 2 - groupWidth / 2 + seriesIndex * groupWidth + (groupWidth - barWidth) / 2
                  const y = margin.top + chartHeight - barHeight
                  return (
                    <rect
                      key={`${item.label}-${index}`}
                      x={x}
                      y={y}
                      width={barWidth}
                      height={Math.max(0, barHeight)}
                      rx={2}
                      fill={item.color ?? PURPLE.dark[seriesIndex % PURPLE.dark.length]}
                    >
                      <title>{`${labels[index]} · ${item.label}: ${value.toFixed(3)}`}</title>
                    </rect>
                  )
                })}
              </g>
            ))}
            <line
              x1={margin.left}
              x2={width - margin.right}
              y1={margin.top + chartHeight}
              y2={margin.top + chartHeight}
              className="research-axis-line"
            />
            <text x={16} y={margin.top + 12} className="research-chart-title">
              {yLabel}
            </text>
          </svg>
          <div className="research-legend">
            {series.map((item, index) => (
              <span key={item.label} className="research-legend-item">
                <i
                  style={{
                    background: item.color ?? PURPLE.dark[index % PURPLE.dark.length],
                  }}
                />
                {item.label}
              </span>
            ))}
          </div>
        </>
      )}
      {showTable && (
        <table className="data research-data-table">
          <caption className="sr-only">{ariaLabel}</caption>
          <thead>
            <tr>
              <th scope="col">Configuration</th>
              {series.map((item) => (
                <th scope="col" key={item.label}>
                  {item.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((label, index) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {series.map((item) => (
                  <td key={item.label}>
                    {typeof item.values[index] === 'number'
                      ? item.values[index].toFixed(3)
                      : 'N/A'}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

export function DeltaBarChart({
  title,
  labels,
  deltas,
  ciLows,
  ciHighs,
  ariaLabel,
}: {
  title: string
  labels: string[]
  deltas: number[]
  ciLows: Array<number | null>
  ciHighs: Array<number | null>
  ariaLabel: string
}) {
  const [showTable, setShowTable] = useState(false)
  const width = 760
  const height = 320
  const margin = { top: 24, right: 24, bottom: 64, left: 64 }
  const chartWidth = width - margin.left - margin.right
  const chartHeight = 280
  const absoluteMax = Math.max(0.01, ...deltas.map((value) => Math.abs(value)))
  const band = chartWidth / Math.max(1, labels.length)
  const barWidth = Math.min(44, band * 0.5)

  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>{title}</h2>
        <button type="button" className="research-small-button" onClick={() => setShowTable((value) => !value)}>
          {showTable ? 'Hide data table' : 'Data table'}
        </button>
      </header>
      {labels.length === 0 || deltas.length === 0 ? (
        <p className="research-empty">{ariaLabel}</p>
      ) : (
        <>
          <svg
            className="research-chart"
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label={ariaLabel}
            style={{ height }}
          >
            <line
              x1={margin.left}
              x2={width - margin.right}
              y1={margin.top + chartHeight / 2}
              y2={margin.top + chartHeight / 2}
              className="research-zero-line"
            />
            {labels.map((label, index) => {
              const delta = deltas[index] ?? 0
              const x = margin.left + band * index + band / 2 - barWidth / 2
              const y =
                delta >= 0
                  ? margin.top + chartHeight / 2 - (delta / absoluteMax) * (chartHeight / 2 - 8)
                  : margin.top + chartHeight / 2 + 8
              const barHeight = Math.max(2, (Math.abs(delta) / absoluteMax) * (chartHeight / 2 - 8))
              return (
                <g key={label}>
                  <rect
                    x={x}
                    y={y}
                    width={barWidth}
                    height={barHeight}
                    rx={2}
                    fill={delta >= 0 ? PURPLE.dark[1] : '#71717a'}
                  >
                    <title>{`${label}: delta ${delta.toFixed(3)}`}</title>
                  </rect>
                  {ciLows[index] !== null && ciHighs[index] !== null && (
                    <line
                      x1={x + barWidth / 2}
                      x2={x + barWidth / 2}
                      y1={margin.top + chartHeight / 2 - ((ciHighs[index] ?? 0) / absoluteMax) * (chartHeight / 2 - 8)}
                      y2={margin.top + chartHeight / 2 - ((ciLows[index] ?? 0) / absoluteMax) * (chartHeight / 2 - 8)}
                      stroke="#fafafa"
                      strokeWidth={1}
                      opacity={0.65}
                    />
                  )}
                  <text
                    x={margin.left + band * index + band / 2}
                    y={height - margin.bottom + 22}
                    textAnchor="middle"
                    className="research-axis-label research-axis-label-long"
                  >
                    {label}
                  </text>
                </g>
              )
            })}
            <text x={16} y={margin.top + 12} className="research-chart-title">
              Delta (after - before)
            </text>
          </svg>
          <div className="research-legend">
            <span className="research-legend-item">
              <i style={{ background: PURPLE.dark[1] }} />
              Improvement
            </span>
            <span className="research-legend-item">
              <i style={{ background: '#71717a' }} />
              Decline
            </span>
          </div>
        </>
      )}
      {showTable && (
        <table className="data research-data-table">
          <caption className="sr-only">{ariaLabel}</caption>
          <thead>
            <tr>
              <th scope="col">Configuration</th>
              <th scope="col">Delta</th>
              <th scope="col">95% CI low</th>
              <th scope="col">95% CI high</th>
            </tr>
          </thead>
          <tbody>
            {labels.map((label, index) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{(deltas[index] ?? 0).toFixed(3)}</td>
                <td>{ciLows[index] === null ? 'N/A' : (ciLows[index] as number).toFixed(3)}</td>
                <td>{ciHighs[index] === null ? 'N/A' : (ciHighs[index] as number).toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

export function ConfusionMatrix({
  title,
  matrix,
  rowLabels,
  colLabels,
  ariaLabel,
}: {
  title: string
  matrix: number[][]
  rowLabels: string[]
  colLabels: string[]
  ariaLabel: string
}) {
  const max = Math.max(1, ...matrix.flat())
  return (
    <section className="research-card">
      <header className="research-card-header">
        <h2>{title}</h2>
      </header>
      <div className="research-table-scroll">
        <table className="data research-confusion">
          <caption className="sr-only">{ariaLabel}</caption>
          <thead>
            <tr>
              <th scope="col">Actual \ Predicted</th>
              {colLabels.map((label) => (
                <th scope="col" key={label}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.map((row, rowIndex) => (
              <tr key={rowLabels[rowIndex]}>
                <th scope="row">{rowLabels[rowIndex]}</th>
                {row.map((value, colIndex) => (
                  <td key={colLabels[colIndex]} style={{ opacity: 0.45 + 0.55 * (value / max) }}>
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export type ResearchFilters = {
  search: string
  suite: string
  config: string
  repo: string
  category: string
  split: string
  correction: string
}

export function FilterBar({
  experiments,
  selectedExperiment,
  onExperimentChange,
  filters,
  onFilterChange,
  onReset,
}: {
  experiments: ExperimentSummary[]
  selectedExperiment: string
  onExperimentChange: (value: string) => void
  filters: ResearchFilters
  onFilterChange: (key: keyof ResearchFilters, value: string) => void
  onReset: () => void
}) {
  return (
    <div className="research-filter-bar">
      <label className="research-field">
        <span>Experiment</span>
        <select
          value={selectedExperiment}
          onChange={(event) => onExperimentChange(event.target.value)}
        >
          {experiments.map((experiment) => (
            <option key={experiment.query} value={experiment.query}>
              {experiment.name} ({experiment.state})
            </option>
          ))}
        </select>
      </label>
      <label className="research-field">
        <span>Search</span>
        <input
          type="search"
          value={filters.search}
          placeholder="Question, symbol, path"
          onChange={(event) => onFilterChange('search', event.target.value)}
        />
      </label>
      <label className="research-field">
        <span>Suite</span>
        <select
          value={filters.suite}
          onChange={(event) => onFilterChange('suite', event.target.value)}
        >
          <option value="all">All</option>
          <option value="benchmark">Benchmark</option>
          <option value="ablations">Ablations</option>
        </select>
      </label>
      <label className="research-field">
        <span>Config</span>
        <input
          type="text"
          value={filters.config}
          placeholder="Config or variant"
          onChange={(event) => onFilterChange('config', event.target.value)}
        />
      </label>
      <label className="research-field">
        <span>Repository</span>
        <input
          type="text"
          value={filters.repo}
          placeholder="fastapi / codeforge_ai"
          onChange={(event) => onFilterChange('repo', event.target.value)}
        />
      </label>
      <label className="research-field">
        <span>Category</span>
        <input
          type="text"
          value={filters.category}
          placeholder="Category"
          onChange={(event) => onFilterChange('category', event.target.value)}
        />
      </label>
      <label className="research-field">
        <span>Split</span>
        <select
          value={filters.split}
          onChange={(event) => onFilterChange('split', event.target.value)}
        >
          <option value="all">All</option>
          <option value="development">Development</option>
          <option value="held_out">Held-out</option>
        </select>
      </label>
      <label className="research-field research-field-wide">
        <span>Correction</span>
        <input
          type="text"
          value={filters.correction}
          placeholder="Correction ID (e.g. cu-002…)"
          onChange={(event) => onFilterChange('correction', event.target.value)}
        />
      </label>
      <button type="button" className="research-small-button research-reset" onClick={onReset}>
        Reset filters
      </button>
    </div>
  )
}

export function ProgressPanel({
  payload,
  pausedOverride,
  canControl,
  onRefresh,
  onTogglePause,
  pauseBusy,
}: {
  payload: DashboardPayload
  pausedOverride: boolean
  canControl: boolean
  onRefresh: () => void
  onTogglePause: () => void
  pauseBusy: boolean
}) {
  const experiment = payload.experiment
  const scope = payload.scope
  const paused = pausedOverride || Boolean(experiment.pause_file) || experiment.state === 'paused'
  return (
    <section className="research-progress" aria-live="polite">
      <div className="research-progress-main">
        <div className="research-progress-heading">
          <div>
            <span className="research-eyebrow">Execution</span>
            <h2>
              {experiment.name} · {paused ? 'paused' : experiment.state}
              {scope.complete ? ' · complete' : ''}
            </h2>
          </div>
          <div className="research-progress-actions">
            <button
              type="button"
              className="research-small-button"
              onClick={onRefresh}
              disabled={pauseBusy}
            >
              <RefreshCw size={14} aria-hidden="true" /> Refresh
            </button>
            {canControl && (
              <button
                type="button"
                className="research-small-button"
                onClick={onTogglePause}
                disabled={pauseBusy}
              >
                {paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
                {paused ? 'Resume' : 'Pause'}
              </button>
            )}
          </div>
        </div>
        <div
          className="research-progress-track"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(payload.experiment.percent_complete * 100)}
          aria-label="Benchmark execution progress"
        >
          <span
            className="research-progress-fill"
            style={{ width: `${Math.min(100, payload.experiment.percent_complete * 100)}%` }}
          />
        </div>
        <div className="research-progress-meta">
          <span>
            {scope.completed_pairs ?? 0} / {scope.expected_pairs ?? 0} pairs
          </span>
          <span>{Math.round(payload.experiment.percent_complete * 100)}%</span>
          {experiment.eta_seconds !== null && experiment.eta_seconds !== undefined && (
            <span>ETA {formatDuration(experiment.eta_seconds)}</span>
          )}
          {payload.experiment.rows_per_minute !== null &&
              typeof payload.experiment.rows_per_minute === 'number' && (
                <span>{payload.experiment.rows_per_minute.toFixed(1)} rows/min</span>
              )}
          {experiment.current_pair && <span>Current: {experiment.current_pair}</span>}
        </div>
        <dl className="research-metadata">
          <div>
            <dt>Model</dt>
            <dd>{String(experiment.model?.model ?? 'unknown')}</dd>
          </div>
          <div>
            <dt>Embeddings</dt>
            <dd>
              {String(experiment.index?.['e3cb8f5e78934ac38940244bf0d4020f'] ?? 'unknown')} fastapi /{' '}
              {String(experiment.index?.['44fb5f7198a247dc9795d26b993f7765'] ?? 'unknown')} codeforge_ai
            </dd>
          </div>
          <div>
            <dt>Frozen index</dt>
            <dd>{experiment.frozen_index?.ok ? 'Verified' : 'Not recorded'}</dd>
          </div>
          <div>
            <dt>Git commit</dt>
            <dd>{experiment.git_commit?.slice(0, 12) ?? 'N/A'}</dd>
          </div>
          <div>
            <dt>Dataset corrections</dt>
            <dd>{experiment.dataset_correction_version}</dd>
          </div>
          <div>
            <dt>Split scope</dt>
            <dd>
              {payload.scope.questions} questions · {payload.scope.config_pairs} config pairs
            </dd>
          </div>
        </dl>
      </div>
      <div className="research-progress-side">
        <span className={`research-badge ${scope.complete ? 'is-complete' : 'is-active'}`}>
          {scope.complete ? <CheckCircle2 size={14} aria-hidden="true" /> : <AlertTriangle size={14} aria-hidden="true" />}
          {scope.complete ? 'Complete' : paused ? 'Paused' : 'Running/partial'}
        </span>
        <p className="research-muted">
          {scope.rows} rows loaded · {scope.configs} config names · {scope.config_pairs} suite/config
          pairs. Preliminary vs final and held-out vs development are labeled in the tables.
        </p>
        <button
          type="button"
          className="research-small-button"
          onClick={() => exportPayloadJson(payload, experiment.name)}
        >
          <Download size={14} aria-hidden="true" /> Export payload JSON
        </button>
        <span className="research-monochrome">
          <Server size={14} aria-hidden="true" /> Local evaluation artifacts
        </span>
        <span className="research-monochrome">
          <GitBranch size={14} aria-hidden="true" /> {experiment.git_commit?.slice(0, 12) ?? 'N/A'}
        </span>
      </div>
    </section>
  )
}

function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds)) return 'N/A'
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds % 60)
  return minutes > 0 ? `${minutes}m ${rest.toString().padStart(2, '0')}s` : `${rest}s`
}

export function QuestionDrawer({
  experiment,
  row,
  onClose,
}: {
  experiment: string
  row: QuestionSummary | null
  onClose: () => void
}) {
  const [detail, setDetail] = useState<{
    row: Record<string, any>
    evidence: Record<string, any>
  } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!row) return
    let active = true
    getRow(experiment, row.question_id, row.config)
      .then((result) => {
        if (active) setDetail(result)
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Unable to load detail.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [experiment, row])

  useEffect(() => {
    if (!row) return
    closeRef.current?.focus()
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [row, onClose])

  if (!row) return null

  const citations = detail?.evidence?.citations ?? []
  const trace = detail?.evidence?.retrieval_trace ?? []
  const assessment = detail?.evidence?.evidence_assessment ?? null

  return (
    <div className="research-drawer-backdrop" role="presentation" onClick={onClose}>
      <div
        className="research-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="research-drawer-title"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="research-drawer-header">
          <div>
            <span className="research-eyebrow">Question inspection</span>
            <h2 id="research-drawer-title">
              {row.question_id} · {row.config}
            </h2>
          </div>
          <button ref={closeRef} type="button" className="research-small-button" onClick={onClose}>
            <X size={15} aria-hidden="true" /> Close
          </button>
        </header>

        {loading && <p className="research-loading">Loading evidence and provenance…</p>}
        {error && <p className="research-error">{error}</p>}

        {detail && (
          <>
            <div className="research-drawer-grid">
              <div>
                <h3>Answer</h3>
                <div className="research-answer">{detail.row.answer || 'No answer (abstained).'}</div>
                <div className="research-drawer-meta">
                  <span>Abstained: {String(row.abstained)}</span>
                  <span>Expected abstain: {String(row.abstain_expected)}</span>
                  <span>Correct: {String(row.abstention_correct)}</span>
                  <span>Split: {row.split}</span>
                  <span>Retry: {row.retry_count}</span>
                  <span>Wall: {row.wall_ms.toFixed(0)} ms</span>
                </div>
              </div>
              <div>
                <h3>Evidence and corrections</h3>
                <dl className="research-definition-list">
                  <div>
                    <dt>Correction</dt>
                    <dd>{row.correction_id ?? 'None'}</dd>
                  </div>
                  <div>
                    <dt>Original question</dt>
                    <dd>{row.question_original ?? row.question}</dd>
                  </div>
                  <div>
                    <dt>Current question</dt>
                    <dd>{row.question}</dd>
                  </div>
                  <div>
                    <dt>Evidence citations</dt>
                    <dd>{detail.evidence.citations?.length ?? 0}</dd>
                  </div>
                  <div>
                    <dt>Trace steps</dt>
                    <dd>{trace.length}</dd>
                  </div>
                  <div>
                    <dt>Assessment</dt>
                    <dd>{assessment?.status ?? row.error ?? 'N/A'}</dd>
                  </div>
                  <div>
                    <dt>Quality</dt>
                    <dd>{typeof assessment?.quality === 'number' ? assessment.quality.toFixed(3) : 'N/A'}</dd>
                  </div>
                  <div>
                    <dt>Missing entities</dt>
                    <dd>{assessment?.missing_entities?.length ?? 0}</dd>
                  </div>
                  <div>
                    <dt>Incomplete entities</dt>
                    <dd>{assessment?.incomplete_entities?.length ?? 0}</dd>
                  </div>
                  <div>
                    <dt>Blocking claims</dt>
                    <dd>{assessment?.blocking_claims?.length ?? 0}</dd>
                  </div>
                </dl>
              </div>
            </div>

            <div className="research-drawer-section">
              <h3>Citations and snippets</h3>
              <table className="data research-detail-table">
                <thead>
                  <tr>
                    <th scope="col">Path</th>
                    <th scope="col">Lines</th>
                    <th scope="col">Object ID</th>
                    <th scope="col">Snippet</th>
                  </tr>
                </thead>
                <tbody>
                  {citations.length === 0 && (
                    <tr>
                      <td colSpan={4}>No citations in this row.</td>
                    </tr>
                  )}
                  {citations.map((citation: Record<string, any>, index: number) => (
                    <tr key={`${citation.path}-${citation.start_line}-${index}`}>
                      <td>{citation.path}</td>
                      <td>
                        {citation.start_line?.toFixed?.(0) ?? citation.start_line}–
                        {citation.end_line?.toFixed?.(0) ?? citation.end_line}
                      </td>
                      <td className="research-mono">{citation.object_id ?? 'N/A'}</td>
                      <td>
                        <pre>{citation.snippet ?? 'N/A'}</pre>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="research-drawer-section">
              <h3>Retrieval trace and scoring provenance</h3>
              <table className="data research-detail-table">
                <thead>
                  <tr>
                    <th scope="col">Step</th>
                    <th scope="col">Trigger</th>
                    <th scope="col">Mode</th>
                    <th scope="col">Prior / fresh / merged</th>
                    <th scope="col">Status</th>
                    <th scope="col">Retries</th>
                  </tr>
                </thead>
                <tbody>
                  {trace.length === 0 && (
                    <tr>
                      <td colSpan={6}>No retrieval trace recorded for this row.</td>
                    </tr>
                  )}
                  {trace.map((step: Record<string, any>, index: number) => (
                    <tr key={index}>
                      <td>{step.step ?? 'retrieve'}</td>
                      <td>{step.trigger ?? 'initial'}</td>
                      <td>{step.retrieval_mode ?? 'N/A'}</td>
                      <td>
                        {step.previous_citation_count ?? 0} / {step.fresh_citation_count ?? 0} /{' '}
                        {step.merged_citation_count ?? step.citation_count ?? 0}
                        {typeof step.merged_from_previous === 'number'
                          ? ` (+${step.merged_from_previous} from prior)`
                          : ''}
                      </td>
                      <td>{step.evidence_status ?? 'N/A'}</td>
                      <td>{step.retry_count ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {assessment?.quality_reasons && (
                <ul className="research-reasons">
                  {assessment.quality_reasons.map((reason: string) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="research-drawer-actions">
              <button
                type="button"
                className="research-small-button"
                onClick={() => {
                  void navigator.clipboard.writeText(detail.row.answer ?? '')
                }}
              >
                Copy answer
              </button>
              <button
                type="button"
                className="research-small-button"
                onClick={() =>
                  downloadFile(
                    `${experiment}-${row.question_id}-${row.config}.json`,
                    JSON.stringify(detail, null, 2),
                    'application/json'
                  )
                }
              >
                Export JSON
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}