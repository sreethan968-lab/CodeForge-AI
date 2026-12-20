import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowLeft,
  Braces,
  GitBranch,
  LoaderCircle,
  RefreshCw,
  Search,
} from 'lucide-react'

import { FileTree } from './FileTree.tsx'
import { buildFileTree } from '../services/fileTree.ts'

const CodeViewer = lazy(() =>
  import('./CodeViewer.tsx').then((module) => ({ default: module.CodeViewer })),
)

import {
  getRepositoryFileStructure,
  indexRepositoryFileStructure,
  listRepositoryFiles,
  getRepositoryFileContent,
  getRepositoryRevisionStatus,
  refreshRepository,
} from '../services/repositoryApi.ts'

import type {
  CodeSymbol,
  FileStructure,
  RepositoryMetadata,
  RepositoryFile,
  FileContent,
  RepositoryRevisionStatus,
  RepositoryRefreshSummary,
} from '../services/repositoryApi.ts'

interface CodeExplorerProps {
  repository: RepositoryMetadata
  onRepositoryRefreshed: () => Promise<void>
  onBack: () => void
}

export function CodeExplorer({
  repository,
  onRepositoryRefreshed,
  onBack,
}: CodeExplorerProps) {
  return (
    <CodeExplorerSession
      key={repository.id}
      repository={repository}
      onRepositoryRefreshed={onRepositoryRefreshed}
      onBack={onBack}
    />
  )
}

