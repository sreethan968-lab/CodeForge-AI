import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { Field } from '../components/Field.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function RepositoriesView() {
  return (
    <div className="stack">
      <PageHeader
        title="Repositories"
        description="Repository import is not implemented. This screen does not clone, index, or execute repository code."
      />
      <div className="toolbar">
        <Field
          id="repository-path"
          label="Repository URL or path"
          placeholder="Not available in this build"
        />
        <Button disabled>Import</Button>
      </div>
      <div className="surface">
        <EmptyState
          title="No repositories"
          description="Nothing is imported. Adding a repository will be a later step, and it will not run repository code."
        />
      </div>
    </div>
  )
}
