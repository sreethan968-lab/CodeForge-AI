import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function TestsView() {
  return (
    <div className="stack">
      <PageHeader
        title="Tests"
        description="The test runner is not implemented. This screen does not discover or execute tests."
      />
      <div className="toolbar toolbar-end">
        <Button disabled>Run</Button>
      </div>
      <table className="data">
        <caption className="sr-only">Test results</caption>
        <thead>
          <tr>
            <th scope="col">Test</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td colSpan={2}>
              <EmptyState
                title="No test runs"
                description="Results will be listed after a runner exists. No tests have been executed."
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  )
}
