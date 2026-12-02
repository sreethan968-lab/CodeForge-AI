import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function ActivityView() {
  return (
    <div className="stack">
      <PageHeader
        title="Activity"
        description="No activity is recorded. Agent runs and file edits are not implemented."
      />
      <table className="data">
        <caption className="sr-only">Activity log</caption>
        <thead>
          <tr>
            <th scope="col">Time</th>
            <th scope="col">Event</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td colSpan={2}>
              <EmptyState
                title="No events"
                description="Workspace actions will be listed here. This build does not record any."
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  )
}
