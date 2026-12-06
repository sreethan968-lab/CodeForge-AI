import { lazy, Suspense, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  GitBranch,
  Files,
  LoaderCircle,
  FolderTree,
  ArrowRight,
} from 'lucide-react'

import { PageHeader } from '../components/PageHeader.tsx'
import { EmptyState } from '../components/EmptyState.tsx'


import {
  importRepository,
  listRepositories,
} from '../services/repositoryApi.ts'

import type {
  RepositoryMetadata,
} from '../services/repositoryApi.ts'

const CodeExplorer = lazy(() =>
  import('../components/CodeExplorer.tsx').then(module => ({
    default: module.CodeExplorer,
  }))
)

export function RepositoriesView() {
  const [activeRepository, setActiveRepository] =
    useState<RepositoryMetadata | null>(null)

  const [url, setUrl] = useState('')
  const [repositories, setRepositories] =
    useState<RepositoryMetadata[]>([])

  const [loading, setLoading] = useState(true)
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    let active = true

    listRepositories()
      .then(data => {
        if (active) setRepositories(data)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => { active = false }
  }, [])

  async function handleImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!url.trim() || importing || loading) return

    setImporting(true)
    setError('')
    setSuccess('')

    try {
      const repository = await importRepository(url.trim())

      setRepositories(previous => [
        repository,
        ...previous.filter(item => item.id !== repository.id),
      ])

      setSuccess(`${repository.name} imported successfully.`)
      setUrl('')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Import failed.'
      )
    } finally {
      setImporting(false)
    }
  }

  async function reloadRepositories() {
    try {
      setRepositories(await listRepositories())
      setError('')
    } catch (err) {
      setError(
        err instanceof Error
          ? `Repository refreshed, but the repository list could not be updated: ${err.message}`
          : 'Repository refreshed, but the repository list could not be updated.'
      )
    }
  }

  if (activeRepository) {
    return (
      <Suspense
        fallback={
          <div className="surface explorer-loading">
            <LoaderCircle size={24} className="repo-spinner" />
            <p>Loading Code Explorer...</p>
          </div>
        }
      >
        <CodeExplorer
          key={activeRepository.id}
          repository={activeRepository}
          onRepositoryRefreshed={reloadRepositories}
          onBack={() => setActiveRepository(null)}
        />
      </Suspense>
    )
  }

  return (
    <div className="stack">
      <PageHeader
        title="Repositories"
        description="Import and inspect public GitHub repositories without executing their code."
      />

      <form className="toolbar" onSubmit={handleImport}>
        <label className="field" htmlFor="repository-url">
          <span>GitHub repository URL</span>

          <input
            id="repository-url"
            className="input"
            type="url"
            value={url}
            onChange={event => setUrl(event.target.value)}
            placeholder="https://github.com/owner/repository"
            disabled={importing}
            required
          />
        </label>

        <button
          className="button repo-import-button"
          type="submit"
          disabled={importing || loading || !url.trim()}
        >
          {importing && (
            <LoaderCircle size={15} className="repo-spinner" />
          )}

          {importing ? 'Importing...' : 'Import repository'}
        </button>
      </form>

      {error && (
        <div className="repo-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="repo-success" role="status">
          {success}
        </div>
      )}

      {loading ? (
        <div className="surface">
          <EmptyState
            title="Loading repositories"
            description="Retrieving repository metadata."
          />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState
            title="No repositories imported"
            description="Enter a public GitHub repository URL to get started."
          />
        </div>
      ) : (
        <div className="repo-grid">
          {repositories.map(repository => (
            <article
              className="surface repo-card"
              key={repository.id}
            >
              <div className="repo-heading">
                <GitBranch size={22} />

                <div className="repo-identity">
                  <h2>{repository.name}</h2>
                  <p>{repository.owner}</p>
                </div>

                <span className="repo-status">
                  {repository.status}
                </span>
              </div>

              <div className="repo-stats">
                <div>
                  <span><Files size={13} /> Files</span>
                  <strong>
                    {repository.total_files.toLocaleString()}
                  </strong>
                </div>

                <div>
                  <span>Languages</span>
                  <strong>
                    {Object.keys(repository.languages).length}
                  </strong>
                </div>

                <div>
                  <span><GitBranch size={13} /> Branch</span>
                  <strong>{repository.branch}</strong>
                </div>
              </div>

              <div className="repo-languages">
                {Object.entries(repository.languages)
                  .sort((a, b) => b[1] - a[1])
                  .map(([language, count]) => (
                    <span className="repo-language" key={language}>
                      {language} <b>{count}</b>
                    </span>
                  ))}
              </div>

              <div className="repo-url mono">
                {repository.url}
              </div>

              <button
                type="button"
                className="button repo-explorer-button"
                onClick={() => {
                  setError('')
                  setActiveRepository(repository)
                }}
              >
                <FolderTree size={16} />
                Open Explorer
                <ArrowRight size={15} />
              </button>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

