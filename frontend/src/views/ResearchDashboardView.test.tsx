import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ResearchDashboardView } from './ResearchDashboardView'
import type { DashboardPayload, QuestionSummary } from '../services/researchApi.ts'
import * as api from '../services/researchApi.ts'

vi.mock('../services/researchApi.ts', () => ({
  listExperiments: vi.fn(),
  getDashboard: vi.fn(),
  setPaused: vi.fn(),
  exportQuestionsCsv: vi.fn(),
  exportQuestionsJson: vi.fn(),
  exportPayloadJson: vi.fn(),
}))

function aggregate(overrides: Record<string, unknown> = {}) {
  return {
    n: 30,
    errors: 0,
    abstained: 7,
    abstention_accuracy: { estimate: 0.9, ci_low: 0.8, ci_high: 1, confidence: 0.95, method: 'test', n: 30 },
    citation_precision_mean: { estimate: 1, ci_low: 1, ci_high: 1, confidence: 0.95, method: 'test', n: 30 },
    reference_recall_mean: { estimate: 0.5, ci_low: 0.4, ci_high: 0.6, confidence: 0.95, method: 'test', n: 30 },
    recall_at_k_mean: { estimate: 0.5, ci_low: 0.4, ci_high: 0.6, confidence: 0.95, method: 'test', n: 30 },
    mrr_mean: { estimate: 0.4, ci_low: 0.3, ci_high: 0.5, confidence: 0.95, method: 'test', n: 30 },
    claims_total: 10,
    claims_supported: 8,
    claims_unsupported: 2,
    unsupported_claim_rate: { estimate: 0.2, ci_low: 0.1, ci_high: 0.3, confidence: 0.95, method: 'test', n: 30 },
    rows_with_blocking_unsupported_claims: 1,
    rows_with_citations: 30,
    rows_with_evidence: 30,
    retry_rows: 2,
    retry_count_mean: { estimate: 1, ci_low: 0, ci_high: 2, confidence: 0.95, method: 'test', n: 30 },
    wall_ms_mean: { estimate: 12000, ci_low: 11000, ci_high: 13000, confidence: 0.95, method: 'test', n: 30 },
    wall_ms_median: { estimate: 11500, ci_low: 11000, ci_high: 12000, confidence: 0.95, method: 'test', n: 30 },
    wall_ms_p95: { estimate: 14000, ci_low: 13000, ci_high: 15000, confidence: 0.95, method: 'test', n: 30 },
    retrieval_ms_mean: { estimate: 1500, ci_low: 1400, ci_high: 1600, confidence: 0.95, method: 'test', n: 30 },
    generation_ms_mean: { estimate: 8000, ci_low: 7800, ci_high: 8200, confidence: 0.95, method: 'test', n: 30 },
    counts: {
      correct_abstentions: 4,
      false_abstentions: 3,
      abstention_misses: 0,
      correct_answers: 23,
    },
    ...overrides,
  }
}

