import type { RepositoryMetadata } from './repositoryApi.ts'

/** Prefer an indexed repository with a HEAD commit; fall back to the first. */
export function preferredRepository(
  repositories: RepositoryMetadata[],
): RepositoryMetadata | undefined {
  const usable = repositories.filter(
    (repository) => Boolean(repository.head_commit) && repository.total_files > 0,
  )
  const small = usable.find((repository) => repository.total_files < 1000)
  return small ?? usable[0] ?? repositories[0]
}