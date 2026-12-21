import { apiFetch as fetch } from './apiClient.ts'

export type ExperimentSummary = {
  name: string
  query: string
  path: string
  experiment_version: string | null
  state: string
  completed_pairs: number | null
  expected_pairs: number | null
  percent_complete: number | null
  eta_seconds: number | null
  model: Record<string, unknown> | null
  index: Record<string, unknown> | null
  frozen_index: Record<string, unknown> | null
  benchmark_rows: number
  ablation_rows: number
}

export type ExperimentsResponse = {
  experiments: ExperimentSummary[]
  corrections: Record<string, unknown>
  splits: Record<string, unknown>
}

export type QuestionSummary = {
  question_id: string
  config: string
  suite: string
  repo: string
  category: string
  split: string
  correction_id: string | null
  question_original: string | null
  question: string
  abstained: boolean
  abstain_expected: boolean
  abstention_correct: boolean
  citation_precision: number
  reference_recall: number
  recall_at_k: number
  mrr: number
  claims_total: number
  claims_supported: number
  claims_unsupported: number
  has_blocking_unsupported_claims: boolean
  retry_count: number
  wall_ms: number
  retrieval_ms: number
  generation_ms: number
  citation_count: number
  evidence_citation_count: number
  has_evidence: boolean
  trace_steps: number
  error: string | null
  answer_chars: number
  has_answer: boolean
}

export type DashboardPayload = {
  generated_at: string
  experiment: {
    name: string
    query: string
    experiment_version: string | null
    state: string
    expected_pairs: number | null
    completed_pairs: number | null
    remaining_pairs: number | null
    complete: boolean
    percent_complete: number
    eta_seconds: number | null
    rows_per_minute: number | null
    current_pair: string | null
    model: Record<string, unknown> | null
    index: Record<string, unknown> | null
    frozen_index: Record<string, unknown> | null
    git_commit: string | null
    dataset_correction_version: string
    split_counts: Record<string, number> | null
    held_out_question_ids: string[]
    lock: string | null
    pause_file: string | null
  }
  scope: {
    questions: number
    configs: number
    config_pairs: number
    rows: number
    expected_pairs: number | null
    completed_pairs: number | null
    complete: boolean
    is_preliminary: boolean
    phase: string
  }
  summary: {
    overall: Record<string, any>
    by_suite: Record<string, Record<string, any>>
    by_config: Record<string, Record<string, any>>
    // Nested contract: suite name -> configuration name -> aggregate.
    by_suite_config: Record<string, Record<string, Record<string, any>>>
    by_category: Record<string, Record<string, any>>
    by_repo: Record<string, Record<string, any>>
    by_split: Record<string, Record<string, any>>
    abstention: Record<string, any>
    abstention_adaptive: Record<string, any>
    abstention_by_config: Record<string, Record<string, any>>
    abstention_by_suite_config: Record<string, Record<string, any>>
    claim_verification_confusion: Record<string, any> | null
    failures: Record<string, any>
  }
  questions: QuestionSummary[]
  before_after_phase61_after: {
    n_before: number
    n_after: number
    comparisons: Array<{
      metric: string
      n_pairs: number
      before: number | null
      after: number | null
      delta: number | null
      ci_low: number | null
      ci_high: number | null
    }>
    by_config: Record<string, {
      n_before: number
      n_after: number
      comparisons: Array<{
        metric: string
        n_pairs: number
        before: number | null
        after: number | null
        delta: number | null
        ci_low: number | null
        ci_high: number | null
      }>
    }>
  }
  corrections: Record<string, any>
  experiments: ExperimentSummary[]
  notes: string[]
}

async function request<T>(input: string, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init)
  if (!response.ok) {
    const detail = await response.json().catch(() => null)
    throw new Error(
      typeof detail?.detail === 'string' ? detail.detail : `Request failed (${response.status})`
    )
  }
  return response.json() as Promise<T>
}

export function listExperiments(): Promise<ExperimentsResponse> {
  return request<ExperimentsResponse>('/api/evaluation/experiments')
}

export function getDashboard(experiment: string): Promise<DashboardPayload> {
  return request<DashboardPayload>(`/api/evaluation/dashboard?experiment=${encodeURIComponent(experiment)}`)
}

export function getRow(
  experiment: string,
  questionId: string,
  config: string
): Promise<{ row: QuestionSummary & Record<string, any>; evidence: Record<string, any> }> {
  const params = new URLSearchParams({
    experiment,
    question_id: questionId,
    config,
  })
  return request(`/api/evaluation/row?${params.toString()}`)
}

export async function setPaused(experiment: string, paused: boolean): Promise<unknown> {
  return request(`/api/evaluation/${paused ? 'pause' : 'resume'}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ experiment }),
  })
}

export function downloadFile(filename: string, content: string, type: string): void {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

function csvValue(value: unknown): string {
  if (value === null || value === undefined) return ''
  const text = String(value)
  if (/[",\n\r]/.test(text)) return `"${text.replace(/"/g, '""')}"`
  return text
}

export function questionsToCsv(rows: QuestionSummary[]): string {
  const columns: Array<keyof QuestionSummary> = [
    'question_id',
    'config',
    'suite',
    'repo',
    'category',
    'split',
    'correction_id',
    'question',
    'abstained',
    'abstain_expected',
    'abstention_correct',
    'citation_precision',
    'reference_recall',
    'recall_at_k',
    'mrr',
    'claims_total',
    'claims_supported',
    'claims_unsupported',
    'has_blocking_unsupported_claims',
    'retry_count',
    'wall_ms',
    'retrieval_ms',
    'generation_ms',
    'citation_count',
    'evidence_citation_count',
    'has_evidence',
    'trace_steps',
    'error',
    'answer_chars',
    'has_answer',
  ]
  const header = columns.map((column) => csvValue(column)).join(',')
  const body = rows.map((row) =>
    columns.map((column) => csvValue(row[column])).join(',')
  )
  return [header, ...body].join('\n')
}

export function exportQuestionsCsv(rows: QuestionSummary[], experiment: string): void {
  downloadFile(`${experiment}-questions.csv`, questionsToCsv(rows), 'text/csv;charset=utf-8')
}

export function exportQuestionsJson(rows: QuestionSummary[], experiment: string): void {
  downloadFile(
    `${experiment}-questions.json`,
    JSON.stringify(rows, null, 2),
    'application/json'
  )
}

export function exportPayloadJson(payload: DashboardPayload, experiment: string): void {
  downloadFile(
    `${experiment}-dashboard.json`,
    JSON.stringify(payload, null, 2),
    'application/json'
  )
}