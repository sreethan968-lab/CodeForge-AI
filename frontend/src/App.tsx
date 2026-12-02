import { useEffect, useState } from 'react'
import { Sidebar } from './components/Sidebar.tsx'
import { TopBar } from './components/TopBar.tsx'
import { PageHeader } from './components/PageHeader.tsx'
import { KeyValueTable } from './components/KeyValueTable.tsx'
import { useBackendStatus } from './hooks/useBackendStatus.ts'
import { OverviewView } from './views/OverviewView.tsx'
import { RepositoriesView } from './views/RepositoriesView.tsx'
import { AnalysisView } from './views/AnalysisView.tsx'
import { AssistantView } from './views/AssistantView.tsx'
import { TestsView } from './views/TestsView.tsx'
import { ActivityView } from './views/ActivityView.tsx'
import type { ViewId } from './types.ts'

function App() {
  const [current, setCurrent] = useState<ViewId>('overview')
  const [menuOpen, setMenuOpen] = useState(false)
  const status = useBackendStatus()

  function selectView(view: ViewId) {
    setCurrent(view)
    setMenuOpen(false)
  }

  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setMenuOpen(false)
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [])

  function renderView() {
    switch (current) {
      case 'overview':
        return <OverviewView status={status} onOpen={selectView} />
      case 'repositories':
        return <RepositoriesView />
      case 'analysis':
        return <AnalysisView />
      case 'assistant':
        return <AssistantView />
      case 'tests':
        return <TestsView />
      case 'activity':
        return <ActivityView />
      case 'settings':
        return (
          <div className="stack">
            <PageHeader
              title="Settings"
              description="Local workspace configuration and service connection."
            />
            <section className="block">
              <h2>Environment</h2>
              <KeyValueTable
                label="Environment settings"
                rows={[
                  { label: 'Environment', value: 'Local development' },
                  { label: 'Service', value: status.serviceName },
                  { label: 'Version', value: status.serviceVersion, mono: true },
                  { label: 'Connection', value: status.connection },
                  { label: 'API proxy', value: '/api', mono: true },
                ]}
              />
            </section>
          </div>
        )
    }
  }

  return (
    <div className="app-shell">
      <Sidebar
        current={current}
        status={status}
        open={menuOpen}
        onSelect={selectView}
        onClose={() => setMenuOpen(false)}
      />
      {menuOpen && (
        <button
          className="mobile-overlay"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      )}
      <div className="workspace">
        <TopBar
          current={current}
          status={status}
          menuOpen={menuOpen}
          onOpenMenu={() => setMenuOpen(!menuOpen)}
          onSelect={selectView}
        />
        <main className="workspace-content">
          {renderView()}
        </main>
      </div>
    </div>
  )
}

export default App