function CodeExplorerSession({
  repository,
  onRepositoryRefreshed,
  onBack,
}: CodeExplorerProps) {
  const [files, setFiles] = useState<RepositoryFile[]>([])
  const [selectedFile, setSelectedFile] =
    useState<RepositoryFile | null>(null)

  const [content, setContent] =
    useState<FileContent | null>(null)

  const [structure, setStructure] =
    useState<FileStructure | null>(null)
  const [structureRequest, setStructureRequest] =
    useState<{ line: number; nonce: number } | null>(null)
  const activeSelection = useRef<{
    repositoryId: string
    path: string | null
  }>({ repositoryId: repository.id, path: null })

  const [search, setSearch] = useState('')
  const [language, setLanguage] = useState('All')

  const [loadingFiles, setLoadingFiles] = useState(true)
  const [loadingContent, setLoadingContent] = useState(false)
  const [loadingStructure, setLoadingStructure] = useState(false)
  const [indexingStructure, setIndexingStructure] = useState(false)
  const [revisionStatus, setRevisionStatus] =
    useState<RepositoryRevisionStatus | null>(null)
  const [checkingRevision, setCheckingRevision] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [refreshMessage, setRefreshMessage] = useState('')
  const [refreshError, setRefreshError] = useState('')

  const [filesError, setFilesError] = useState('')
  const [contentError, setContentError] = useState('')
  const [structureError, setStructureError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    listRepositoryFiles(repository.id, controller.signal)
      .then(data => {
        if (!controller.signal.aborted) {
          setFiles(data)
        }
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setFilesError(
            err instanceof Error
              ? err.message
              : 'Unable to load files.'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingFiles(false)
        }
      })

    return () => controller.abort()
  }, [repository.id])

  useEffect(() => {
    const controller = new AbortController()
    getRepositoryRevisionStatus(repository.id, controller.signal)
      .then(status => {
        if (!controller.signal.aborted) setRevisionStatus(status)
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setRefreshError(
            err instanceof Error
              ? err.message
              : 'Unable to check repository revision.'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setCheckingRevision(false)
      })
    return () => controller.abort()
  }, [repository.id])

  useEffect(() => {
    const controller = new AbortController()

    if (!selectedFile) {
      return () => controller.abort()
    }

    getRepositoryFileStructure(
      repository.id,
      selectedFile.path,
      controller.signal
    )
      .then(data => {
        if (!controller.signal.aborted) {
          setStructure(data)
        }
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setStructureError(
            err instanceof Error
              ? err.message
              : 'Unable to load code structure.'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingStructure(false)
        }
      })

    return () => controller.abort()
  }, [repository.id, selectedFile])

  useEffect(() => {
    const controller = new AbortController()

    if (!selectedFile || !selectedFile.is_readable) {
      return
    }

    getRepositoryFileContent(
      repository.id,
      selectedFile.path,
      controller.signal
    )
      .then(data => {
        if (!controller.signal.aborted) {
          setContent(data)
        }
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setContentError(
            err instanceof Error
              ? err.message
              : 'Unable to retrieve source code.'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingContent(false)
        }
      })

    return () => controller.abort()
  }, [repository.id, selectedFile])

  const languages = useMemo(() => {
    return [...new Set(files.map(file => file.language))]
      .sort()
  }, [files])

  const filteredFiles = useMemo(() => {
    const query = search.trim().toLowerCase()

    return files.filter(file => {
      const matchesSearch =
        !query || file.path.toLowerCase().includes(query)

      const matchesLanguage =
        language === 'All' || file.language === language

      return matchesSearch && matchesLanguage
    })
  }, [files, search, language])

  const tree = useMemo(
    () => buildFileTree(filteredFiles),
    [filteredFiles]
  )

  function selectFile(file: RepositoryFile) {
    if (selectedFile?.path === file.path) return

    activeSelection.current = {
      repositoryId: repository.id,
      path: file.path,
    }
    setContent(null)
    setContentError('')
    setStructure(null)
    setStructureError('')
    setStructureRequest(null)
    setLoadingContent(file.is_readable)
    setLoadingStructure(true)
    setSelectedFile(file)
  }

  async function indexStructure() {
    if (!selectedFile) return

    const indexedPath = selectedFile.path
    const indexedRepositoryId = repository.id
    setIndexingStructure(true)
    setStructureError('')

    try {
      const result = await indexRepositoryFileStructure(
        repository.id,
        indexedPath
      )
      if (
        activeSelection.current.repositoryId === indexedRepositoryId &&
        activeSelection.current.path === indexedPath
      ) {
        setStructure(result)
      }

    } catch (err) {
      if (
        activeSelection.current.repositoryId === indexedRepositoryId &&
        activeSelection.current.path === indexedPath
      ) {
        setStructureError(
          err instanceof Error
            ? err.message
            : 'Unable to index code structure.'
        )
      }
    } finally {
      setIndexingStructure(false)
    }
  }

  async function checkForUpdates() {
    setCheckingRevision(true)
    setRefreshError('')
    setRefreshMessage('')
    try {
      const status = await getRepositoryRevisionStatus(repository.id)
      setRevisionStatus(status)
      setRefreshMessage(
        status.update_available
          ? `Update available: ${status.latest_commit?.slice(0, 12) ?? 'unknown'} (indexed ${status.indexed_commit?.slice(0, 12) ?? 'unknown'}).`
          : `Repository is current at ${status.indexed_commit?.slice(0, 12) ?? 'unknown'}.`
      )
    } catch (err) {
      setRefreshError(
        err instanceof Error
          ? err.message
          : 'Unable to check repository revision.'
      )
    } finally {
      setCheckingRevision(false)
    }
  }

  async function refreshSnapshot() {
    if (refreshing) return
    const confirmed = window.confirm(
      `Refresh ${repository.owner}/${repository.name} from GitHub? This updates the read-only indexed snapshot.`
    )
    if (!confirmed) return

    setRefreshing(true)
    setRefreshError('')
    setRefreshMessage('')
    try {
      const summary: RepositoryRefreshSummary =
        await refreshRepository(repository.id)
      const updatedFiles = await listRepositoryFiles(repository.id)
      await onRepositoryRefreshed()
      setFiles(updatedFiles)
      const selectedPath = selectedFile?.path
      const nextSelectedFile = selectedPath
        ? updatedFiles.find(file => file.path === selectedPath) ?? null
        : null
      setContent(null)
      setContentError('')
      setStructure(null)
      setStructureError('')
      setStructureRequest(null)
      setLoadingContent(Boolean(nextSelectedFile?.is_readable))
      setLoadingStructure(Boolean(nextSelectedFile))
      setSelectedFile(nextSelectedFile)
      setRefreshMessage(
        summary.changed_files || summary.deleted_files
          ? `Refreshed ${summary.current_commit.slice(0, 12)}: ${summary.changed_files} changed, ${summary.deleted_files} deleted, ${summary.unchanged_files} unchanged. Embeddings: ${summary.embedding_status}.`
          : `Already current at ${summary.current_commit.slice(0, 12)}.`
      )
      if (summary.warnings.length) {
        setRefreshError(summary.warnings.join(' '))
      }
      setRevisionStatus({
        repository_id: repository.id,
        branch: repository.branch,
        indexed_commit: summary.current_commit,
        latest_commit: summary.current_commit,
        update_available: false,
      })
    } catch (err) {
      setRefreshError(
        err instanceof Error
          ? err.message
          : 'Repository refresh failed.'
      )
    } finally {
      setRefreshing(false)
    }
  }

  function navigateToSymbol(symbol: CodeSymbol) {
    setStructureRequest(previous => ({
      line: symbol.start_line,
      nonce: (previous?.nonce ?? 0) + 1,
    }))
  }

  return (
    <div className="stack">
      <div className="explorer-header">
        <button
          type="button"
          className="explorer-back"
          onClick={onBack}
        >
          <ArrowLeft size={16} />
          Repositories
        </button>

        <div className="explorer-identity">
          <GitBranch size={22} />

          <div>
            <h2>{repository.name}</h2>
            <p>
              {repository.owner} / {repository.branch}
            </p>
          </div>
        </div>

        <span className="explorer-access">
          Read-only · {revisionStatus?.indexed_commit
            ? revisionStatus.indexed_commit.slice(0, 12)
            : 'commit unknown'}
        </span>
        <button
          type="button"
          className="button refresh-repository-button"
          onClick={revisionStatus?.update_available
            ? refreshSnapshot
            : checkForUpdates}
          disabled={checkingRevision || refreshing}
        >
          {checkingRevision || refreshing
            ? <LoaderCircle size={14} className="repo-spinner" />
            : <RefreshCw size={14} />}
          {refreshing
            ? 'Refreshing...'
            : checkingRevision
              ? 'Checking...'
              : revisionStatus?.update_available
                ? 'Refresh repository'
                : 'Check for updates'}
        </button>
      </div>
      {(refreshError || refreshMessage) && (
        <div
          className={refreshError ? 'repo-error' : 'repo-success'}
          role={refreshError ? 'alert' : 'status'}
        >
          {refreshError || refreshMessage}
        </div>
      )}

      <div className="explorer-workspace">
        <aside className="explorer-sidebar">
          <div className="explorer-sidebar-header">
            <span>EXPLORER</span>
            <small>{files.length} files</small>
          </div>

          <div className="explorer-filters">
            <div className="explorer-search">
              <Search size={15} />

              <input
                type="search"
                value={search}
                onChange={event =>
                  setSearch(event.target.value)
                }
                placeholder="Find files..."
                aria-label="Search repository files"
              />
            </div>

            <select
              className="explorer-language"
              value={language}
              onChange={event =>
                setLanguage(event.target.value)
              }
              aria-label="Filter by language"
            >
              <option value="All">All languages</option>

              {languages.map(item => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>

            <div className="explorer-count">
              {filteredFiles.length} of {files.length} files
            </div>
          </div>

          <div className="explorer-tree-container">
            {loadingFiles ? (
              <div className="tree-empty">
                <LoaderCircle
                  size={20}
                  className="repo-spinner"
                />
                <p>Loading files...</p>
              </div>
            ) : filesError ? (
              <div className="tree-empty" role="alert">
                {filesError}
              </div>
            ) : (
              <FileTree
                nodes={tree}
                selectedPath={selectedFile?.path ?? null}
                onSelect={selectFile}
                expandAll={
                  !!search.trim() || language !== 'All'
                }
              />
            )}
          </div>
        </aside>

        <div className="explorer-main">
          <Suspense
            fallback={
              <div className="viewer-empty">
                <h3>Loading code viewer</h3>
                <p>Preparing the syntax-highlighted source view.</p>
              </div>
            }
          >
            <CodeViewer
              key={`${repository.id}:${selectedFile?.path ?? ''}`}
              file={selectedFile}
              content={content}
              loading={loadingContent}
              error={contentError}
              focusRequest={structureRequest}
            />
          </Suspense>
          <section className="structure-panel" aria-label="Code symbols">
            <header className="structure-header">
              <div>
                <Braces size={15} />
                <span>SYMBOLS</span>
                {structure && (
                  <small className={`structure-status status-${structure.status}`}>
                    {structure.status.replace('_', ' ')}
                  </small>
                )}
              </div>
              <button
                type="button"
                className="structure-index"
                disabled={
                  !selectedFile ||
                  !structure?.can_index ||
                  loadingStructure ||
                  indexingStructure
                }
                onClick={indexStructure}
              >
                {indexingStructure
                  ? <LoaderCircle size={13} className="repo-spinner" />
                  : <RefreshCw size={13} />}
                {structure?.status === 'parsed'
                  ? 'Re-index'
                  : 'Index structure'}
              </button>
            </header>

            {structureError ? (
              <p className="structure-message" role="alert">
                {structureError}
              </p>
            ) : loadingStructure ? (
              <p className="structure-message">
                <LoaderCircle size={14} className="repo-spinner" />
                Loading symbols...
              </p>
            ) : !selectedFile ? (
              <p className="structure-message">
                Select a file to inspect its code structure.
              </p>
            ) : structure?.error ? (
              <p className="structure-message" role="status">
                {structure.error}
              </p>
            ) : structure?.symbols.length ? (
              <div className="structure-symbols">
                {structure.symbols.map(symbol => (
                  <button
                    type="button"
                    className="structure-symbol"
                    key={`${symbol.symbol_id ?? symbol.name}:${symbol.start_line}`}
                    onClick={() => navigateToSymbol(symbol)}
                    title={symbol.signature}
                  >
                    <span className="structure-kind">
                      {symbol.kind}
                    </span>
                    <span className="structure-name">
                      {symbol.parent_name
                        ? `${symbol.parent_name}.${symbol.name}`
                        : symbol.name}
                    </span>
                    <small>L{symbol.start_line}</small>
                  </button>
                ))}
              </div>
            ) : structure?.status === 'parsed' ? (
              <p className="structure-message">
                No symbols found in this file.
              </p>
            ) : (
              <p className="structure-message">
                Index supported source files to list functions, classes,
                methods, and imports.
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}
