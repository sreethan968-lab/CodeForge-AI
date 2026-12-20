export type ConnectionState = 'loading' | 'connected' | 'unreachable'

export type BackendStatus = {
  connection: ConnectionState
  serviceName: string
  serviceVersion: string
}

export type ViewId =
  | 'overview'
  | 'demo'
  | 'repositories'
  | 'assistant'
  | 'analysis'
  | 'graph'
  | 'research'
  | 'research-validation'
  | 'tests'
  | 'activity'
  | 'mcp'
  | 'settings'

export type AIProvider = 'ollama' | 'openai'

export type ModelAvailability = {
  provider: AIProvider
  label: string
  available: boolean
  configured: boolean
  local: boolean
}

export type GraphNodeType = 'file' | 'function' | 'class' | 'method' | 'import' | 'unknown'

export type GraphEdgeType = 'contains' | 'imports' | 'calls' | 'tests'

export interface GraphNode {
  id: string
  label: string
  type: GraphNodeType
  path: string | null
  start_line: number | null
  end_line: number | null
  signature: string | null
  cluster: string | null
  resolved: boolean
  object_id: string | null
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  type: GraphEdgeType
  resolved: boolean
}

export interface GraphStats {
  node_count: number
  edge_count: number
  file_count: number
  symbol_count: number
  resolved_edge_count: number
  unresolved_edge_count: number
  build_ms: number
}

export interface GraphData {
  repository_id: string
  object_id: string | null
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: GraphStats
  head_commit: string | null
  cache_source?: 'build' | 'cache'
}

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

export interface RAGCitation {
  repository_id: string
  path: string
  object_id: string
  language: string
  start_line: number
  end_line: number
  snippet: string
}

export interface RAGResponse {
  repository_id: string
  answer: string
  citations: RAGCitation[]
  provider: string
  model: string
  retrieval_mode: 'hybrid' | 'lexical' | 'none'
  retrieval_ms: number
  generation_ms: number
  context_chars: number
  input_tokens: number
  output_tokens: number
  total_tokens: number
  verification_report: any
  retry_count: number
  sufficient_evidence: boolean | null
  abstained: boolean
}
