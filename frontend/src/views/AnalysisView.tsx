import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle, Search } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  indexRepositorySearch,
  listRepositories,
  searchRepositoryCode,
} from '../services/repositoryApi.ts'
import type {
  RepositoryMetadata,
  SearchResult,
} from '../services/repositoryApi.ts'

export function AnalysisView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [loadingRepositories, setLoadingRepositories] = useState(true)
  const [indexing, setIndexing] = useState(false)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')

  useEffect(() => {
    let active = true
    listRepositories()
      .then(items => {
        if (!active) return
        setRepositories(items)
        if (items.length > 0) setRepositoryId(items[0].id)
      })
      .catch(err => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load repositories.')
        }
      })
      .finally(() => {
        if (active) setLoadingRepositories(false)
      })
    return () => { active = false }
  }, [])

  async function handleIndex() {
    if (!repositoryId || indexing) return
    setIndexing(true)
    setError('')
    setStatus('')
    try {
      const summary = await indexRepositorySearch(repositoryId)
      setStatus(`Indexed ${summary.indexed_files} files; ${summary.skipped_files} skipped.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to index search.')
    } finally {
      setIndexing(false)
    }
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!repositoryId || query.trim().length < 2 || searching) return
    setSearching(true)
    setError('')
    setStatus('')
    try {
      setResults(await searchRepositoryCode(repositoryId, query.trim()))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to search code.')
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="stack">
      <PageHeader
        title="Code Search"
        description="Search indexed repository source and symbol text with a local BM25-style index."
      />

      <form className="toolbar" onSubmit={handleSearch}>
        <label className="field" htmlFor="search-repository">
          <span>Repository</span>
          <select
            id="search-repository"
            className="input"
            value={repositoryId}
            onChange={event => {
              setRepositoryId(event.target.value)
              setResults([])
              setStatus('')
            }}
            disabled={loadingRepositories}
          >
            {repositories.map(repository => (
              <option value={repository.id} key={repository.id}>
                {repository.owner}/{repository.name}
              </option>
            ))}
          </select>
        </label>

        <label className="field" htmlFor="code-query">
          <span>Query</span>
          <input
            id="code-query"
            className="input"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder="findRelevantDocument"
            disabled={!repositoryId}
          />
        </label>

        <button
          className="button"
          type="submit"
          disabled={!repositoryId || query.trim().length < 2 || searching}
        >
          {searching ? <LoaderCircle size={15} className="repo-spinner" /> : <Search size={15} />}
          Search
        </button>

        <button
          className="button"
          type="button"
          onClick={handleIndex}
          disabled={!repositoryId || indexing}
        >
          {indexing && <LoaderCircle size={15} className="repo-spinner" />}
          Build index
        </button>
      </form>

      {error && <div className="repo-error" role="alert">{error}</div>}
      {status && <div className="repo-success" role="status">{status}</div>}

      {loadingRepositories ? (
        <div className="surface">
          <EmptyState title="Loading repositories" description="Retrieving repository metadata." />
        </div>
      ) : repositories.length === 0 ? (
        <div className="surface">
          <EmptyState title="No repositories" description="Import a repository before building a search index." />
        </div>
      ) : results.length === 0 ? (
        <div className="surface">
          <EmptyState title="No search results" description="Build the index, then enter a code or symbol query." />
        </div>
      ) : (
        <div className="search-results">
          {results.map(result => (
            <article className="surface search-result" key={`${result.path}:${result.object_id}`}>
              <div className="search-result-heading">
                <strong className="mono">{result.path}</strong>
                <span>{result.language} · line {result.start_line} · score {result.score}</span>
              </div>
              <pre><code>{result.snippet}</code></pre>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
