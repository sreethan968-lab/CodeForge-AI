import type { RepositoryFile } from './repositoryApi.ts'

export interface FileTreeNode {
  name: string
  path: string
  type: 'folder' | 'file'
  children: FileTreeNode[]
  file?: RepositoryFile
}

export function buildFileTree(
  files: RepositoryFile[]
): FileTreeNode[] {
  const roots: FileTreeNode[] = []
  const folders = new Map<string, FileTreeNode>()

  for (const file of files) {
    const parts = file.path.split('/')
    let children = roots
    let currentPath = ''

    for (let i = 0; i < parts.length; i++) {
      const name = parts[i]

      currentPath = currentPath
        ? `${currentPath}/${name}`
        : name

      const isFile = i === parts.length - 1

      if (isFile) {
        children.push({
          name,
          path: currentPath,
          type: 'file',
          children: [],
          file,
        })
      } else {
        let folder = folders.get(currentPath)

        if (!folder) {
          folder = {
            name,
            path: currentPath,
            type: 'folder',
            children: [],
          }

          folders.set(currentPath, folder)
          children.push(folder)
        }

        children = folder.children
      }
    }
  }

  function sortNodes(nodes: FileTreeNode[]) {
    nodes.sort((a, b) => {
      if (a.type !== b.type) {
        return a.type === 'folder' ? -1 : 1
      }

      return a.name.localeCompare(b.name)
    })

    for (const node of nodes) {
      sortNodes(node.children)
    }
  }

  sortNodes(roots)

  return roots
}
