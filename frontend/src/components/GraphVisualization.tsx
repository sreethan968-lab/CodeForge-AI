"use client"

import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
  type ForwardedRef,
} from 'react'

import Graph from 'graphology'
import ForceAtlas2 from 'graphology-layout-forceatlas2'
import Sigma from 'sigma'

import type { GraphData, GraphNode } from '../types.ts'

export interface GraphVisualizationProps {
  nodes: GraphData['nodes']
  edges: GraphData['edges']
  highlightedNodeIds: string[]
  onNodeInspect: (node: GraphNode | null) => void
  onMetrics?: (metrics: { layoutMs: number; renderMs: number }) => void
}

const NODE_COLORS: Record<string, string> = {
  file: '#818cf8',
  function: '#a855f7',
  class: '#ec4899',
  method: '#c084fc',
  import: '#94a3b8',
}

const UNRESOLVED_EDGE_COLOR = '#ef4444'
const RESOLVED_EDGE_COLOR = '#475569'

export interface GraphControlsHandle {
  zoomIn: () => void
  zoomOut: () => void
  fit: () => void
}

export const GraphVisualization = forwardRef<GraphControlsHandle, GraphVisualizationProps>(
function GraphVisualization(
  {
    nodes,
    edges,
    highlightedNodeIds,
    onNodeInspect,
    onMetrics,
  }: GraphVisualizationProps,
  ref: ForwardedRef<GraphControlsHandle>,
) {
  const containerRef = useRef<HTMLDivElement>(null)
  const sigmaRef = useRef<InstanceType<typeof Sigma> | null>(null)
  const highlightedRef = useRef(highlightedNodeIds)
  const onNodeInspectRef = useRef(onNodeInspect)
  const onMetricsRef = useRef(onMetrics)
  const renderMsRef = useRef(0)
  const layoutMsRef = useRef(0)
  const [isLayouting, setIsLayouting] = useState(false)

  useEffect(() => {
    highlightedRef.current = highlightedNodeIds
  }, [highlightedNodeIds])

  useEffect(() => {
    onNodeInspectRef.current = onNodeInspect
  }, [onNodeInspect])

  useEffect(() => {
    onMetricsRef.current = onMetrics
  }, [onMetrics])

  const renderGraph = useCallback(() => {
    const container = containerRef.current
    if (!container || container.clientWidth === 0 || container.clientHeight === 0) {
      return
    }

    if (sigmaRef.current) {
      sigmaRef.current.kill()
      sigmaRef.current = null
    }

    const graph = new Graph()
    const seenEdges = new Set<string>()

    nodes.forEach((node) => {
      const color = NODE_COLORS[node.type] ?? '#94a3b8'
      const isHighlighted = highlightedRef.current.includes(node.id)
      graph.addNode(node.id, {
        label: node.label,
        type: node.type,
        path: node.path,
        start_line: node.start_line,
        end_line: node.end_line,
        signature: node.signature,
        cluster: node.cluster,
        resolved: node.resolved,
        size: isHighlighted ? 12 : node.type === 'file' ? 10 : 7,
        color: isHighlighted ? '#fbbf24' : color,
        x: Math.random() * 400 - 200,
        y: Math.random() * 400 - 200,
      })
    })

    edges.forEach((edge) => {
      if (!graph.hasNode(edge.source) || !graph.hasNode(edge.target)) return
      const key = `${edge.source}\u0000${edge.target}\u0000${edge.type}\u0000${edge.resolved}`
      if (seenEdges.has(key)) return
      seenEdges.add(key)
      graph.addEdge(edge.source, edge.target, {
        type: edge.type,
        resolved: edge.resolved,
        size: edge.resolved ? 1 : 0.5,
        color: edge.resolved ? RESOLVED_EDGE_COLOR : UNRESOLVED_EDGE_COLOR,
      })
    })

    const renderStarted = performance.now()
    const sigma = new Sigma(graph, container)
    sigmaRef.current = sigma
    sigma.on('clickNode', (event) => {
      const nodeId = event.node as string
      const graphNode = nodes.find((n) => n.id === nodeId)
      onNodeInspectRef.current(graphNode ?? null)
    })
    sigma.refresh()
    renderMsRef.current = performance.now() - renderStarted
    onMetricsRef.current?.({
      layoutMs: layoutMsRef.current,
      renderMs: renderMsRef.current,
    })
  }, [nodes, edges])

  useEffect(() => {
    renderGraph()
  }, [renderGraph])

  useEffect(() => {
    if (!sigmaRef.current) return

    const layoutStarted = performance.now()
    setIsLayouting(true)
    ForceAtlas2.assign(sigmaRef.current.getGraph(), {
      iterations: 120,
      settings: {
        linLogMode: true,
        strongGravityMode: true,
        gravity: 1.5,
        slowDown: 10,
      },
    })
    sigmaRef.current.refresh()
    layoutMsRef.current = performance.now() - layoutStarted
    setIsLayouting(false)
    onMetricsRef.current?.({
      layoutMs: layoutMsRef.current,
      renderMs: renderMsRef.current,
    })
  }, [nodes, edges])

  useEffect(() => {
    const sigma = sigmaRef.current
    if (!sigma) return
    sigma.getGraph().forEachNode((node, attributes) => {
      const highlighted = highlightedNodeIds.includes(node)
      sigma.getGraph().setNodeAttribute(
        node,
        'size',
        highlighted ? 12 : attributes.type === 'file' ? 10 : 7,
      )
      sigma.getGraph().setNodeAttribute(
        node,
        'color',
        highlighted ? '#fbbf24' : NODE_COLORS[attributes.type] ?? '#94a3b8',
      )
    })
    sigma.refresh()
  }, [highlightedNodeIds])

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const observer = new ResizeObserver(() => {
      if (
        container.clientWidth > 0 &&
        container.clientHeight > 0 &&
        !sigmaRef.current
      ) {
        renderGraph()
      }
    })
    observer.observe(container)
    return () => observer.disconnect()
  }, [renderGraph])

  useEffect(() => {
    return () => {
      sigmaRef.current?.kill()
      sigmaRef.current = null
    }
  }, [])

  const zoomBy = useCallback((factor: number) => {
    const camera = sigmaRef.current?.getCamera()
    if (!camera) return
    const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 250
    if (factor >= 1) {
      void camera.zoomIn({ factor, duration })
    } else {
      void camera.zoomOut({ factor: Math.abs(factor), duration })
    }
  }, [])

  const fitGraph = useCallback(() => {
    const camera = sigmaRef.current?.getCamera()
    if (!camera) return
    const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 250
    void camera.reset({ duration })
  }, [])

  useImperativeHandle(
    ref,
    () => ({
      zoomIn: () => zoomBy(1.5),
      zoomOut: () => zoomBy(0.75),
      fit: fitGraph,
    }),
    [zoomBy, fitGraph],
  )

  return (
    <div
      ref={containerRef}
      className="graph-container"
      style={{
        width: '100%',
        height: '100%',
        backgroundColor: 'var(--graph-background, #0f172a)',
      }}
    >
      {isLayouting && (
        <div className="graph-loading" role="status" aria-live="polite">
          <div className="graph-loading-spinner" />
          <span>Building repository graph…</span>
        </div>
      )}
    </div>
  )
})
