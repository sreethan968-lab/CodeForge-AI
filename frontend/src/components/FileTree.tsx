import { useState } from 'react'
import {
  ChevronRight,
  ChevronDown,
  Folder,
  FolderOpen,
  FileCode,
  FileText,
} from 'lucide-react'

import type { FileTreeNode } from '../services/fileTree.ts'
import type { RepositoryFile } from '../services/repositoryApi.ts'

interface FileTreeProps {
  nodes: FileTreeNode[]
  selectedPath: string | null
  onSelect: (file: RepositoryFile) => void
  expandAll?: boolean
}

interface TreeNodeProps {
  node: FileTreeNode
  depth: number
  selectedPath: string | null
  onSelect: (file: RepositoryFile) => void
  expandAll: boolean
}

function TreeNode({
  node,
  depth,
  selectedPath,
  onSelect,
  expandAll,
}: TreeNodeProps) {
  const [expanded, setExpanded] = useState(false)

  const isFolder = node.type === 'folder'
  const isOpen = expandAll || expanded
  const selected = selectedPath === node.path

  if (isFolder) {
    return (
      <div>
        <button
          type="button"
          className="tree-row tree-folder"
          style={{ paddingLeft: 10 + depth * 16 }}
          onClick={() => setExpanded(previous => !previous)}
          aria-expanded={isOpen}
          disabled={expandAll}
          title={node.path}
        >
          {isOpen
            ? <ChevronDown size={14} />
            : <ChevronRight size={14} />}

          {isOpen
            ? <FolderOpen size={16} />
            : <Folder size={16} />}

          <span>{node.name}</span>
        </button>

        {isOpen && node.children.map(child => (
          <TreeNode
            key={child.path}
            node={child}
            depth={depth + 1}
            selectedPath={selectedPath}
            onSelect={onSelect}
            expandAll={expandAll}
          />
        ))}
      </div>
    )
  }

  const file = node.file

  if (!file) return null

  return (
    <button
      type="button"
      className={`tree-row tree-file ${selected ? 'selected' : ''}`}
      style={{ paddingLeft: 26 + depth * 16 }}
      onClick={() => onSelect(file)}
      aria-current={selected ? 'true' : undefined}
      title={node.path}
    >
      {file.language === 'Unknown'
        ? <FileText size={15} />
        : <FileCode size={15} />}

      <span>{node.name}</span>

      {!file.is_readable && (
        <small className="tree-restricted">
          No preview
        </small>
      )}
    </button>
  )
}

export function FileTree({
  nodes,
  selectedPath,
  onSelect,
  expandAll = false,
}: FileTreeProps) {
  if (nodes.length === 0) {
    return (
      <div className="tree-empty">
        No matching files.
      </div>
    )
  }

  return (
    <div className="file-tree" aria-label="Repository files">
      {nodes.map(node => (
        <TreeNode
          key={node.path}
          node={node}
          depth={0}
          selectedPath={selectedPath}
          onSelect={onSelect}
          expandAll={expandAll}
        />
      ))}
    </div>
  )
}
