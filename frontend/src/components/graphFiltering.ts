import type { GraphData, GraphEdge, GraphNode } from '../types.ts'

export interface GraphFilterOptions {
  searchQuery?: string
  selectedTypes?: Set<string>
  nodeTypes?: Set<string>
  filterUnresolved?: boolean
}

export interface FilteredGraph {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

/**
 * Filter a graph by node types, unresolved-edge flag, and a free-text
 * search that matches node labels and keeps adjacent edges.
 *
 * Edges are retained only when both endpoints survive the node filter and
 * the unresolved filter. Edges with dangling endpoints (source or target
 * not present in the retained node set) are dropped. Parallel edges
 * (multiple edges between the same pair of nodes) are preserved.
 */
export function filterGraphData(
  data: GraphData,
  options: GraphFilterOptions = {},
): FilteredGraph {
  const {
    searchQuery = '',
    selectedTypes,
    nodeTypes,
    filterUnresolved = false,
  } = options

  const typeFilter =
    selectedTypes && selectedTypes.size > 0 ? selectedTypes : nodeTypes

  // If no type set is available at all, keep every node.
  const activeTypeFilter = typeFilter && typeFilter.size > 0 ? typeFilter : null

  const filteredNodes = activeTypeFilter
    ? data.nodes.filter((n) => activeTypeFilter.has(n.type))
    : [...data.nodes]

  const filteredNodeIds = new Set(filteredNodes.map((n) => n.id))

  let filteredEdges = data.edges.filter(
    (e) => filteredNodeIds.has(e.source) && filteredNodeIds.has(e.target),
  )

  if (filterUnresolved) {
    filteredEdges = filteredEdges.filter((e) => e.resolved)
  }

  const query = searchQuery.trim()
  if (query.length > 0) {
    const q = query.toLowerCase()
    const matchingNodeIds = new Set(
      filteredNodes
        .filter((n) => n.label.toLowerCase().includes(q))
        .map((n) => n.id),
    )
    const keepIds = new Set<string>()
    matchingNodeIds.forEach((id) => keepIds.add(id))
    filteredEdges.forEach((e) => {
      if (matchingNodeIds.has(e.source)) keepIds.add(e.target)
      if (matchingNodeIds.has(e.target)) keepIds.add(e.source)
    })
    const keptNodes = filteredNodes.filter((n) => keepIds.has(n.id))
    const keptEdges = filteredEdges.filter(
      (e) => keepIds.has(e.source) && keepIds.has(e.target),
    )
    return { nodes: keptNodes, edges: keptEdges }
  }

  return { nodes: filteredNodes, edges: filteredEdges }
}
