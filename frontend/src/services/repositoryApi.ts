export interface RepositoryMetadata {
  id: string
  name: string
  owner: string
  url: string
  branch: string
  total_files: number
  languages: Record<string, number>
  status: string
}

export async function listRepositories(): Promise<RepositoryMetadata[]> {
  const response = await fetch('/api/repositories')

  if (!response.ok) {
    throw new Error('Unable to load repositories.')
  }

  return response.json()
}

export async function importRepository(
  url: string
): Promise<RepositoryMetadata> {
  const response = await fetch('/api/repositories/import', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ url }),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Repository import failed.'
    )
  }

  return response.json()
}
