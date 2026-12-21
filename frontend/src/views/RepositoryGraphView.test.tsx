import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

import { RepositoryGraphView } from '../views/RepositoryGraphView'
import { getRepositoryGraph, listRepositories } from '../services/repositoryApi'
import type { GraphData, GraphEdge } from '../types'
import { filterGraphData } from '../components/graphFiltering'

vi.mock('../services/repositoryApi', () => ({
  listRepositories: vi.fn(),
  getRepositoryGraph: vi.fn(),
  queryRepositoryRAG: vi.fn(),
}))

vi.mock('../components/GraphVisualization', () => ({
  GraphVisualization: ({ nodes, edges }: { nodes: unknown[]; edges: unknown[] }) => (
    <div data-testid="graph-visualization">
      {nodes.length} nodes, {edges.length} edges
    </div>
  ),
}))

// The backend builds node IDs as kind<US>path<US>name<US>line where
// <US> is the Unicode Unit Separator (\u001f). See app/services/graph_service.py.
const US = '\u001f'

const NODE_FILE_MAIN = `file${US}src/main.py`
const NODE_FILE_UTILS = `file${US}src/utils.py`
const NODE_FN_MAIN = `function${US}src/main.py${US}main${US}3`
const NODE_FN_HELPER = `function${US}src/utils.py${US}helper${US}1`

const mockGraph: GraphData = {
  repository_id: 'b'.repeat(32),
  object_id: 'a'.repeat(40),
  head_commit: null,
  nodes: [
    { id: NODE_FILE_MAIN, label: 'main.py', type: 'file', path: 'src/main.py', start_line: null, end_line: null, signature: null, cluster: 'src/main.py', resolved: true, object_id: 'a'.repeat(40) },
    { id: NODE_FILE_UTILS, label: 'utils.py', type: 'file', path: 'src/utils.py', start_line: null, end_line: null, signature: null, cluster: 'src/utils.py', resolved: true, object_id: 'b'.repeat(40) },
    { id: NODE_FN_MAIN, label: 'main', type: 'function', path: 'src/main.py', start_line: 3, end_line: 4, signature: 'def main():', cluster: 'src/main.py', resolved: true, object_id: 'a'.repeat(40) },
    { id: NODE_FN_HELPER, label: 'helper', type: 'function', path: 'src/utils.py', start_line: 1, end_line: 2, signature: 'def helper():', cluster: 'src/utils.py', resolved: true, object_id: 'b'.repeat(40) },
  ],
  edges: [
    // e1: contains utils.py -> helper
    { id: 'e1', source: NODE_FILE_UTILS, target: NODE_FN_HELPER, type: 'contains', resolved: true },
    // e2: contains main.py -> main
    { id: 'e2', source: NODE_FILE_MAIN, target: NODE_FN_MAIN, type: 'contains', resolved: true },
    // e3: calls main -> helper
    { id: 'e3', source: NODE_FN_MAIN, target: NODE_FN_HELPER, type: 'calls', resolved: true },
  ],
  stats: {
    node_count: 4,
    edge_count: 3,
    file_count: 2,
    symbol_count: 2,
    resolved_edge_count: 3,
    unresolved_edge_count: 0,
    build_ms: 50,
  },
}

const oneRepo = [
  { id: 'b'.repeat(32), name: 'sample', owner: 'developer', url: 'u', branch: 'main', total_files: 2, languages: {}, status: 'indexed', head_commit: null },
]

function mockRepositories(repositories: unknown[]) {
  vi.mocked(listRepositories).mockResolvedValue(repositories as never)
}

describe('RepositoryGraphView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockRepositories(oneRepo)
  })

  it('loads repositories through the shared API client instead of raw fetch', async () => {
    const fetchSpy = vi.fn()
    const originalFetch = globalThis.fetch
    globalThis.fetch = fetchSpy as unknown as typeof fetch
    try {
      vi.mocked(getRepositoryGraph).mockResolvedValue(mockGraph)
      render(<RepositoryGraphView />)
      await waitFor(() => {
        expect(listRepositories).toHaveBeenCalledTimes(1)
      })
      expect(fetchSpy).not.toHaveBeenCalled()
    } finally {
      globalThis.fetch = originalFetch
    }
  })

  it('renders the repository selector and graph header', async () => {
    vi.mocked(getRepositoryGraph).mockResolvedValue(mockGraph)

    render(<RepositoryGraphView />)

    expect(screen.getByText('Repository Intelligence Map')).toBeInTheDocument()
    expect(screen.getByLabelText('Repository')).toBeInTheDocument()
  })

  it('loads a complete fixture and asserts exactly 4 nodes and 3 edges', async () => {
    vi.mocked(getRepositoryGraph).mockResolvedValue(mockGraph)

    render(<RepositoryGraphView />)

    await waitFor(() => {
      expect(screen.getByTestId('graph-visualization')).toHaveTextContent('4 nodes, 3 edges')
    })
    expect(screen.getByText(/Build:/)).toBeInTheDocument()
  })

  it('shows loading state while repositories are being retrieved', () => {
    render(<RepositoryGraphView />)

    expect(screen.getByText('Loading repositories')).toBeInTheDocument()
    expect(screen.queryByText('Building repository graph')).not.toBeInTheDocument()
  })

  it('shows empty state and navigation action when no repositories', async () => {
    mockRepositories([])
    const onOpenRepositories = vi.fn()

    render(<RepositoryGraphView onOpenRepositories={onOpenRepositories} />)

    await waitFor(() => {
      expect(screen.getByText('No repositories imported yet')).toBeInTheDocument()
    })
    expect(screen.queryByText('Building repository graph')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Open Repositories' }))
    expect(onOpenRepositories).toHaveBeenCalledTimes(1)
  })

  it('shows error when graph loading fails', async () => {
    vi.mocked(getRepositoryGraph).mockRejectedValue(new Error('Graph unavailable'))

    render(<RepositoryGraphView />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Graph unavailable')
    })
  })

  it('clears loading state when repository retrieval fails', async () => {
    vi.mocked(listRepositories).mockRejectedValue(new Error('Unable to load repositories.'))

    render(<RepositoryGraphView />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Unable to load repositories.')
    })
    expect(screen.queryByText('Building repository graph')).not.toBeInTheDocument()
    expect(screen.queryByText('Loading repositories')).not.toBeInTheDocument()
    expect(screen.queryByTestId('graph-visualization')).not.toBeInTheDocument()
  })
})

