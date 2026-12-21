import { apiFetch as fetch, apiResponseError } from './apiClient.ts'
import type { RAGCitation, RAGResponse } from '../types.ts'

export type { RAGCitation, RAGResponse }

export interface RepositoryMetadata {
  id: string
  name: string
  owner: string
  url: string
  branch: string
  total_files: number
  languages: Record<string, number>
  status: string
  head_commit: string | null
}

export async function listRepositories(): Promise<RepositoryMetadata[]> {
  const response = await fetch('/api/repositories')

  if (!response.ok) {
    throw await apiResponseError(response, 'Unable to load repositories.')
  }

  return response.json()
}

export async function importRepository(
  url: string
): Promise<RepositoryMetadata> {
  const response = await fetch('/api/repositories/import', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ url }),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Repository import failed.'
    )
  }

  return response.json()
}

export interface RepositoryRevisionStatus {
  repository_id: string
  branch: string
  indexed_commit: string | null
  latest_commit: string | null
  update_available: boolean
}

export interface RepositoryRefreshSummary {
  repository_id: string
  previous_commit: string | null
  current_commit: string
  changed_files: number
  deleted_files: number
  unchanged_files: number
  symbols_reindexed: number
  search_documents_updated: number
  embeddings_indexed: number
  embedding_status: string
  warnings: string[]
}

export async function getRepositoryRevisionStatus(
  repositoryId: string,
  signal?: AbortSignal
): Promise<RepositoryRevisionStatus> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/refresh-status`,
    { signal }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to check repository revision.'
    )
  }
  return response.json()
}

export async function refreshRepository(
  repositoryId: string
): Promise<RepositoryRefreshSummary> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/refresh`,
    { method: 'POST' }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to refresh repository.'
    )
  }
  return response.json()
}

export interface RepositoryFile {
  repository_id: string
  path: string
  name: string
  extension: string
  language: string
  size_bytes: number
  object_id: string
  is_binary: boolean | null
  is_readable: boolean
}

export interface FileContent {
  path: string
  language: string
  size_bytes: number
  content: string
  line_count: number
  encoding: string
}

export type CodeSymbolKind =
  | 'function'
  | 'class'
  | 'method'
  | 'import'

export interface CodeSymbol {
  symbol_id: number | null
  repository_id: string
  path: string
  object_id: string
  language: string
  name: string
  kind: CodeSymbolKind
  signature: string
  start_line: number
  end_line: number
  parent_name: string | null
}

export type StructureStatus =
  | 'not_indexed'
  | 'parsed'
  | 'error'
  | 'unsupported'
  | 'skipped'
  | 'stale'

export interface FileStructure {
  repository_id: string
  path: string
  object_id: string
  language: string
  status: StructureStatus
  error: string | null
  can_index: boolean
  symbols: CodeSymbol[]
}

export async function listRepositoryFiles(
  repositoryId: string,
  signal?: AbortSignal
): Promise<RepositoryFile[]> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/files`,
    { signal }
  )

  if (!response.ok) {
    throw await apiResponseError(response, 'Unable to load repository files.')
  }

  return response.json()
}

export async function getRepositoryFileStructure(
  repositoryId: string,
  path: string,
  signal?: AbortSignal
): Promise<FileStructure> {
  const params = new URLSearchParams({ path })
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/structure?${params}`,
    { signal }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to load code structure.'
    )
  }

  return response.json()
}

export async function indexRepositoryFileStructure(
  repositoryId: string,
  path: string,
  signal?: AbortSignal
): Promise<FileStructure> {
  const params = new URLSearchParams({ path })
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/structure/index?${params}`,
    { method: 'POST', signal }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to index code structure.'
    )
  }

  return response.json()
}

export async function getRepositoryFileContent(
  repositoryId: string,
  path: string,
  signal?: AbortSignal
): Promise<FileContent> {
  const params = new URLSearchParams({ path })

  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/content?${params}`,
    { signal }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to retrieve file content.'
    )
  }

  return response.json()
}

export interface SearchResult {
  repository_id: string
  path: string
  object_id: string
  language: string
  score: number
  start_line: number
  snippet: string
}

export interface SearchSummary {
  repository_id: string
  indexed_files: number
  skipped_files: number
}

export async function indexRepositorySearch(
  repositoryId: string,
  signal?: AbortSignal
): Promise<SearchSummary> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/search/index`,
    { method: 'POST', signal }
  )

  if (!response.ok) {
    throw await apiResponseError(response, 'Unable to index repository search.')
  }

  return response.json()
}

export async function searchRepositoryCode(
  repositoryId: string,
  query: string,
  limit = 20,
  signal?: AbortSignal
): Promise<SearchResult[]> {
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
  })
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/search?${params}`,
    { signal }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to search repository code.'
    )
  }

  return response.json()
}

