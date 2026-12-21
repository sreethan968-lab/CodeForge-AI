import { PageHeader } from './PageHeader.tsx'

export function ViewFallback({ label = 'workspace' }: { label?: string }) {
  return (
    <div className="stack" role="status" aria-live="polite" aria-busy="true">
      <PageHeader title={`Loading ${label}`} description="Preparing the view and its cached local data." />
      <div className="surface">
        <div className="skeleton skeleton-heading" />
        <div className="skeleton-grid">
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
        </div>
        <div className="skeleton skeleton-body" />
      </div>
    </div>
  )
}