import { useState } from 'react'

import { CodeViewer } from '../components/CodeViewer.tsx'
import { FileTree } from '../components/FileTree.tsx'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buildFileTree } from '../services/fileTree.ts'
import type {
  FileContent,
  RepositoryFile,
} from '../services/repositoryApi.ts'

const DEMO_REPOSITORY_ID = 'synthetic-sample-only'

const sampleSource = [
  {
    path: 'README.md',
    language: 'Markdown',
    content: `# Sample Task Board

This tiny repository is synthetic demonstration data, not a real project or user dataset.

Browse the source files to see the read-only code preview. The public sample runs entirely in the static frontend and makes no repository API calls.
`,
  },
  {
    path: 'src/tasks.py',
    language: 'Python',
    content: `from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    title: str
    completed: bool = False


def search_tasks(tasks: list[Task], query: str) -> list[Task]:
    term = query.strip().casefold()
    if not term:
        return list(tasks)
    return [task for task in tasks if term in task.title.casefold()]
`,
  },
  {
    path: 'src/summary.py',
    language: 'Python',
    content: `from collections.abc import Sequence

from .tasks import Task


def completion_summary(tasks: Sequence[Task]) -> dict[str, int]:
    completed = sum(task.completed for task in tasks)
    return {"completed": completed, "total": len(tasks)}
`,
  },
  {
    path: 'tests/test_tasks.py',
    language: 'Python',
    content: `from src.tasks import Task, search_tasks


def test_search_matches_task_titles_without_case_sensitivity():
    tasks = [Task("Write examples"), Task("Review changes")]

    assert search_tasks(tasks, "EXAMPLES") == [tasks[0]]


def test_empty_search_returns_all_tasks():
    tasks = [Task("Write examples"), Task("Review changes")]

    assert search_tasks(tasks, " ") == tasks
`,
  },
]

const demoFiles: RepositoryFile[] = sampleSource.map((source) => ({
  repository_id: DEMO_REPOSITORY_ID,
  path: source.path,
  name: source.path.split('/').pop() ?? source.path,
  extension: source.path.slice(source.path.lastIndexOf('.')),
  language: source.language,
  size_bytes: new TextEncoder().encode(source.content).length,
  object_id: `synthetic-v1:${source.path}`,
  is_binary: false,
  is_readable: true,
}))

const demoTree = buildFileTree(demoFiles)

export function DemoView() {
  const [selectedPath, setSelectedPath] = useState(demoFiles[0]?.path ?? '')
  const selectedFile = demoFiles.find((file) => file.path === selectedPath) ?? null
  const selectedSource = sampleSource.find((source) => source.path === selectedPath)
  const content: FileContent | null = selectedFile && selectedSource
    ? {
        path: selectedFile.path,
        language: selectedFile.language,
        size_bytes: selectedFile.size_bytes,
        content: selectedSource.content,
        line_count: selectedSource.content.split('\n').length
          - (selectedSource.content.endsWith('\n') ? 1 : 0),
        encoding: 'utf-8',
      }
    : null

  return (
    <div className="stack">
      <PageHeader
        title="Public demo"
        description="Browse a small, synthetic repository snapshot. This sample is bundled with the frontend and does not access backend or user repository data."
      />
      <section className="block" aria-labelledby="demo-safety-heading">
        <h2 id="demo-safety-heading">Demo safety and capabilities</h2>
        <KeyValueTable
          label="Public demo data and capability boundaries"
          rows={[
            { label: 'Sample data', value: 'Synthetic Task Board source files' },
            { label: 'Access', value: 'Static, read-only preview; no repository API calls' },
            { label: 'AI features', value: 'Unavailable; LLM_PROVIDER and EMBEDDING_PROVIDER are set to none' },
          ]}
        />
      </section>
      <div className="explorer-workspace">
        <aside className="explorer-sidebar">
          <div className="explorer-sidebar-header">
            <span>EXPLORER</span>
            <small>{demoFiles.length} files</small>
          </div>
          <div className="explorer-tree-container">
            <FileTree
              nodes={demoTree}
              selectedPath={selectedPath}
              onSelect={(file) => setSelectedPath(file.path)}
              expandAll
            />
          </div>
        </aside>
        <div className="explorer-main">
          <CodeViewer
            file={selectedFile}
            content={content}
            loading={false}
            error=""
            focusRequest={null}
          />
        </div>
      </div>
    </div>
  )
}