function payload(): DashboardPayload {
  // Mirrors the real backend contract in evaluation/dashboard_data.py:
  // summary.by_suite_config[suite][config] = aggregate.
  const estimate = (value: number) => ({
    estimate: value,
    ci_low: value,
    ci_high: value,
    confidence: 0.95,
    method: 'test',
    n: 100,
  })
  const suiteAggregate = (overrides: Record<string, unknown>) =>
    aggregate({
      n: 100,
      claims_total: 0,
      claims_supported: 0,
      claims_unsupported: 0,
      unsupported_claim_rate: null,
      retry_rows: 0,
      retry_count_mean: estimate(0),
      ...overrides,
    })
  const bySuiteConfig = {
    benchmark: {
      llm_only: suiteAggregate({
        reference_recall_mean: estimate(0),
        citation_precision_mean: estimate(0),
        wall_ms_mean: estimate(9727.66221),
        retrieval_ms_mean: estimate(0),
        generation_ms_mean: estimate(9387.67133),
        rows_with_citations: 0,
      }),
      semantic_rag: suiteAggregate({
        reference_recall_mean: estimate(0.344999),
        citation_precision_mean: estimate(1),
        wall_ms_mean: estimate(21883.09518),
        retrieval_ms_mean: estimate(5549.6417),
        generation_ms_mean: estimate(16067.00905),
      }),
      hybrid_rag: suiteAggregate({
        reference_recall_mean: estimate(0.54),
        citation_precision_mean: estimate(1),
        wall_ms_mean: estimate(23080.89626),
        retrieval_ms_mean: estimate(6528.50381),
        generation_ms_mean: estimate(16287.09183),
      }),
      adaptive_hybrid_verified: suiteAggregate({
        reference_recall_mean: estimate(0.54),
        citation_precision_mean: estimate(1),
        unsupported_claim_rate: estimate(0.15899),
        wall_ms_mean: estimate(26207.45641),
        retrieval_ms_mean: estimate(6362.54694),
        generation_ms_mean: estimate(12666.11978),
        retry_rows: 21,
        retry_count_mean: estimate(0.39),
        claims_total: 673,
        claims_supported: 566,
        claims_unsupported: 107,
      }),
    },
    ablations: {
      llm_only: suiteAggregate({
        reference_recall_mean: estimate(0),
        citation_precision_mean: estimate(0),
        wall_ms_mean: estimate(9700),
        retrieval_ms_mean: estimate(0),
        generation_ms_mean: estimate(9300),
        rows_with_citations: 0,
      }),
      semantic_only: suiteAggregate({
        reference_recall_mean: estimate(0.34),
        citation_precision_mean: estimate(1),
        wall_ms_mean: estimate(21000),
        retrieval_ms_mean: estimate(5500),
        generation_ms_mean: estimate(15500),
      }),
      lexical_only: suiteAggregate({
        reference_recall_mean: estimate(0.38),
        citation_precision_mean: estimate(1),
        wall_ms_mean: estimate(18000),
        retrieval_ms_mean: estimate(1500),
        generation_ms_mean: estimate(12000),
      }),
      hybrid_no_verify: suiteAggregate({
        reference_recall_mean: estimate(0.54),
        citation_precision_mean: estimate(1),
        wall_ms_mean: estimate(17696.81838),
        retrieval_ms_mean: estimate(0),
        generation_ms_mean: estimate(10922.31433),
      }),
      full_adaptive_verified: suiteAggregate({
        reference_recall_mean: estimate(0.55),
        citation_precision_mean: estimate(1),
        unsupported_claim_rate: estimate(0.186441),
        wall_ms_mean: estimate(25616.18301),
        retrieval_ms_mean: estimate(6093.93449),
        generation_ms_mean: estimate(9303.43092),
        retry_rows: 27,
        retry_count_mean: estimate(0.49),
        claims_total: 708,
        claims_supported: 576,
        claims_unsupported: 132,
      }),
    },
  }
  const byConfig = Object.fromEntries(
    Object.values(bySuiteConfig).flatMap((configs) => Object.entries(configs)),
  )
  const question = (
    id: string,
    config: string,
    overrides: Partial<QuestionSummary> = {},
  ): QuestionSummary => ({
    question_id: id,
    config,
    suite: 'benchmark',
    repo: 'fastapi',
    category: 'code_understanding',
    split: 'development',
    correction_id: null,
    question_original: null,
    question: `Question ${id}`,
    abstained: false,
    abstain_expected: false,
    abstention_correct: true,
    citation_precision: 1,
    reference_recall: 0.5,
    recall_at_k: 0.5,
    mrr: 0.4,
    claims_total: 0,
    claims_supported: 0,
    claims_unsupported: 0,
    has_blocking_unsupported_claims: false,
    retry_count: 0,
    wall_ms: 12000,
    retrieval_ms: 1500,
    generation_ms: 8000,
    citation_count: 8,
    evidence_citation_count: 8,
    has_evidence: true,
    trace_steps: 1,
    error: null,
    answer_chars: 500,
    has_answer: true,
    ...overrides,
  })
  return {
    generated_at: '2026-12-19T22:00:00Z',
    experiment: {
      name: 'phase6.2',
      query: 'phase6.2',
      experiment_version: 'phase6.2',
      state: 'running',
      expected_pairs: 900,
      completed_pairs: 100,
      remaining_pairs: 800,
      complete: false,
      percent_complete: 100 / 900,
      eta_seconds: 600000,
      rows_per_minute: 10,
      current_pair: 'cu-001/llm_only',
      model: { provider: 'ollama', model: 'qwen2.5-coder:7b' },
      index: { 'e3cb8f5e78934ac38940244bf0d4020f': 13891, '44fb5f7198a247dc9795d26b993f7765': 548 },
      frozen_index: { ok: true },
      git_commit: 'abc123',
      dataset_correction_version: '1.0.0',
      split_counts: { development: 80, held_out: 20 },
      held_out_question_ids: ['nx-007'],
      lock: null,
      pause_file: null,
    },
    scope: {
      questions: 30,
      configs: 8,
      config_pairs: 9,
      rows: 270,
      expected_pairs: 900,
      completed_pairs: 100,
      complete: false,
      is_preliminary: false,
      phase: 'final',
    },
    summary: {
      overall: aggregate({}),
      by_suite: {
        benchmark: aggregate({}),
        ablations: aggregate({}),
      },
      by_config: byConfig,
      by_suite_config: bySuiteConfig,
      by_category: { code_understanding: aggregate({}) },
      by_repo: { fastapi: aggregate({}) },
      by_split: { development: aggregate({}), held_out: aggregate({}) },
      abstention: {
        precision: 0.5,
        recall: 1,
        f1: 0.66,
        accuracy: 0.9,
        support: { abstain: 4, answer: 26, total: 30 },
        matrix: {
          predicted_abstain: { actual_abstain: 4, actual_answer: 3 },
          predicted_answer: { actual_abstain: 0, actual_answer: 23 },
        },
      },
      abstention_adaptive: {
        precision: 0.571,
        recall: 1,
        f1: 0.727,
        accuracy: 0.9,
        support: { abstain: 7, answer: 53, total: 60 },
        matrix: {
          predicted_abstain: { actual_abstain: 4, actual_answer: 3 },
          predicted_answer: { actual_abstain: 0, actual_answer: 53 },
        },
      },
      abstention_by_config: {},
      abstention_by_suite_config: {},
      claim_verification_confusion: {
        source: 'test',
        n_examples: 156,
        confusion_matrix: {
          supported: { supported: 101, contradicted: 0, insufficient_evidence: 0 },
          contradicted: { supported: 0, contradicted: 45, insufficient_evidence: 0 },
          insufficient_evidence: { supported: 0, contradicted: 0, insufficient_evidence: 10 },
        },
        per_class: {},
        macro: { precision: 1, recall: 1, f1: 1 },
        by_split: {},
      },
      failures: {
        total_failure_rows: 1,
        by_reason: { false_abstention: 1 },
        by_config: { adaptive_hybrid_verified: 1 },
        by_suite: { benchmark: 1 },
        false_abstentions: 1,
        abstention_misses: 0,
        unsupported_claim_rows: 0,
        blocking_claim_rows: 0,
        error_rows: 0,
        examples: [
          {
            question_id: 'q2',
            config: 'adaptive_hybrid_verified',
            suite: 'benchmark',
            repo: 'fastapi',
            category: 'ambiguous',
            split: 'development',
            reasons: ['false_abstention'],
            abstained: true,
            abstain_expected: false,
            claims_total: 0,
            claims_unsupported: 0,
            answer_chars: 0,
            correction_id: null,
            question_original: null,
          },
        ],
      },
    },
    questions: [
      question('q1', 'adaptive_hybrid_verified'),
      question('q2', 'adaptive_hybrid_verified', {
        abstained: true,
        abstention_correct: false,
        question: 'Ambiguous q2',
      }),
    ],
    before_after_phase61_after: {
      n_before: 270,
      n_after: 270,
      comparisons: [],
      by_config: {
        adaptive_hybrid_verified: {
          n_before: 30,
          n_after: 30,
          comparisons: [
            {
              metric: 'reference_recall',
              n_pairs: 30,
              before: 0.47,
              after: 0.51,
              delta: 0.04,
              ci_low: 0.01,
              ci_high: 0.07,
            },
          ],
        },
      },
    },
    corrections: { version: '1.0.0', corrections: [{ question_id: 'cu-002' }] },
    experiments: [
      {
        name: 'phase6.2',
        query: 'phase6.2',
        path: 'evaluation/results/phase6.2',
        experiment_version: 'phase6.2',
        state: 'running',
        completed_pairs: 100,
        expected_pairs: 900,
        percent_complete: 100 / 900,
        eta_seconds: 600000,
        model: null,
        index: null,
        frozen_index: null,
        benchmark_rows: 0,
        ablation_rows: 0,
      },
      {
        name: 'phase6.1-after',
        query: 'phase6.1-after',
        path: 'evaluation/results/phase6.1/after',
        experiment_version: null,
        state: 'complete',
        completed_pairs: 270,
        expected_pairs: 270,
        percent_complete: 1,
        eta_seconds: 0,
        model: null,
        index: null,
        frozen_index: null,
        benchmark_rows: 120,
        ablation_rows: 150,
      },
    ],
    notes: [],
  }
}

