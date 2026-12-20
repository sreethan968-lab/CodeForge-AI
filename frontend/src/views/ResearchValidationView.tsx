import { useEffect, useMemo, useState } from 'react'

import { ThemeToggle } from '../components/research/researchComponents.tsx'
import { useTheme } from '../theme/useTheme.ts'
import {
  downloadBlob,
  exportReviewCsv,
  getPhase63Summary,
  getReviewQueue,
  submitReviewDecisions,
  type ReviewRubric,
  type ReviewRow,
} from '../services/phase63Api.ts'
import '../styles/research.css'

type QueueResponse = Awaited<ReturnType<typeof getReviewQueue>>

const PAGE_SIZE = 25
const EMPTY_ROWS: ReviewRow[] = []

function formatNumber(value: unknown, digits = 4): string {
  if (value === null || value === undefined || value === '') return 'N/A'
  const number = Number(value)
  if (!Number.isFinite(number)) return 'N/A'
  return number.toFixed(digits)
}

function formatMilliseconds(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'N/A'
  return `${Number(value).toFixed(1)} ms`
}

function keyOf(row: ReviewRow): string {
  return `${row.suite}|${row.question_id}|${row.architecture}`
}

function VerificationTable({
  verification,
}: {
  verification: Record<string, any> | undefined
}) {
  const buckets: Record<string, any> = verification?.by_suite_config_split ?? {}
  const entries = Object.entries(buckets)
  const disagreementDetails = (verification?.disagreement_details ?? []) as Array<Record<string, unknown>>
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Cross-architecture claim verification</h2>
          <p className="research-muted">
            Fresh verification of the 900 saved Phase 6.2 answers. Evidence comes from pinned indexed objects.
          </p>
        </div>
        <span className="research-badge">
          {verification?.totals?.verified_rows ?? 0} verified /{' '}
          {verification?.totals?.rows ?? 0} rows
        </span>
      </div>
      <div className="research-table-scroll">
        <table className="research-data-table">
          <thead>
            <tr>
              <th>Suite</th>
              <th>Config</th>
              <th>Split</th>
              <th className="num">Rows</th>
              <th className="num">Verified</th>
              <th className="num">No claims</th>
              <th className="num">Claims</th>
              <th className="num">Supported</th>
              <th className="num">Contradicted</th>
              <th className="num">Insufficient</th>
              <th className="num">Unsupported aggregate</th>
              <th className="num">Original claims</th>
              <th className="num">Disagreements</th>
            </tr>
          </thead>
          <tbody>
            {entries.map(([key, bucket]) => {
              const [suite, config, split] = key.split('|')
              return (
                <tr key={key}>
                  <td>{suite}</td>
                  <td>{config}</td>
                  <td>{split}</td>
                  <td className="num">{bucket.rows}</td>
                  <td className="num">{bucket.verified_rows}</td>
                  <td className="num">{bucket.no_claims_extracted_rows}</td>
                  <td className="num">{bucket.claims_total}</td>
                  <td className="num">{bucket.supported}</td>
                  <td className="num">{bucket.contradicted}</td>
                  <td className="num">{bucket.insufficient_evidence}</td>
                  <td className="num">{bucket.unsupported_aggregate}</td>
                  <td className="num">{bucket.original_claims_total}</td>
                  <td className="num">{bucket.disagreements}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Unsupported aggregate = contradicted + insufficient evidence. Factual errors are contradicted claims.
          No-claims/errors are unavailable, not zero hallucination.{' '}
          {verification?.disagreement_details?.length ?? 0} original-vs-fresh disagreements/unavailable rows are listed below.
        </p>
        {(disagreementDetails.length > 0) && (
          <ul className="research-reasons">
            {disagreementDetails.map((item, index) => (
              <li key={`${item.question_id}-${item.architecture}-${index}`}>
                {String(item.question_id)} / {String(item.architecture)} / {String(item.split)}:
                {' '}
                {String(item.status)} — original{' '}
                {String(item.original_claims_total)}/{String(item.original_claims_supported)}/
                {String(item.original_claims_unsupported)}, fresh{' '}
                {String(item.fresh_claims_total)}/{String(item.fresh_supported)}/
                {String(item.fresh_unsupported_aggregate)}
              </li>
            ))}
          </ul>
        )}
        {Number(verification?.unavailable_count ?? 0) > 0 && (
          <p className="research-muted">
            {Number(verification?.unavailable_count ?? 0)} rows are unavailable in the compact summary (no claims/errors);
            the full JSONL contains all per-row evidence.
          </p>
        )}
      </div>
    </section>
  )
}

function ClaimClassification({ verification }: { verification: Record<string, any> | undefined }) {
  const totals = verification?.totals ?? {}
  const rows = [
    ['Claims total', totals.claims_total],
    ['Supported', totals.supported],
    ['Contradicted / factual errors', totals.factual_errors],
    ['Insufficient evidence', totals.insufficient_evidence],
    ['Unsupported aggregate (contradicted + insufficient)', totals.unsupported_aggregate],
    ['Unsupported but not contradicted', totals.unsupported_not_contradicted],
    ['No claims extracted (unavailable)', totals.no_claims_extracted_rows],
    ['Verification errors (unavailable)', totals.verification_error_rows],
    ['Original Phase 6.2 counts absent', totals.original_verification_absent_rows],
    ['Original-vs-fresh disagreements (verified)', totals.original_vs_fresh_disagreements],
    ['Original claims but fresh unavailable', totals.original_claims_but_fresh_unavailable_rows],
  ]
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Unsupported claim comparison and hallucination analysis</h2>
          <p className="research-muted">
            The deterministic verifier has three classes. Unsupported is the umbrella non-supported count.
          </p>
        </div>
        <span className="research-badge">
          {Number(totals.unsupported_aggregate ?? 0)} unsupported / {Number(totals.claims_total ?? 0)} claims
        </span>
      </div>
      <div className="research-table-scroll">
        <table className="research-data-table">
          <thead>
            <tr>
              <th>Classification / availability</th>
              <th className="num">Claims or rows</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, value]) => (
              <tr key={label}>
                <td>{label}</td>
                <td className="num">{Number(value ?? 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Original Phase 6.2 claim counts exist only for some rows; the fresh 900-row verification
          pass covers every architecture and is the basis for the architecture-specific table below.
          No-claims/verification errors are unavailable, not zero hallucination. Answer correctness
          is not measured by these claim counts.
        </p>
      </div>
    </section>
  )
}

function ArchitectureComparison({ comparison }: { comparison: Record<string, any> | undefined }) {
  const items = Array.isArray(comparison?.by_architecture) ? comparison.by_architecture : []
  if (!comparison?.available || items.length === 0) return null
  const percent = (value: number | null | undefined) =>
    value == null ? 'n/a' : `${(Number(value) * 100).toFixed(1)}%`
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Architecture-specific claim verification</h2>
          <p className="research-muted">
            Fresh deterministic verification for every saved architecture, using the same frozen
            index and claim rules. llm_only appears in both benchmark and ablation suites (200 rows).
          </p>
        </div>
        <span className="research-badge">
          {Number(comparison.totals?.rows ?? 0)} rows / {Number(comparison.totals?.claims_total ?? 0)} claims
        </span>
      </div>
      <div className="research-table-scroll">
        <table className="research-data-table">
          <thead>
            <tr>
              <th>Architecture</th>
              <th className="num">Rows</th>
              <th className="num">Verified</th>
              <th className="num">No claims</th>
              <th className="num">Claims</th>
              <th className="num">Supported</th>
              <th className="num">Contradicted</th>
              <th className="num">Insufficient</th>
              <th className="num">Unsupported rate</th>
              <th className="num">Not contradicted</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={String(item.architecture)}>
                <td>{String(item.architecture)}</td>
                <td className="num">{Number(item.rows ?? 0)}</td>
                <td className="num">{Number(item.verified_rows ?? 0)}</td>
                <td className="num">{Number(item.no_claims_extracted_rows ?? 0)}</td>
                <td className="num">{Number(item.claims_total ?? 0)}</td>
                <td className="num">{Number(item.supported ?? 0)}</td>
                <td className="num">{Number(item.contradicted ?? 0)}</td>
                <td className="num">{Number(item.insufficient_evidence ?? 0)}</td>
                <td className="num">{percent(item.unsupported_rate)}</td>
                <td className="num">{percent(item.unsupported_not_contradicted_rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Rates use claims extracted for each architecture; rows with no extracted claims and
          verification errors are counted separately, not as zero unsupported. This is automated
          claim verification, not human answer correctness. Full suite/config/split detail is in
          the API payload and evaluation/results/phase63/ARCHITECTURE_COMPARISON.md.
        </p>
      </div>
    </section>
  )
}

function LatencyComparison({ performance }: { performance: Record<string, any> | undefined }) {
  const components: Record<string, any> = performance?.component_cold_warm ?? {}
  const saved: Record<string, any> = performance?.saved_rows_by_architecture ?? {}
  const cache: Record<string, any> = performance?.embedding_score_cache ?? {}
  const mock: Record<string, any> = performance?.mocked_graph_calls ?? {}
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Response latency comparison</h2>
          <p className="research-muted">
            Cold/warm component caches, mocked graph call counts, and actual saved-row latency.
          </p>
        </div>
        <span className="research-badge">
          NumPy cache engaged: {cache.engaged ? 'yes' : 'no'}
        </span>
      </div>
      <div className="research-table-scroll">
        <table className="research-data-table">
          <thead>
            <tr>
              <th>Component</th>
              <th className="num">Cold ms</th>
              <th className="num">Warm ms</th>
              <th className="num">Cold/warm</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(components).map(([name, value]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="num">{Number(value.cold_ms ?? 0).toFixed(1)}</td>
                <td className="num">{Number(value.warm_ms ?? 0).toFixed(1)}</td>
                <td className="num">{formatNumber(value.cold_warm_ratio, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Embedding score cache engaged: {String(cache.engaged)}; NumPy available: {String(cache.numpy_available)};
          cache entries: {Number(cache.cache_entries_after_measurement ?? 0)}. The score matrix path is skipped
          without NumPy, so score_embeddings uses the pure-Python fallback. Mocked graph calls: initial sufficient{' '}
          {JSON.stringify(mock.initial_sufficient?.calls ?? {})}; adaptive max retries{' '}
          {JSON.stringify(mock.adaptive_max_retries?.calls ?? {})}. Saved rows have wall/retrieval/generation and
          retry counts but no verification_ms. Ollama token usage is zero.
        </p>
      </div>
      <div className="research-table-scroll" style={{ marginTop: 16 }}>
        <table className="research-data-table">
          <thead>
            <tr>
              <th>Architecture</th>
              <th className="num">Rows</th>
              <th className="num">Retry rows</th>
              <th className="num">Mean retries</th>
              <th className="num">Wall ms mean</th>
              <th className="num">Retrieval ms mean</th>
              <th className="num">Generation ms mean</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(saved).map(([architecture, values]) => (
              <tr key={architecture}>
                <td>{architecture}</td>
                <td className="num">{values.rows}</td>
                <td className="num">{values.retry_rows}</td>
                <td className="num">{formatNumber(values.mean_retry_count)}</td>
                <td className="num">{formatMilliseconds(values.wall_ms_mean)}</td>
                <td className="num">{formatMilliseconds(values.retrieval_ms_mean)}</td>
                <td className="num">{formatMilliseconds(values.generation_ms_mean)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function StatisticalValidation({ statistical }: { statistical: Record<string, any> | undefined }) {
  const summary = statistical?.summary ?? {}
  const improvements = statistical?.improvements ?? []
  const degradations = statistical?.degradations ?? []
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Statistical validation</h2>
          <p className="research-muted">
            Paired question-level bootstrap; no benchmarks rerun.
          </p>
        </div>
        <span className="research-badge">
          {Number(summary.comparisons ?? 0)} comparisons
        </span>
      </div>
      <div className="research-kpi-grid">
        <div className="research-kpi">
          <span className="research-kpi-label">Improvements</span>
          <span className="research-kpi-value">{Number(summary.improvement ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Degradations</span>
          <span className="research-kpi-value">{Number(summary.degradation ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Inconclusive</span>
          <span className="research-kpi-value">{Number(summary.inconclusive ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Small held-out</span>
          <span className="research-kpi-value">{Number(summary.small_held_out ?? 0)}</span>
        </div>
      </div>
      <div className="research-grid-tables" style={{ marginTop: 16 }}>
        <div className="research-card">
          <h3>Improvements</h3>
          <div className="research-table-scroll">
            <table className="research-data-table">
              <thead>
                <tr>
                  <th>Pair / split / metric</th>
                  <th className="num">Benefit</th>
                  <th className="num">95% CI</th>
                  <th className="num">n</th>
                </tr>
              </thead>
              <tbody>
                {improvements.slice(0, 12).map((item: Record<string, any>, index: number) => (
                  <tr key={`${item.pair_id}-${item.split}-${item.metric}-${index}`}>
                    <td>
                      {item.pair_description} / {item.split} / {item.metric}
                    </td>
                    <td className="num">{formatNumber(item.mean_benefit_positive_b_better)}</td>
                    <td className="num">
                      {formatNumber(item.ci_low)} to {formatNumber(item.ci_high)}
                    </td>
                    <td className="num">{item.paired_questions}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="research-card">
          <h3>Degradations</h3>
          <div className="research-table-scroll">
            <table className="research-data-table">
              <thead>
                <tr>
                  <th>Pair / split / metric</th>
                  <th className="num">Benefit</th>
                  <th className="num">95% CI</th>
                  <th className="num">n</th>
                </tr>
              </thead>
              <tbody>
                {degradations.slice(0, 12).map((item: Record<string, any>, index: number) => (
                  <tr key={`${item.pair_id}-${item.split}-${item.metric}-d-${index}`}>
                    <td>
                      {item.pair_description} / {item.split} / {item.metric}
                    </td>
                    <td className="num">{formatNumber(item.mean_benefit_positive_b_better)}</td>
                    <td className="num">
                      {formatNumber(item.ci_low)} to {formatNumber(item.ci_high)}
                    </td>
                    <td className="num">{item.paired_questions}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Positive benefit means B is better than A; for lower-is-better metrics, benefit = A - B.
          Held-out has 20 questions per configuration and is labeled small_held_out. Answer correctness is not
          measured; abstention_correct is the existing policy metric. The full 110 comparisons are in
          statistical_validation.json.
        </p>
      </div>
    </section>
  )
}

function DatasetQualityAndChallenge({ summary }: { summary: Record<string, any> | null }) {
  const quality = summary?.dataset_quality ?? {}
  const challenge = summary?.challenge?.validation ?? {}
  const counts = quality.category_counts ?? {}
  return (
    <section className="research-card">
      <div className="research-card-header">
        <div>
          <h2>Dataset quality and isolated challenge set</h2>
          <p className="research-muted">
            Pinned-index checks; the challenge set is separate from development tuning.
          </p>
        </div>
        <span className="research-badge">
          {Number(challenge.questions_total ?? 0)} challenge questions
        </span>
      </div>
      <div className="research-kpi-grid">
        <div className="research-kpi">
          <span className="research-kpi-label">Applicable retrieval</span>
          <span className="research-kpi-value">{Number(counts.applicable_retrieval ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Empty reference files</span>
          <span className="research-kpi-value">{Number(counts.empty_reference_files ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Ambiguous</span>
          <span className="research-kpi-value">{Number(counts.ambiguous ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Incomplete ground truth</span>
          <span className="research-kpi-value">{Number(counts.incomplete_ground_truth ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Nonexistent symbols</span>
          <span className="research-kpi-value">{Number(counts.nonexistent_symbol ?? 0)}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Missing pinned files</span>
          <span className="research-kpi-value">{Number(counts.missing_pinned_files ?? 0)}</span>
        </div>
      </div>
      <div className="research-grid-tables" style={{ marginTop: 16 }}>
        <div className="research-card">
          <h3>Applicable vs quality-flagged</h3>
          <div className="research-table-scroll">
            <table className="research-data-table">
              <thead>
                <tr>
                  <th>Scope</th>
                  <th className="num">Rows</th>
                  <th className="num">Questions</th>
                  <th className="num">Ref. recall</th>
                  <th className="num">MRR</th>
                  <th className="num">Abs. accuracy</th>
                </tr>
              </thead>
              <tbody>
                {['applicable_retrieval', 'quality_flagged'].map((scope) => {
                  const values = quality.overall?.[scope] ?? {}
                  return (
                    <tr key={scope}>
                      <td>{scope === 'applicable_retrieval' ? 'Applicable retrieval' : 'Quality-flagged'}</td>
                      <td className="num">{values.rows}</td>
                      <td className="num">{values.questions}</td>
                      <td className="num">{formatNumber(values.reference_recall_mean)}</td>
                      <td className="num">{formatNumber(values.mrr_mean)}</td>
                      <td className="num">{formatNumber(values.abstention_accuracy)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
        <div className="research-card">
          <h3>Challenge validation</h3>
          <div className="research-table-scroll">
            <table className="research-data-table">
              <tbody>
                <tr>
                  <td>Questions / difficult / nonexistent</td>
                  <td className="num">
                    {challenge.questions_total} / {challenge.difficult_count} /{' '}
                    {challenge.nonexistent_count}
                  </td>
                </tr>
                <tr>
                  <td>Isolated / unique IDs / not in Phase 6.2</td>
                  <td className="num">
                    {String(challenge.isolated)} / {String(challenge.unique_ids)} /{' '}
                    {String(challenge.not_in_phase62_ids)}
                  </td>
                </tr>
                <tr>
                  <td>Passed</td>
                  <td className="num">{String(challenge.passed)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="research-table-note">
        <p className="research-muted">
          Missing pinned file references:{' '}
          {Object.entries(quality.missing_pinned_file_paths ?? {})
            .map(([question, paths]) => `${question}: ${Array.isArray(paths) ? paths.join(', ') : paths}`)
            .join('; ') || 'none'}
          . The challenge dataset is in evaluation/phase63/challenge_dataset.json; it is not in
          evaluation/splits.json and was not used for tuning.
        </p>
      </div>
    </section>
  )
}

export function ResearchValidationView() {
  const [summary, setSummary] = useState<Record<string, any> | null>(null)
  const [queue, setQueue] = useState<QueueResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [reviewer, setReviewer] = useState('')
  const [query, setQuery] = useState('')
  const [rubricFilter, setRubricFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [rubricDrafts, setRubricDrafts] = useState<Record<string, ReviewRubric | ''>>({})
  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({})
  const [savingKey, setSavingKey] = useState('')
  const { theme, toggleTheme } = useTheme()

  function load() {
    Promise.all([getPhase63Summary(), getReviewQueue()])
      .then(([nextSummary, nextQueue]) => {
        setSummary(nextSummary)
        setQueue(nextQueue)
      })
      .catch((cause) => {
        setError(cause instanceof Error ? cause.message : 'Unable to load Phase 6.3 validation data')
      })
      .finally(() => setLoading(false))
  }

  function refresh() {
    setLoading(true)
    setError('')
    void load()
  }

  useEffect(() => {
    let active = true
    Promise.all([getPhase63Summary(), getReviewQueue()])
      .then(([nextSummary, nextQueue]) => {
        if (!active) return
        setSummary(nextSummary)
        setQueue(nextQueue)
      })
      .catch((cause) => {
        if (!active) return
        setError(cause instanceof Error ? cause.message : 'Unable to load Phase 6.3 validation data')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const rows = useMemo(() => queue?.rows ?? EMPTY_ROWS, [queue])
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return rows.filter((row) => {
      if (rubricFilter && row.answer_correctness_rubric !== rubricFilter) return false
      if (statusFilter && row.review_status !== statusFilter) return false
      if (!needle) return true
      return (
        row.question_id.toLowerCase().includes(needle) ||
        row.architecture.toLowerCase().includes(needle) ||
        row.answer.toLowerCase().includes(needle)
      )
    })
  }, [rows, query, rubricFilter, statusFilter])

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, pageCount)
  const pageRows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)
  const human = summary?.human_evaluation ?? null

  async function save(row: ReviewRow) {
    const rubric = rubricDrafts[keyOf(row)] ?? row.answer_correctness_rubric ?? ''
    if (!reviewer.trim()) {
      setMessage('Enter your reviewer name before saving a human decision.')
      return
    }
    if (!rubric) {
      setMessage('Select a human answer-correctness rubric before saving.')
      return
    }
    setSavingKey(keyOf(row))
    setMessage('')
    try {
      await submitReviewDecisions({
        decisions: [
          {
            suite: row.suite,
            question_id: row.question_id,
            architecture: row.architecture,
            rubric,
            reviewer: reviewer.trim(),
            notes: noteDrafts[keyOf(row)] ?? row.notes ?? '',
          },
        ],
      })
      setRubricDrafts((current) => ({ ...current, [keyOf(row)]: rubric as ReviewRubric }))
      setNoteDrafts((current) => ({ ...current, [keyOf(row)]: noteDrafts[keyOf(row)] ?? row.notes ?? '' }))
      await load()
      setMessage(`Saved human review for ${row.question_id} / ${row.architecture}.`)
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : 'Unable to save the human review')
    } finally {
      setSavingKey('')
    }
  }

  async function exportCsv() {
    try {
      const blob = await exportReviewCsv()
      downloadBlob(blob, 'phase6.3-answer-correctness-review.csv')
      setMessage('Exported the answer-correctness review CSV.')
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : 'Unable to export the CSV')
    }
  }

  if (loading && !summary && !queue) {
    return <div className="research-loading-panel">Loading Phase 6.3 validation data...</div>
  }
  if (error && !summary && !queue) {
    return (
      <div className="research-error-banner">
        <span>{error}</span>
        <button type="button" className="research-small-button" onClick={() => void refresh()}>
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="research-dashboard" data-research-theme={theme}>
      <section className="research-topbar">
        <div>
          <p className="research-eyebrow">Phase 6.3 · Independent research validation</p>
          <h1>Research validation</h1>
          <p>
            Saved-answer claim verification, dataset quality, performance, paired statistics, and human
            answer-correctness review. Automated claim/retrieval scores are not ground-truth answer accuracy.
          </p>
        </div>
        <div className="research-topbar-actions">
          <ThemeToggle theme={theme} onToggle={toggleTheme} />
          <button type="button" className="research-small-button" onClick={() => void exportCsv()}>
            Export review CSV
          </button>
          <button type="button" className="research-small-button" onClick={() => void refresh()}>
            Refresh
          </button>
        </div>
      </section>

      {message && <div className="research-callout">{message}</div>}

      <section className="research-kpi-grid">
        <div className="research-kpi">
          <span className="research-kpi-label">Queue rows</span>
          <span className="research-kpi-value">{human?.total_rows ?? rows.length}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Pending human review</span>
          <span className="research-kpi-value">{human?.pending_human_review ?? rows.filter((row) => row.review_status === 'pending_human_review').length}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Reviewed</span>
          <span className="research-kpi-value">{human?.reviewed ?? 0}</span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Freshly verified rows</span>
          <span className="research-kpi-value">
            {Number(summary?.verification?.totals?.verified_rows ?? 0)}
          </span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Unsupported aggregate</span>
          <span className="research-kpi-value">
            {Number(summary?.verification?.totals?.unsupported_aggregate ?? 0)}
          </span>
        </div>
        <div className="research-kpi">
          <span className="research-kpi-label">Challenge questions</span>
          <span className="research-kpi-value">
            {Number(summary?.challenge?.validation?.questions_total ?? 0)}
          </span>
        </div>
      </section>

      <section className="research-grid-tables" style={{ marginTop: 16 }}>
        <div className="research-card">
          <div className="research-card-header">
            <div>
              <h2>Answer correctness review</h2>
              <p className="research-muted">
                Human-only rubric. Automated proxy scores are never written as answer correctness.
              </p>
            </div>
            <span className="research-badge">
              {human?.reviewed ?? 0} reviewed / {human?.total_rows ?? rows.length}
            </span>
          </div>
          <div className="research-table-note">
            <p className="research-muted">
              Rubrics: correct; partially_correct; incorrect; appropriate_abstention; incorrect_abstention.
              Initial status is pending_human_review. Enter your reviewer name and select a rubric, then save.
              The CSV exports all rows, including pending rows with an empty rubric.
            </p>
          </div>
          <div className="research-field-wide" style={{ margin: '0 16px 12px' }}>
            <label className="research-field">
              <span>Reviewer name</span>
              <input
                value={reviewer}
                onChange={(event) => setReviewer(event.target.value)}
                placeholder="Your name"
              />
            </label>
          </div>
          <div className="research-filter-bar" style={{ margin: '0 16px 12px' }}>
            <label className="research-field">
              <span>Search</span>
              <input
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value)
                  setPage(1)
                }}
                placeholder="Question, architecture, or answer"
              />
            </label>
            <label className="research-field">
              <span>Rubric</span>
              <select
                value={rubricFilter}
                onChange={(event) => {
                  setRubricFilter(event.target.value)
                  setPage(1)
                }}
              >
                <option value="">All</option>
                {(queue?.rubrics ?? Object.keys(summary?.rubrics ?? {})).map((rubric) => (
                  <option key={rubric} value={rubric}>
                    {rubric}
                  </option>
                ))}
              </select>
            </label>
            <label className="research-field">
              <span>Review status</span>
              <select
                value={statusFilter}
                onChange={(event) => {
                  setStatusFilter(event.target.value)
                  setPage(1)
                }}
              >
                <option value="">All</option>
                <option value="pending_human_review">Pending</option>
                <option value="reviewed">Reviewed</option>
              </select>
            </label>
          </div>
          <div className="research-table-scroll">
            <table className="research-data-table research-questions-table">
              <thead>
                <tr>
                  <th>Question / config</th>
                  <th>Answer (truncated)</th>
                  <th>Fresh verification</th>
                  <th>Review status</th>
                  <th>Human rubric</th>
                  <th>Notes</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {pageRows.map((row) => {
                  const key = keyOf(row)
                  const rubric = rubricDrafts[key] ?? row.answer_correctness_rubric ?? ''
                  return (
                    <tr key={key}>
                      <td>
                        <strong>{row.question_id}</strong> / {row.architecture}
                        <span className="research-muted">
                          {' '}
                          ({row.suite} / {row.split})
                        </span>
                      </td>
                      <td>
                        <span className="research-question-text" title={row.answer}>
                          {row.answer.slice(0, 240)}
                          {row.answer.length > 240 ? '…' : ''}
                        </span>
                      </td>
                      <td>
                        {row.fresh_verification_status}
                        <br />
                        <span className="research-muted">
                          {row.fresh_claims_total} claims / {row.fresh_supported} supported /{' '}
                          {row.fresh_contradicted} contradicted /{' '}
                          {row.fresh_insufficient_evidence} insufficient
                        </span>
                      </td>
                      <td>
                        <span
                          className={`research-badge ${
                            row.review_status === 'reviewed' ? 'is-final' : 'is-preliminary'
                          }`}
                        >
                          {row.review_status === 'reviewed' ? 'reviewed' : 'pending'}
                        </span>
                      </td>
                      <td>
                        <select
                          value={rubric}
                          onChange={(event) =>
                            setRubricDrafts((current) => ({
                              ...current,
                              [key]: event.target.value as ReviewRubric | '',
                            }))
                          }
                        >
                          <option value="">Select human rubric</option>
                          {(queue?.rubrics ?? Object.keys(summary?.rubrics ?? {})).map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <input
                          value={noteDrafts[key] ?? row.notes ?? ''}
                          onChange={(event) =>
                            setNoteDrafts((current) => ({
                              ...current,
                              [key]: event.target.value,
                            }))
                          }
                          placeholder="Optional note"
                        />
                      </td>
                      <td>
                        <button
                          type="button"
                          className="research-small-button"
                          disabled={
                            savingKey === key ||
                            !reviewer.trim() ||
                            !rubric
                          }
                          onClick={() => void save(row)}
                        >
                          {savingKey === key ? 'Saving...' : 'Save human review'}
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <div className="research-table-note">
            <p className="research-muted">
              Showing {pageRows.length} of {filtered.length} filtered rows (page {safePage}/{pageCount}).
              {human?.orphan_decisions ? ` ${human.orphan_decisions} orphan decisions exist.` : ''}
            </p>
            <div className="research-progress-actions">
              <button
                type="button"
                className="research-small-button"
                disabled={safePage <= 1}
                onClick={() => setPage((value) => Math.max(1, value - 1))}
              >
                Previous
              </button>
              <button
                type="button"
                className="research-small-button"
                disabled={safePage >= pageCount}
                onClick={() => setPage((value) => Math.min(pageCount, value + 1))}
              >
                Next
              </button>
            </div>
          </div>
        </div>

        <div className="research-card">
          <h3>Human evaluation status</h3>
          <div className="research-kpi-grid">
            <div className="research-kpi">
              <span className="research-kpi-label">Total rows</span>
              <span className="research-kpi-value">{human?.total_rows ?? 0}</span>
            </div>
            <div className="research-kpi">
              <span className="research-kpi-label">Reviewed</span>
              <span className="research-kpi-value">{human?.reviewed ?? 0}</span>
            </div>
            <div className="research-kpi">
              <span className="research-kpi-label">Pending</span>
              <span className="research-kpi-value">{human?.pending_human_review ?? 0}</span>
            </div>
            <div className="research-kpi">
              <span className="research-kpi-label">Reviewers</span>
              <span className="research-kpi-value">{human?.reviewer_count ?? 0}</span>
            </div>
          </div>
          <div className="research-table-note">
            <p className="research-muted">
              Rubric counts: {JSON.stringify(human?.rubric_counts ?? {})}. The store is separate from the frozen
              research index. Only explicit decisions with a reviewer are saved; no proxy score is treated as
              human ground truth. Last review: {human?.last_reviewed_at ?? 'none'}.
            </p>
          </div>
        </div>
      </section>

      <VerificationTable verification={summary?.verification} />
      <ClaimClassification verification={summary?.verification} />
      <ArchitectureComparison comparison={summary?.architecture_comparison} />
      <LatencyComparison performance={summary?.performance} />
      <StatisticalValidation statistical={summary?.statistical} />
      <DatasetQualityAndChallenge summary={summary} />

      <section className="research-card" style={{ marginTop: 16 }}>
        <div className="research-card-header">
          <div>
            <h2>Research limitations</h2>
            <p className="research-muted">Read these before treating any Phase 6.3 number as final.</p>
          </div>
        </div>
        <ul className="research-reasons">
          {(summary?.limitations ?? []).map((item: string, index: number) => (
            <li key={index}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  )
}