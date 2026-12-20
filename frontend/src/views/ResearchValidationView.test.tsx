import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ResearchValidationView } from './ResearchValidationView'
import * as phase63Api from '../services/phase63Api.ts'
import type { ReviewRow } from '../services/phase63Api.ts'

vi.mock('../services/phase63Api.ts', () => ({
  getPhase63Summary: vi.fn(),
  getReviewQueue: vi.fn(),
  submitReviewDecisions: vi.fn(),
  exportReviewCsv: vi.fn(),
  downloadBlob: vi.fn(),
}))

function row(questionId: string, architecture: string, reviewed = false): ReviewRow {
  return {
    experiment: 'phase6.2',
    suite: 'benchmark',
    question_id: questionId,
    architecture,
    repo: 'fastapi',
    split: 'development',
    abstained: false,
    abstain_expected: false,
    abstention_correct: true,
    answer: `Saved answer for ${questionId}`,
    answer_chars: 24,
    citations: [],
    citation_count: 0,
    original_claims_total: 2,
    original_claims_supported: 1,
    original_claims_unsupported: 1,
    fresh_verification_status: 'verified',
    fresh_claims_total: 2,
    fresh_supported: 1,
    fresh_contradicted: 0,
    fresh_insufficient_evidence: 1,
    fresh_factual_errors: 0,
    fresh_unsupported_aggregate: 1,
    fresh_unsupported_not_contradicted: 1,
    wall_ms: 1000,
    retrieval_ms: 100,
    generation_ms: 900,
    retry_count: 0,
    error: null,
    review_status: reviewed ? 'reviewed' : 'pending_human_review',
    answer_correctness_rubric: reviewed ? ('correct' as const) : null,
    reviewer: reviewed ? 'human-reviewer' : null,
    notes: reviewed ? 'ok' : '',
    reviewed_at: reviewed ? '2026-12-20T00:00:00Z' : null,
  }
}

function summary() {
  return {
    human_evaluation: {
      total_rows: 2,
      reviewed: 0,
      pending_human_review: 2,
      rubric_counts: {},
      orphan_decisions: 0,
      reviewer_count: 0,
      last_reviewed_at: null,
    },
    verification: {
      totals: {
        rows: 2,
        verified_rows: 2,
        no_claims_extracted_rows: 0,
        verification_error_rows: 0,
        claims_total: 4,
        supported: 2,
        contradicted: 0,
        insufficient_evidence: 2,
        factual_errors: 0,
        unsupported_aggregate: 2,
        unsupported_not_contradicted: 2,
        original_verification_absent_rows: 0,
        original_vs_fresh_disagreements: 0,
        original_claims_but_fresh_unavailable_rows: 0,
      },
      by_suite_config_split: {
        'benchmark|adaptive_hybrid_verified|development': {
          rows: 2,
          verified_rows: 2,
          no_claims_extracted_rows: 0,
          claims_total: 4,
          supported: 2,
          contradicted: 0,
          insufficient_evidence: 2,
          unsupported_aggregate: 2,
          original_claims_total: 4,
          disagreements: 0,
        },
      },
      disagreement_details: [],
      unavailable_count: 0,
    },
    performance: {
      component_cold_warm: {
        score_embeddings: { cold_ms: 100, warm_ms: 100, cold_warm_ratio: 1 },
        bm25_index_search: { cold_ms: 200, warm_ms: 20, cold_warm_ratio: 10 },
      },
      embedding_score_cache: { numpy_available: false, engaged: false, cache_entries_after_measurement: 0 },
      mocked_graph_calls: {
        initial_sufficient: { calls: { retrieve: 1, synthesize: 1, verify: 1 } },
        adaptive_max_retries: { calls: { retrieve: 3, synthesize: 3, verify: 3, refine: 2 } },
      },
      saved_rows_by_architecture: {
        adaptive_hybrid_verified: {
          rows: 2,
          retry_rows: 1,
          mean_retry_count: 0.5,
          wall_ms_mean: 2000,
          retrieval_ms_mean: 200,
          generation_ms_mean: 1800,
        },
      },
    },
    statistical: {
      summary: {
        comparisons: 1,
        improvement: 1,
        degradation: 0,
        inconclusive: 0,
        insufficient_pairs: 0,
        small_held_out: 0,
      },
      improvements: [
        {
          pair_id: 'test_pair',
          pair_description: 'test A vs test B',
          split: 'development',
          metric: 'reference_recall',
          mean_benefit_positive_b_better: 0.1,
          ci_low: 0.01,
          ci_high: 0.2,
          paired_questions: 80,
        },
      ],
      degradations: [],
      inconclusive_count: 0,
    },
    dataset_quality: {
      category_counts: {
        applicable_retrieval: 1,
        empty_reference_files: 1,
        ambiguous: 0,
        incomplete_ground_truth: 1,
        nonexistent_symbol: 1,
        missing_pinned_files: 1,
      },
      overall: {
        applicable_retrieval: { rows: 2, questions: 1, reference_recall_mean: 0.5, mrr_mean: 0.4, abstention_accuracy: 0.9 },
        quality_flagged: { rows: 2, questions: 1, reference_recall_mean: 0, mrr_mean: 0, abstention_accuracy: 0.5 },
      },
      missing_pinned_file_paths: { q1: ['app/services/missing.py'] },
    },
    challenge: {
      validation: {
        questions_total: 36,
        difficult_count: 24,
        nonexistent_count: 12,
        isolated: true,
        unique_ids: true,
        not_in_phase62_ids: true,
        passed: true,
      },
    },
    rubrics: {
      correct: 'Fully correct.',
      partially_correct: 'Partial.',
      incorrect: 'Incorrect.',
      appropriate_abstention: 'Appropriate abstention.',
      incorrect_abstention: 'Incorrect abstention.',
    },
    limitations: ['Test limitation.'],
  }
}

