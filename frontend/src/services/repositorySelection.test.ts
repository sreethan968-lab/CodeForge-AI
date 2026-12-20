import { describe, expect, it } from 'vitest'

import type { RepositoryMetadata } from './repositoryApi.ts'
import { preferredRepository } from './repositorySelection.ts'

function repository(id: string, head_commit: string | null, total_files: number): RepositoryMetadata {
  return { id, head_commit, total_files } as RepositoryMetadata
}

describe('preferredRepository', () => {
  it('prefers a small indexed repository with a HEAD commit', () => {
    const repos = [
      repository('c'.repeat(32), null, 10),
      repository('f'.repeat(32), 'f'.repeat(40), 3291),
      repository('k'.repeat(32), 'k'.repeat(40), 132),
    ]
    expect(preferredRepository(repos)?.id).toBe('k'.repeat(32))
  })

  it('falls back to the first repository with a HEAD commit', () => {
    const repos = [
      repository('c'.repeat(32), null, 10),
      repository('f'.repeat(32), 'f'.repeat(40), 3291),
    ]
    expect(preferredRepository(repos)?.id).toBe('f'.repeat(32))
  })

  it('falls back to the first repository when none is indexed', () => {
    const repos = [repository('c'.repeat(32), null, 10)]
    expect(preferredRepository(repos)?.id).toBe('c'.repeat(32))
  })
})