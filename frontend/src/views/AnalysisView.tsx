import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { LoaderCircle, Search } from 'lucide-react'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import {
  indexRepositoryEmbeddings,
  indexRepositorySearch,
  listRepositories,
  semanticSearchRepository,
  searchRepositoryCode,
} from '../services/repositoryApi.ts'
import { preferredRepository } from '../services/repositorySelection.ts'
import type {
  RepositoryMetadata,
  RAGResponse,
  SearchResult,
} from '../services/repositoryApi.ts'

export function AnalysisView() {
  const [repositories, setRepositories] = useState<RepositoryMetadata[]>([])
  const [repositoryId, setRepositoryId] = useState('')
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [semanticResults, setSemanticResults] = useState<RAGResponse | null>(null)
  const [mode, setMode] = useState<'keyword' | 'semantic'>('keyword')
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
        setRepositoryId(preferredRepository(items)?.id ?? '')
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
      if (mode === 'semantic') {
        const summary = await indexRepositoryEmbeddings(repositoryId)
        const continuation = summary.more_chunks_available
          ? ' More chunks remain; index again to continue.'
          : ' All available chunks are indexed.'
        setStatus(
          `Indexed ${summary.indexed_chunks} ${summary.provider}/${summary.model} chunks (${summary.dimensions ?? 'unknown'} dimensions) in ${summary.duration_ms.toFixed(1)} ms; ${summary.skipped_chunks} skipped.${continuation}`
        )
      } else {
        const summary = await indexRepositorySearch(repositoryId)
        setStatus(`Indexed ${summary.indexed_files} files; ${summary.skipped_files} skipped.`)
      }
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
      if (mode === 'semantic') {
        setSemanticResults(
          await semanticSearchRepository(repositoryId, query.trim())
        )
        setResults([])
      } else {
        setResults(await searchRepositoryCode(repositoryId, query.trim()))
        setSemanticResults(null)
      }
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
        description="Search repository source with keyword ranking or real embedding-based semantic retrieval."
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
              setSemanticResults(null)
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

        <label className="field" htmlFor="search-mode">
          <span>Mode</span>
          <select
            id="search-mode"
            className="input"
            value={mode}
            onChange={event => {
              setMode(event.target.value as 'keyword' | 'semantic')
              setResults([])
              setSemanticResults(null)
            }}
          >
            <option value="keyword">Keyword</option>
            <option value="semantic">Hybrid semantic</option>
          </select>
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
          {mode === 'semantic' ? 'Index embeddings' : 'Build index'}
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
      ) : results.length === 0 && !semanticResults ? (
        <div className="surface">
          <EmptyState title="No search results" description="Build the index, then enter a code or symbol query." />
        </div>
      ) : semanticResults ? (
        <div className="search-results">
          <div className="repo-success" role="status">
            {semanticResults.retrieval_mode}: {semanticResults.answer}
            {' · '}{semanticResults.citations.length} sources
            {' · '}{semanticResults.retrieval_ms.toFixed(1)} ms
          </div>
          {semanticResults.citations.map(result => (
            <article className="surface search-result" key={`${result.path}:${result.object_id}:${result.start_line}`}>
              <div className="search-result-heading">
                <strong className="mono">{result.path}</strong>
                <span>{result.language} · lines {result.start_line}-{result.end_line}</span>
              </div>
              <pre><code>{result.snippet}</code></pre>
            </article>
          ))}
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