describe('ResearchDashboardView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.listExperiments).mockResolvedValue({
      experiments: [
        {
          name: 'phase6.2',
          query: 'phase6.2',
          path: 'evaluation/results/phase6.2',
          experiment_version: 'phase6.2',
          state: 'running',
          completed_pairs: 100,
          expected_pairs: 900,
          percent_complete: 100 / 900,
          eta_seconds: 600000,
          model: null,
          index: null,
          frozen_index: null,
          benchmark_rows: 0,
          ablation_rows: 0,
        },
        {
          name: 'phase6.1-after',
          query: 'phase6.1-after',
          path: 'evaluation/results/phase6.1/after',
          experiment_version: null,
          state: 'complete',
          completed_pairs: 270,
          expected_pairs: 270,
          percent_complete: 1,
          eta_seconds: 0,
          model: null,
          index: null,
          frozen_index: null,
          benchmark_rows: 120,
          ablation_rows: 150,
        },
      ],
      corrections: { version: '1.0.0', corrections: [] },
      splits: { development: [], held_out: [] },
    })
    vi.mocked(api.getDashboard).mockResolvedValue(payload())
    vi.mocked(api.setPaused).mockResolvedValue({})
    vi.mocked(api.exportQuestionsCsv).mockImplementation(() => undefined)
    vi.mocked(api.exportQuestionsJson).mockImplementation(() => undefined)
    vi.mocked(api.exportPayloadJson).mockImplementation(() => undefined)
  })

  it('loads and renders experiment progress, KPIs, and tables', async () => {
    render(<ResearchDashboardView />)
    expect(await screen.findByText('Research Dashboard')).toBeTruthy()
    expect(await screen.findByText('100 / 900')).toBeTruthy()
    expect(await screen.findByText('Adaptive abstention F1')).toBeTruthy()
    expect(await screen.findByText(/Benchmark architecture and retrieval/)).toBeTruthy()
    expect(await screen.findByText('Question and response inspection')).toBeTruthy()
  })

  it('renders nested by_suite_config aggregates for all nine suite/config combinations', async () => {
    render(<ResearchDashboardView />)
    await screen.findByText('100 / 900')

    // Adaptive benchmark + ablation KPIs resolve from by_suite_config[suite][config].
    expect(screen.getByText(/Benchmark 0\.540 · full adaptive 0\.550/)).toBeTruthy()
    expect(screen.getByText(/Full adaptive 0\.186 · verified claims only/)).toBeTruthy()
    expect(screen.getByText(/Mean retries 0\.39 · full adaptive 27 rows/)).toBeTruthy()
    expect(screen.getByText('21')).toBeTruthy()
    expect(screen.getByText(/Full adaptive 25,?616 ms/)).toBeTruthy()

    // Every suite/config pair reaches the charts (latency + retries charts).
    for (const config of [
      'bench: llm_only',
      'bench: semantic_rag',
      'bench: hybrid_rag',
      'bench: adaptive_hybrid_verified',
      'abl: llm_only',
      'abl: semantic_only',
      'abl: lexical_only',
      'abl: hybrid_no_verify',
      'abl: full_adaptive_verified',
    ]) {
      expect(screen.getAllByText(config).length).toBeGreaterThanOrEqual(2)
    }

    // Claim totals for verified configurations are read from the adaptive aggregates.
    expect(screen.getAllByText('adaptive_hybrid_verified').length).toBeGreaterThanOrEqual(2)
    expect(screen.getAllByText('full_adaptive_verified').length).toBeGreaterThanOrEqual(2)
  })

  it('filters questions by search text', async () => {
    const user = userEvent.setup()
    render(<ResearchDashboardView />)
    await screen.findByText('Question q1')
    await user.type(screen.getByLabelText('Search'), 'q2')
    await waitFor(() => {
      expect(screen.queryByText('Question q1')).toBeNull()
    })
    expect(screen.getByText('Ambiguous q2')).toBeTruthy()
  })

  it('toggles the dashboard theme and persists it', async () => {
    const user = userEvent.setup()
    window.localStorage.setItem('codeforge-theme', 'dark')
    render(<ResearchDashboardView />)
    await screen.findByText('100 / 900')
    await user.click(screen.getByRole('button', { name: /Switch to (light|dark)/ }))
    expect(document.querySelector('.research-dashboard')?.getAttribute('data-research-theme')).toBe('light')
    expect(window.localStorage.getItem('codeforge-theme')).toBe('light')
  })

  it('pauses the running experiment', async () => {
    const user = userEvent.setup()
    render(<ResearchDashboardView />)
    await screen.findByRole('button', { name: /Pause/ })
    await user.click(screen.getByRole('button', { name: /Pause/ }))
    await waitFor(() => {
      expect(api.setPaused).toHaveBeenCalledWith('phase6.2', true)
    })
  })

  it('exports filtered rows as CSV', async () => {
    const user = userEvent.setup()
    render(<ResearchDashboardView />)
    await screen.findByRole('button', { name: /CSV/ })
    await user.click(screen.getByRole('button', { name: /CSV/ }))
    expect(api.exportQuestionsCsv).toHaveBeenCalled()
  })
})