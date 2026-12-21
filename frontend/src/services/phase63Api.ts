import { apiFetch } from './apiClient.ts'

export type ReviewRubric =
  | 'correct'
  | 'partially_correct'
  | 'incorrect'
  | 'appropriate_abstention'
  | 'incorrect_abstention'

export interface ReviewDecision {
  suite: 'benchmark' | 'ablations'
  question_id: string
  architecture: string
  rubric: ReviewRubric
  reviewer: string
  notes?: string
}

export interface ReviewRow {
  experiment: string
  suite: 'benchmark' | 'ablations'
  question_id: string
  architecture: string
  repo: string | null
  split: string | null
  abstained: boolean
  abstain_expected: boolean
  abstention_correct: boolean | null
  answer: string
  answer_chars: number
  citations: unknown[]
  citation_count: number
  original_claims_total: number
  original_claims_supported: number
  original_claims_unsupported: number
  fresh_verification_status: string
  fresh_claims_total: number
  fresh_supported: number
  fresh_contradicted: number
  fresh_insufficient_evidence: number
  fresh_factual_errors: number
  fresh_unsupported_aggregate: number
  fresh_unsupported_not_contradicted: number
  wall_ms: number | null
  retrieval_ms: number | null
  generation_ms: number | null
  retry_count: number
  error: string | null
  review_status: 'reviewed' | 'pending_human_review'
  answer_correctness_rubric: ReviewRubric | null
  reviewer: string | null
  notes: string
  reviewed_at: string | null
}

export interface ReviewQueueResponse {
  total: number
  rubrics: ReviewRubric[]
  rubric_definitions: Record<string, string>
  rows: ReviewRow[]
}

export interface ReviewDecisionRequest {
  decisions: ReviewDecision[]
}

export interface Phase63Summary {
  [key: string]: any
}

async function request<T>(input: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(input, init)
  if (!response.ok) {
    const detail = await response.json().catch(() => null)
    throw new Error(
      typeof detail?.detail === 'string'
        ? detail.detail
        : `Request failed (${response.status})`,
    )
  }
  return response.json() as Promise<T>
}

export function getPhase63Summary(): Promise<Phase63Summary> {
  return request<Phase63Summary>('/api/evaluation/phase63/summary')
}

export function getReviewQueue(): Promise<ReviewQueueResponse> {
  return request<ReviewQueueResponse>('/api/evaluation/phase63/review/queue')
}

export function submitReviewDecisions(
  payload: ReviewDecisionRequest,
): Promise<{ saved: number; human_evaluation: unknown }> {
  return request<{ saved: number; human_evaluation: unknown }>(
    '/api/evaluation/phase63/review/decisions',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
}

export async function exportReviewCsv(): Promise<Blob> {
  const response = await apiFetch('/api/evaluation/phase63/review/export.csv')
  if (!response.ok) {
    throw new Error(`CSV export failed (${response.status})`)
  }
  return response.blob()
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}