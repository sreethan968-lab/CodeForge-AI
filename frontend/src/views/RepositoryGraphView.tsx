"use client"

import { useEffect, useMemo, useRef, useState } from 'react'

import { Maximize, MessageSquare, ZoomIn, ZoomOut } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { GraphErrorBoundary } from '../components/GraphErrorBoundary.tsx'
import { GraphVisualization } from '../components/GraphVisualization.tsx'
import type { GraphControlsHandle } from '../components/GraphVisualization.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { filterGraphData } from '../components/graphFiltering'
import { preferredRepository } from '../services/repositorySelection.ts'
import { getRepositoryGraph, listRepositories, queryRepositoryRAG } from '../services/repositoryApi.ts'
import type { GraphData, GraphNode, RepositoryMetadata, RAGResponse } from '../types.ts'

type RepositoryGraphViewProps = {
  onOpenRepositories?: () => void
}

export function RepositoryGraphView({ onOpenRepositories }: RepositoryGraphViewProps = {}) {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [data, setData] = useState<GraphData | null>(null)
  const [repositoriesLoaded, setRepositoriesLoaded] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [highlightedNodeIds, setHighlightedNodeIds] = useState<string[]>([])
  const [inspectedNode, setInspectedNode] = useState<GraphNode | null>(null)
  const [filterUnresolved, setFilterUnresolved] = useState(false)
  const [nodeTypes, setNodeTypes] = useState<Set<string>>(new Set())
  const [selectedTypes, setSelectedTypes] = useState<Set<string>>(new Set())
  const [perf, setPerf] = useState<{ layoutMs: number; renderMs: number }>({
    layoutMs: 0,
    renderMs: 0,
  })
  const [aiAnswer, setAiAnswer] = useState<RAGResponse | null>(null)
  const [aiLoading, setAiLoading] = useState(false)
  const [aiError, setAiError] = useState('')
  const graphControlsRef = useRef<GraphControlsHandle>(null)

  useEffect(() => {
    let active = true
    listRepositories()
      .then((items) => {
        if (!active) return
        setRepositories(items)
        setRepositoriesLoaded(true)
        const initial = preferredRepository(items)
        if (initial) {
          setRepositoryId(initial.id)
          setLoading(true)
        } else {
          setLoading(false)
        }
      })
      .catch((err) => {
        if (!active) return
        setRepositoriesLoaded(true)
        setLoading(false)
        setError(err instanceof Error ? err.message : 'Unable to load repositories.')
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!repositoryId) return
    let cancelled = false
    ;(async () => {
      try {
        const graph = await getRepositoryGraph(repositoryId)
        if (cancelled) return
        setData(graph)
        setPerf((p) => ({ ...p, layoutMs: graph.stats.build_ms }))
        const types = new Set(graph.nodes.map((n) => n.type))
        setNodeTypes(types)
        setSelectedTypes(types)
        setError('')
      } catch (err) {
        if (cancelled) return
        setError(err instanceof Error ? err.message : 'Unable to load repository graph.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => { cancelled = true }
  }, [repositoryId])

  const handleNodeInspect = (node: GraphNode | null) => {
    setInspectedNode(node)
  }

  const handleAskAboutNode = async () => {
    if (!inspectedNode || !repositoryId || aiLoading) return
    setAiLoading(true)
    setAiError('')
    setAiAnswer(null)
    try {
      // Build a context-rich query from the selected node and its dependencies
      const nodeContext = inspectedNode.signature || inspectedNode.label
      const prompt = `Explain the ${inspectedNode.type} "${inspectedNode.label}" in ${inspectedNode.path ?? 'the repository'} (lines ${inspectedNode.start_line ?? '?'}-${inspectedNode.end_line ?? '?'}).${nodeContext ? `\n\nSignature/context: ${nodeContext}` : ''}\n\nUse the repository evidence to explain what this symbol does and its relationships. Cite [path:line] for every concrete claim. If the evidence is insufficient, say so.`
      const response = await queryRepositoryRAG(repositoryId, prompt)
      setAiAnswer(response)
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'Unable to query the assistant.')
    } finally {
      setAiLoading(false)
    }
  }

  const view = useMemo(
    () =>
      data
        ? filterGraphData(data, {
            searchQuery,
            selectedTypes,
            nodeTypes,
            filterUnresolved,
          })
        : null,
    [data, searchQuery, selectedTypes, nodeTypes, filterUnresolved],
  )

  return (
    <div className="stack stack-fill">
      <PageHeader
        title="Repository Intelligence Map"
        description={
          'Interactive dependency graph. Nodes: files, functions, classes, methods, imports. ' +
          'Edges: contains, imports, calls, tests.'
        }
      />

      <div className="toolbar">
        <label className="field">
          <span>Repository</span>
          <select
            className="input"
            value={repositoryId}
            onChange={(event) => {
              const nextId = event.target.value
              if (nextId === repositoryId) return
              setRepositoryId(nextId)
              setLoading(true)
              setData(null)
              setError('')
              setInspectedNode(null)
              setAiAnswer(null)
              setAiError('')
            }}
            disabled={loading}
          >
            {repositories.map((repo) => (
              <option key={repo.id} value={repo.id}>
                {repo.owner}/{repo.name}
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          <span>Search</span>
          <input
            id="graph-search"
            className="input"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Find a symbol, file, or import…"
          />
        </label>

        {nodeTypes.size > 0 && (
          <label className="field">
            <span>Node types</span>
            <select
              className="input"
              multiple
              size={Math.min(nodeTypes.size, 4)}
              value={Array.from(selectedTypes)}
              onChange={(event) => {
                const values = new Set(
                  Array.from(event.target.selectedOptions, (o) => o.value)
                )
                setSelectedTypes(values)
              }}
            >
              {Array.from(nodeTypes).map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </label>
        )}

        <button
          className="button"
          type="button"
          onClick={() => setFilterUnresolved(!filterUnresolved)}
        >
          {filterUnresolved ? 'Show all edges' : 'Resolved edges only'}
        </button>

        <button
          className="button"
          type="button"
          onClick={() => setHighlightedNodeIds([])}
        >
          Highlight answer sources
        </button>
      </div>

      {error ? (
        <div className="surface">
          <div className="repo-error" role="alert">{error}</div>
        </div>
      ) : !repositoriesLoaded ? (
        <div className="surface">
          <EmptyState
            title="Loading repositories"
            description="Checking the workspace for imported repositories…"
          />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState
            title="No repositories imported yet"
            description="Import a public GitHub repository to build its intelligence map."
            action={
              onOpenRepositories ? (
                <button className="button" type="button" onClick={onOpenRepositories}>
                  Open Repositories
                </button>
              ) : undefined
            }
          />
        </div>
      ) : loading || !data ? (
        <div className="surface">
          <EmptyState
            title="Building repository graph"
            description="Parsing files, symbols, imports, and call relationships…"
          />
        </div>
      ) : !view ? (
        <div className="surface">
          <EmptyState
            title="No matching nodes"
            description="Adjust search or filters to see more of the repository graph."
          />
        </div>
      ) : (
        <div className="stack stack-fill">
          <div className="graph-surface surface stack-fill relative">
            <GraphErrorBoundary>
              <GraphVisualization
                ref={graphControlsRef}
                nodes={view.nodes}
                edges={view.edges}
                highlightedNodeIds={highlightedNodeIds}
                onNodeInspect={handleNodeInspect}
                onMetrics={(metrics) => setPerf(metrics)}
              />
            </GraphErrorBoundary>
            <div className="graph-overlay">
              <div className="graph-perf">
                <span>Build: {data.stats.build_ms.toFixed(1)} ms{data.cache_source === 'cache' ? ' (cached)' : ''}</span>
                <span>· Layout: {perf.layoutMs.toFixed(1)} ms</span>
                <span>· Render: {perf.renderMs.toFixed(1)} ms</span>
                <span>· {view.nodes.length} nodes</span>
                <span>· {view.edges.length} edges</span>
                <span>· {data.stats.resolved_edge_count} resolved</span>
<span>· {data.stats.unresolved_edge_count} unresolved</span>
              </div>
              <div className="graph-controls" role="group" aria-label="Graph navigation">
                <button
                  className="graph-button"
                  type="button"
                  title="Zoom in"
                  aria-label="Zoom in"
                  onClick={() => graphControlsRef.current?.zoomIn()}
                >
                  <ZoomIn size={16} />
                </button>
                <button
                  className="graph-button"
                  type="button"
                  title="Zoom out"
                  aria-label="Zoom out"
                  onClick={() => graphControlsRef.current?.zoomOut()}
                >
                  <ZoomOut size={16} />
                </button>
                <button
                  className="graph-button"
                  type="button"
                  title="Fit graph to screen"
                  aria-label="Fit graph to screen"
                  onClick={() => graphControlsRef.current?.fit()}
                >
                  <Maximize size={16} />
                </button>
              </div>
            </div>
          </div>

          {inspectedNode && (
            <div className="graph-inspector surface">
              <div className="inspector-header">
                <span className="inspector-title">{inspectedNode.label}</span>
                <span className={`inspector-type inspector-type-${inspectedNode.type}`}>
                  {inspectedNode.type}
                </span>
                {!inspectedNode.resolved && (
                  <span className="inspector-badge unresolved">unresolved</span>
                )}
              </div>
              <div className="inspector-body">
                {inspectedNode.path && (
                  <div className="inspector-row">
                    <span className="inspector-label">File</span>
                    <span className="inspector-value mono">{inspectedNode.path}</span>
                  </div>
                )}
                {inspectedNode.start_line && (
                  <div className="inspector-row">
                    <span className="inspector-label">Lines</span>
                    <span className="inspector-value mono">
                      {inspectedNode.start_line}-{inspectedNode.end_line}
                    </span>
                  </div>
                )}
                {inspectedNode.signature && (
                  <div className="inspector-row">
                    <span className="inspector-label">Signature</span>
                    <span className="inspector-value mono">{inspectedNode.signature}</span>
                  </div>
                )}
                {inspectedNode.object_id && (
                  <div className="inspector-row">
                    <span className="inspector-label">Revision</span>
                    <span className="inspector-value mono">{inspectedNode.object_id.slice(0, 12)}</span>
                  </div>
                )}
                <button
                  className="button inspector-ai-button"
                  type="button"
                  onClick={handleAskAboutNode}
                  disabled={aiLoading}
                >
                  {aiLoading ? 'Querying…' : <><MessageSquare size={14} /> Ask about this node</>}
                </button>
                {aiError && <div className="repo-error" role="alert">{aiError}</div>}
                {aiAnswer && (
                  <div className="inspector-ai-answer">
                    <div className="inspector-ai-meta">
                      <span>{aiAnswer.provider}/{aiAnswer.model}</span>
                      <span>· {aiAnswer.retrieval_mode}</span>
                      <span>· {aiAnswer.retrieval_ms.toFixed(0)} ms retrieval</span>
                      <span>· {aiAnswer.generation_ms.toFixed(0)} ms generation</span>
                      <span>· {aiAnswer.citations.length} citations</span>
                      {aiAnswer.retry_count > 0 && <span>· {aiAnswer.retry_count} retries</span>}
                    </div>
                    <p className="inspector-ai-text">{aiAnswer.answer}</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