export async function semanticSearchRepository(
  repositoryId: string,
  message: string
): Promise<RAGResponse> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/semantic-search`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to run semantic search.'
    )
  }
  return response.json()
}

export interface AssistantResponse {
  repository_id: string
  answer: string
  evidence: SearchResult[]
}

export async function queryRepositoryAssistant(
  repositoryId: string,
  message: string,
  signal?: AbortSignal
): Promise<AssistantResponse> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/assistant/query`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
      signal,
    }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to query the repository assistant.'
    )
  }

  return response.json()
}

export type WorkflowKind = 'debug' | 'refactor' | 'test'

export interface WorkflowStep {
  title: string
  description: string
}

export interface WorkflowPlan {
  repository_id: string
  kind: WorkflowKind
  summary: string
  steps: WorkflowStep[]
  evidence: SearchResult[]
}

export async function createRepositoryWorkflowPlan(
  repositoryId: string,
  kind: WorkflowKind,
  query: string,
  signal?: AbortSignal
): Promise<WorkflowPlan> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/workflow/plan`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind, query }),
      signal,
    }
  )

  if (!response.ok) {
    throw await apiResponseError(response, 'Unable to create the repository workflow plan.')
  }

  return response.json()
}

export type WorkflowRunStatus =
  | 'pending_approval'
  | 'approved'
  | 'rejected'
  | 'cancelled'

export interface WorkflowRun {
  run_id: string
  repository_id: string
  kind: WorkflowKind
  status: WorkflowRunStatus
  summary: string
  details: string | null
  created_at: string
}

export async function createRepositoryWorkflowRun(
  repositoryId: string,
  kind: WorkflowKind,
  summary: string,
  details: string
): Promise<WorkflowRun> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/workflow/runs`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind, summary, details }),
    }
  )
  if (!response.ok) throw await apiResponseError(response, 'Unable to create workflow run.')
  return response.json()
}

export async function listRepositoryWorkflowRuns(
  repositoryId: string
): Promise<WorkflowRun[]> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/workflow/runs`
  )
  if (!response.ok) throw await apiResponseError(response, 'Unable to load workflow runs.')
  return response.json()
}

export async function decideRepositoryWorkflowRun(
  repositoryId: string,
  runId: string,
  decision: 'approve' | 'reject'
): Promise<WorkflowRun> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/workflow/runs/${encodeURIComponent(runId)}/decision`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision }),
    }
  )
  if (!response.ok) throw await apiResponseError(response, 'Unable to update workflow run.')
  return response.json()
}

export interface EvaluationSummary {
  repositories: number
  indexed_files: number
  readable_files: number
  analyzed_files: number
  symbols: number
  search_documents: number
  workflow_runs: number
}

export async function getEvaluationSummary(): Promise<EvaluationSummary> {
  const response = await fetch('/api/evaluation/summary')
  if (!response.ok) throw await apiResponseError(response, 'Unable to load evaluation summary.')
  return response.json()
}

export interface ProviderStatus {
  llm_provider: string
  llm_model: string
  llm_available: boolean
  embedding_provider: string
  embedding_model: string
  embedding_available: boolean
  qdrant_url: string
  qdrant_configured: boolean
  llm_num_ctx: number
  llm_num_predict: number
  llm_max_context_chars: number
  llm_temperature: number
  openai_enabled: boolean
  openai_model: string
  openai_configured: boolean
}

export async function getProviderStatus(): Promise<ProviderStatus> {
  const response = await fetch('/api/providers/status')
  if (!response.ok) throw await apiResponseError(response, 'Unable to load AI provider status.')
  return response.json()
}

export interface EmbeddingSummary {
  repository_id: string
  indexed_chunks: number
  skipped_chunks: number
  provider: string
  model: string
  dimensions: number | null
  duration_ms: number
  more_chunks_available: boolean
}

export async function indexRepositoryEmbeddings(
  repositoryId: string
): Promise<EmbeddingSummary> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/embeddings/index`,
    { method: 'POST' }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to index repository embeddings.'
    )
  }
  return response.json()
}

export async function queryRepositoryRAG(
  repositoryId: string,
  message: string,
  provider?: string
): Promise<RAGResponse> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/rag/query`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, provider }),
    }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to query repository RAG.'
    )
  }
  return response.json()
}

import type { GraphData } from '../types.ts'

export async function getRepositoryGraph(
  repositoryId: string
): Promise<GraphData> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/graph`
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to load repository graph.'
    )
  }
  return response.json()
}

export interface AgentDraft {
  repository_id: string
  kind: WorkflowKind
  summary: string
  draft: string
  provider: string
  model: string
  evidence: RAGCitation[]
  retrieval_ms: number
  generation_ms: number
  context_chars: number
}

export async function createRepositoryAgentDraft(
  repositoryId: string,
  kind: WorkflowKind,
  query: string
): Promise<AgentDraft> {
  const response = await fetch(
    `/api/repositories/${encodeURIComponent(repositoryId)}/workflow/draft`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind, query }),
    }
  )
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to generate a repository draft.'
    )
  }
  return response.json()
}