describe('ResearchValidationView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(phase63Api.getPhase63Summary).mockResolvedValue(summary() as any)
    vi.mocked(phase63Api.getReviewQueue).mockResolvedValue({
      total: 2,
      rubrics: ['correct', 'partially_correct', 'incorrect', 'appropriate_abstention', 'incorrect_abstention'],
      rubric_definitions: {},
      rows: [row('q1', 'adaptive_hybrid_verified'), row('q2', 'full_adaptive_verified', true)],
    })
    vi.mocked(phase63Api.submitReviewDecisions).mockResolvedValue({ saved: 1, human_evaluation: {} })
    vi.mocked(phase63Api.exportReviewCsv).mockResolvedValue(new Blob(['csv'], { type: 'text/csv' }))
  })

  it('loads the validation summary and pending queue', async () => {
    render(<ResearchValidationView />)
    expect(await screen.findByText('Research validation')).toBeTruthy()
    expect(await screen.findByText('q1')).toBeTruthy()
    expect(screen.getByText('q2')).toBeTruthy()
    expect(screen.getByText('Pending human review')).toBeTruthy()
    expect(screen.getByText('Human evaluation status')).toBeTruthy()
    expect(screen.getByText('pending')).toBeTruthy()
  })

  it('saves a human decision only with reviewer and rubric', async () => {
    const user = userEvent.setup()
    render(<ResearchValidationView />)
    await screen.findByText('q1')
    const saveButton = screen.getAllByRole('button', { name: /Save human review/ })[0]
    expect(saveButton).toBeDisabled()

    await user.type(screen.getByPlaceholderText('Your name'), 'human-reviewer')
    const q1Row = screen.getByText('q1').closest('tr') as HTMLElement
    const selects = within(q1Row).getAllByRole('combobox')
    await user.selectOptions(selects[0], 'partially_correct')
    await user.click(saveButton)

    await waitFor(() => {
      expect(phase63Api.submitReviewDecisions).toHaveBeenCalledWith({
        decisions: [
          expect.objectContaining({
            question_id: 'q1',
            architecture: 'adaptive_hybrid_verified',
            rubric: 'partially_correct',
            reviewer: 'human-reviewer',
          }),
        ],
      })
    })
    expect(await screen.findByText(/Saved human review for q1/)).toBeTruthy()
  })

  it('exports the review CSV', async () => {
    const user = userEvent.setup()
    render(<ResearchValidationView />)
    await screen.findByText('q1')
    await user.click(screen.getByRole('button', { name: /Export review CSV/ }))
    await waitFor(() => {
      expect(phase63Api.exportReviewCsv).toHaveBeenCalled()
      expect(phase63Api.downloadBlob).toHaveBeenCalled()
    })
  })
})