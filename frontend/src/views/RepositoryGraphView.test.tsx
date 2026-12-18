import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'

import { RepositoryGraphView } from '../views/RepositoryGraphView'
import { getRepositoryGraph } from '../services/repositoryApi'
import type { GraphData } from '../types'

vi.mock('../services/repositoryApi', () => ({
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

const mockGraph: GraphData = {
  repository_id: 'b'.repeat(32),
  object_id: 'a'.repeat(40),
  nodes: [
    { id: 'file\\u001fsrc/main.py', label: 'main.py', type: 'file', path: 'src/main.py', start_line: null, end_line: null, signature: null, cluster: 'src/main.py', resolved: true, object_id: 'a'.repeat(40) },
    { id: 'function\\u001fsrc/main.py\\u001fmain\\u001f3', label: 'main', type: 'function', path: 'src/main.py', start_line: 3, end_line: 4, signature: 'def main():', cluster: 'src/main.py', resolved: true, object_id: 'a'.repeat(40) },
    { id: 'function\\u001fsrc/utils.py\\u001fhelper\\u001f1', label: 'helper', type: 'function', path: 'src/utils.py', start_line: 1, end_line: 2, signature: 'def helper():', cluster: 'src/utils.py', resolved: true, object_id: 'b'.repeat(40) },
  ],
  edges: [
    { id: 'e1', source: 'file\\u001fsrc/main.py', target: 'function\\u001fsrc/main.py\\u001fmain\\u001f3', type: 'contains', resolved: true },
    { id: 'e2', source: 'file\\u001fsrc/utils.py', target: 'function\\u001fsrc/utils.py\\u001fhelper\\u001f1', type: 'contains', resolved: true },
    { id: 'e3', source: 'function\\u001fsrc/main.py\\u001fmain\\u001f3', target: 'function\\u001fsrc/utils.py\\u001fhelper\\u001f1', type: 'calls', resolved: true },
  ],
  stats: {
    node_count: 3,
    edge_count: 3,
    file_count: 2,
    symbol_count: 2,
    resolved_edge_count: 3,
    unresolved_edge_count: 0,
    build_ms: 50,
  },
}

describe('RepositoryGraphView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders the repository selector and graph header', async () => {
    vi.mocked(getRepositoryGraph).mockResolvedValue(mockGraph)

    // Mock the repositories list fetch
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [
        { id: 'b'.repeat(32), name: 'sample', owner: 'developer', url: 'u', branch: 'main', total_files: 2, languages: {}, status: 'indexed', head_commit: null },
      ],
    }) as unknown as typeof fetch

    render(<RepositoryGraphView />)

    expect(screen.getByText('Repository Intelligence Map')).toBeInTheDocument()
    expect(screen.getByLabelText('Repository')).toBeInTheDocument()
  })

  it('loads and displays graph statistics after loading', async () => {
    vi.mocked(getRepositoryGraph).mockResolvedValue(mockGraph)

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [
        { id: 'b'.repeat(32), name: 'sample', owner: 'developer', url: 'u', branch: 'main', total_files: 2, languages: {}, status: 'indexed', head_commit: null },
      ],
    }) as unknown as typeof fetch

    render(<RepositoryGraphView />)

    await waitFor(() => {
      expect(screen.getByTestId('graph-visualization')).toHaveTextContent('3 nodes')
    })
    expect(screen.getByText(/Build:/)).toBeInTheDocument()
  })

  it('shows empty state when no repositories', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [],
    }) as unknown as typeof fetch

    render(<RepositoryGraphView />)

    await waitFor(() => {
      // The graph view should handle empty repository list gracefully
      expect(screen.getByText('Repository Intelligence Map')).toBeInTheDocument()
    })
  })

  it('shows error when graph loading fails', async () => {
    vi.mocked(getRepositoryGraph).mockRejectedValue(new Error('Graph unavailable'))

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [
        { id: 'b'.repeat(32), name: 'sample', owner: 'developer', url: 'u', branch: 'main', total_files: 2, languages: {}, status: 'indexed', head_commit: null },
      ],
    }) as unknown as typeof fetch

    render(<RepositoryGraphView />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Graph unavailable')
    })
  })
})
