import { primaryNav, secondaryNav } from '../navigation.ts'
import type { BackendStatus, ViewId } from '../types.ts'
import { KeyValueTable } from '../components/KeyValueTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

const statusLabels = {
  loading: 'Checking',
  connected: 'Connected',
  unreachable: 'Unreachable',
} as const

type OverviewViewProps = {
  status: BackendStatus
  onOpen: (view: ViewId) => void
}

export function OverviewView({ status, onOpen }: OverviewViewProps) {
  const areas = [...primaryNav, ...secondaryNav]

  return (
    <div className="stack">
      <PageHeader
        title="Workspace"
        description="Local development workspace. Public repository import and read-only indexed source browsing are available; AI analysis and generation remain planned."
      />
      <section className="block" aria-labelledby="connection-heading">
        <h2 id="connection-heading">Connection</h2>
        <KeyValueTable
          label="Backend connection"
          rows={[
            { label: 'Service', value: status.serviceName },
            { label: 'Version', value: status.serviceVersion, mono: true },
            { label: 'Health', value: statusLabels[status.connection] },
            { label: 'Proxy', value: '/api', mono: true },
          ]}
        />
      </section>
      <section className="block" aria-labelledby="areas-heading">
        <h2 id="areas-heading">Areas</h2>
        <table className="data data-nav">
          <caption className="sr-only">Workspace areas</caption>
          <thead>
            <tr>
              <th scope="col">Area</th>
              <th scope="col">Availability</th>
            </tr>
          </thead>
          <tbody>
            {areas.map((area) => (
              <tr key={area.id}>
                <td>
                  <button type="button" className="row-link" onClick={() => onOpen(area.id)}>
                    {area.label}
                  </button>
                </td>
                <td>{area.availability}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}


