import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function AnalysisView() {
  return (
    <div className="stack">
      <PageHeader
        title="Analysis"
        description="Code analysis is not implemented. No parser or index is connected."
      />
      <div className="split">
        <section className="pane" aria-labelledby="files-heading">
          <h2 id="files-heading">Files</h2>
          <EmptyState
            title="No files"
            description="A repository index will list files here. Indexing is not implemented."
          />
        </section>
        <section className="pane" aria-labelledby="editor-heading">
          <h2 id="editor-heading">Editor</h2>
          <EmptyState
            title="No file open"
            description="File contents and structural notes will appear here. Nothing is loaded."
          />
        </section>
      </div>
    </div>
  )
}
