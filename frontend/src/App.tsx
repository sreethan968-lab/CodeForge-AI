import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { Sidebar } from './components/Sidebar.tsx'
import { TopBar } from './components/TopBar.tsx'
import { ViewFallback } from './components/ViewFallback.tsx'
import { useAuthRequired } from './hooks/useAuthRequired.ts'
import { useBackendStatus } from './hooks/useBackendStatus.ts'
import { useTheme } from './theme/useTheme.ts'
import { navItem } from './navigation.ts'
import { OverviewView } from './views/OverviewView.tsx'
import type { ViewId } from './types.ts'

const DemoViewLazy = lazy(() =>
  import('./views/DemoView.tsx').then((module) => ({ default: module.DemoView })),
)
const RepositoriesViewLazy = lazy(() =>
  import('./views/RepositoriesView.tsx').then((module) => ({ default: module.RepositoriesView })),
)
const AnalysisViewLazy = lazy(() =>
  import('./views/AnalysisView.tsx').then((module) => ({ default: module.AnalysisView })),
)
const AssistantViewLazy = lazy(() =>
  import('./views/AssistantView.tsx').then((module) => ({ default: module.AssistantView })),
)
const RepositoryGraphViewLazy = lazy(() =>
  import('./views/RepositoryGraphView.tsx').then((module) => ({ default: module.RepositoryGraphView })),
)
const ResearchDashboardViewLazy = lazy(() =>
  import('./views/ResearchDashboardView.tsx').then((module) => ({
    default: module.ResearchDashboardView,
  })),
)
const ResearchValidationViewLazy = lazy(() =>
  import('./views/ResearchValidationView.tsx').then((module) => ({
    default: module.ResearchValidationView,
  })),
)
const TestsViewLazy = lazy(() =>
  import('./views/TestsView.tsx').then((module) => ({ default: module.TestsView })),
)
const ActivityViewLazy = lazy(() =>
  import('./views/ActivityView.tsx').then((module) => ({ default: module.ActivityView })),
)
const McpViewLazy = lazy(() =>
  import('./views/McpView.tsx').then((module) => ({ default: module.McpView })),
)
const SettingsViewLazy = lazy(() =>
  import('./views/SettingsView.tsx').then((module) => ({ default: module.SettingsView })),
)

function App() {
  const [current, setCurrent] = useState<ViewId>('overview')
  const [menuOpen, setMenuOpen] = useState(false)
  const status = useBackendStatus()
  const authRequired = useAuthRequired()
  const { theme, toggleTheme } = useTheme()
  const menuButtonRef = useRef<HTMLButtonElement>(null)
  const menuWasOpen = useRef(false)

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

  useEffect(() => {
    if (menuOpen) {
      menuWasOpen.current = true
      return
    }
    if (menuWasOpen.current) {
      menuWasOpen.current = false
      menuButtonRef.current?.focus()
    }
  }, [menuOpen])

  function renderView() {
    switch (current) {
      case 'overview':
        return <OverviewView status={status} onOpen={selectView} />
      case 'demo':
        return <DemoViewLazy />
      case 'repositories':
        return <RepositoriesViewLazy />
      case 'analysis':
        return <AnalysisViewLazy />
      case 'graph':
        return <RepositoryGraphViewLazy onOpenRepositories={() => selectView('repositories')} />
      case 'research':
        return <ResearchDashboardViewLazy />
      case 'research-validation':
        return <ResearchValidationViewLazy />
      case 'assistant':
        return <AssistantViewLazy />
      case 'tests':
        return <TestsViewLazy />
      case 'activity':
        return <ActivityViewLazy />
      case 'mcp':
        return <McpViewLazy />
      case 'settings':
        return <SettingsViewLazy />
    }
  }

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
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
          menuButtonRef={menuButtonRef}
          onOpenMenu={() => setMenuOpen(!menuOpen)}
          onSelect={selectView}
          theme={theme}
          onToggleTheme={toggleTheme}
        />
        <main className="workspace-content" id="main-content" tabIndex={-1}>
          {authRequired && current !== 'settings' && (
            <div className="auth-banner" role="alert">
              <span>
                Authentication required. Add the service owner API token in Settings to load
                protected repository and research data.
              </span>
              <button type="button" className="button" onClick={() => selectView('settings')}>
                Open Settings
              </button>
            </div>
          )}
          <Suspense fallback={<ViewFallback label={navItem(current).label} />}>
            {renderView()}
          </Suspense>
        </main>
      </div>
    </div>
    </>
  )
}

export default App