describe('filterGraphData regression', () => {
  it('keeps every edge for a complete graph with default filters', () => {
    const result = filterGraphData(mockGraph)
    expect(result.nodes).toHaveLength(4)
    expect(result.edges).toHaveLength(3)
  })

  it('drops edges with dangling endpoints (source or target missing)', () => {
    const dangling: GraphEdge = {
      id: 'e-dangling',
      source: 'file\u001fsrc/missing.py',
      target: NODE_FN_HELPER,
      type: 'imports',
      resolved: true,
    }
    const data: GraphData = {
      ...mockGraph,
      edges: [...mockGraph.edges, dangling],
    }
    const result = filterGraphData(data)
    // The dangling edge's source node does not exist, so it must be dropped.
    expect(result.edges).toHaveLength(3)
    expect(result.edges.find((e) => e.id === 'e-dangling')).toBeUndefined()
  })

  it('drops edges whose target is dangling', () => {
    const danglingTarget: GraphEdge = {
      id: 'e-dangling-target',
      source: NODE_FN_MAIN,
      target: 'class\u001fsrc/ghost.py\u001fGhost\u001f1',
      type: 'calls',
      resolved: true,
    }
    const data: GraphData = {
      ...mockGraph,
      edges: [...mockGraph.edges, danglingTarget],
    }
    const result = filterGraphData(data)
    expect(result.edges).toHaveLength(3)
    expect(result.edges.find((e) => e.id === 'e-dangling-target')).toBeUndefined()
  })

  it('preserves parallel edges between the same node pair', () => {
    const parallel: GraphEdge = {
      id: 'e-parallel',
      source: NODE_FN_MAIN,
      target: NODE_FN_HELPER,
      type: 'imports',
      resolved: true,
    }
    const data: GraphData = {
      ...mockGraph,
      edges: [...mockGraph.edges, parallel],
    }
    const result = filterGraphData(data)
    // Both the calls edge (e3) and the parallel imports edge survive.
    expect(result.edges).toHaveLength(4)
    expect(result.edges.filter((e) => e.source === NODE_FN_MAIN && e.target === NODE_FN_HELPER)).toHaveLength(2)
  })

  it('applies the resolved-only filter and drops unresolved edges', () => {
    const unresolved: GraphEdge = {
      id: 'e-unresolved',
      source: NODE_FN_MAIN,
      target: NODE_FN_HELPER,
      type: 'calls',
      resolved: false,
    }
    const data: GraphData = {
      ...mockGraph,
      edges: [...mockGraph.edges, unresolved],
    }
    const all = filterGraphData(data)
    expect(all.edges).toHaveLength(4)

    const resolvedOnly = filterGraphData(data, { filterUnresolved: true })
    expect(resolvedOnly.edges).toHaveLength(3)
    expect(resolvedOnly.edges.find((e) => e.id === 'e-unresolved')).toBeUndefined()
  })

  it('filters by node type and prunes edges touching excluded types', () => {
    const onlyFiles = filterGraphData(mockGraph, { selectedTypes: new Set(['file']) })
    expect(onlyFiles.nodes).toHaveLength(2)
    // All edges touch a function node, so all are pruned.
    expect(onlyFiles.edges).toHaveLength(0)
  })

  it('returns all nodes when the type filter set is empty', () => {
    const result = filterGraphData(mockGraph, { selectedTypes: new Set() })
    expect(result.nodes).toHaveLength(4)
    expect(result.edges).toHaveLength(3)
  })

  it('search keeps matching nodes plus adjacent edges', () => {
    const result = filterGraphData(mockGraph, { searchQuery: 'helper' })
    // helper matches directly; main is kept because it calls helper.
    expect(result.nodes.length).toBeGreaterThanOrEqual(2)
    expect(result.edges.length).toBeGreaterThanOrEqual(2)
    expect(result.edges.some((e) => e.source === NODE_FN_MAIN && e.target === NODE_FN_HELPER)).toBe(true)
  })

  it('search with a non-matching term yields empty graph', () => {
    const result = filterGraphData(mockGraph, { searchQuery: 'nonexistent' })
    expect(result.nodes).toHaveLength(0)
    expect(result.edges).toHaveLength(0)
  })

  it('uses the backend Unicode node-ID separator consistently', () => {
    // Node IDs built with the real \u001f separator must match edges.
    expect(NODE_FILE_MAIN).toContain('\u001f')
    expect(NODE_FILE_MAIN).not.toContain('\\\\u001f')
    const result = filterGraphData(mockGraph)
    expect(result.edges).toHaveLength(3)
  })
})
