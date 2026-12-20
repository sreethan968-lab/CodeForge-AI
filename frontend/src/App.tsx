import { useEffect, useState } from 'react'
import { Sidebar } from './components/Sidebar.tsx'
import { TopBar } from './components/TopBar.tsx'
import { useBackendStatus } from './hooks/useBackendStatus.ts'
import { OverviewView } from './views/OverviewView.tsx'
import { DemoView } from './views/DemoView.tsx'
import { RepositoriesView } from './views/RepositoriesView.tsx'
import { AnalysisView } from './views/AnalysisView.tsx'
import { AssistantView } from './views/AssistantView.tsx'
import { RepositoryGraphView } from './views/RepositoryGraphView.tsx'
import { ResearchDashboardView } from './views/ResearchDashboardView.tsx'
import { ResearchValidationView } from './views/ResearchValidationView.tsx'
import { TestsView } from './views/TestsView.tsx'
import { ActivityView } from './views/ActivityView.tsx'
import { SettingsView } from './views/SettingsView.tsx'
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
      case 'demo':
        return <DemoView />
      case 'repositories':
        return <RepositoriesView />
      case 'analysis':
        return <AnalysisView />
      case 'graph':
        return <RepositoryGraphView />
      case 'research':
        return <ResearchDashboardView />
      case 'research-validation':
        return <ResearchValidationView />
      case 'assistant':
        return <AssistantView />
      case 'tests':
        return <TestsView />
      case 'activity':
        return <ActivityView />
      case 'settings':
        return <SettingsView />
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
