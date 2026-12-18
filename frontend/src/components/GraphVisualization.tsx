"use client"

import { useEffect, useRef, useCallback, useState } from 'react'

import Graph from 'graphology'
import ForceAtlas2 from 'graphology-layout-forceatlas2'
import Sigma from 'sigma'

import type { GraphData, GraphNode } from '../types.ts'

interface GraphVisualizationProps {
  nodes: GraphData['nodes']
  edges: GraphData['edges']
  highlightedNodeIds: string[]
  onNodeInspect: (node: GraphNode | null) => void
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

export function GraphVisualization({
  nodes,
  edges,
  highlightedNodeIds,
  onNodeInspect,
}: GraphVisualizationProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const sigmaRef = useRef<InstanceType<typeof Sigma> | null>(null)
  const [isLayouting, setIsLayouting] = useState(false)

  const renderGraph = useCallback(() => {
    if (!containerRef.current) return

    if (sigmaRef.current) {
      sigmaRef.current.kill()
      sigmaRef.current = null
    }

    const graph = new Graph()

    nodes.forEach((node) => {
      const color = NODE_COLORS[node.type] ?? '#94a3b8'
      const isHighlighted = highlightedNodeIds.includes(node.id)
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
      graph.addEdge(edge.source, edge.target, {
        type: edge.type,
        resolved: edge.resolved,
        size: edge.resolved ? 1 : 0.5,
        color: edge.resolved ? RESOLVED_EDGE_COLOR : UNRESOLVED_EDGE_COLOR,
      })
    })

    const sigma = new Sigma(graph, containerRef.current)

    sigmaRef.current = sigma

    sigma.on('clickNode', (event) => {
      const nodeId = event.node as string
      const graphNode = nodes.find((n) => n.id === nodeId)
      onNodeInspect(graphNode ?? null)
    })
  }, [nodes, edges, highlightedNodeIds, onNodeInspect])

  useEffect(() => {
    renderGraph()
  }, [renderGraph])

  useEffect(() => {
    if (!sigmaRef.current) return

    setIsLayouting(true)

    ForceAtlas2.assign(sigmaRef.current.getGraph(), {
      iterations: 200,
      settings: {
        linLogMode: true,
        strongGravityMode: true,
        gravity: 1.5,
        slowDown: 10,
      },
    })

    sigmaRef.current.refresh()

    setIsLayouting(false)
  }, [nodes, edges])

  return (
    <div
      ref={containerRef}
      className="graph-container"
      style={{ width: '100%', height: '100%', backgroundColor: '#0f172a' }}
    >
      {isLayouting && (
        <div className="graph-loading">
          <div className="graph-loading-spinner" />
          <span>Building repository graph…</span>
        </div>
      )}
    </div>
  )
}
