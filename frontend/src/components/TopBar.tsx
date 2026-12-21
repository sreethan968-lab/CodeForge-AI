import type { RefObject } from 'react'
import { Menu, Moon, Sun } from 'lucide-react'

import { navItem } from '../navigation.ts'
import type { BackendStatus, ViewId } from '../types.ts'
import { ConnectionStatus } from './ConnectionStatus.tsx'

type TopBarProps = {
  current: ViewId
  status: BackendStatus
  menuOpen: boolean
  menuButtonRef?: RefObject<HTMLButtonElement | null>
  onOpenMenu: () => void
  onSelect: (view: ViewId) => void
  theme: 'light' | 'dark'
  onToggleTheme: () => void
}

export function TopBar({
  current,
  status,
  menuOpen,
  menuButtonRef,
  onOpenMenu,
  onSelect,
  theme,
  onToggleTheme,
}: TopBarProps) {
  const page = navItem(current)

  return (
    <header className="topbar">
      <button
        ref={menuButtonRef}
        type="button"
        className="menu-button"
        aria-expanded={menuOpen}
        aria-controls="sidebar"
        onClick={onOpenMenu}
      >
        <Menu size={15} strokeWidth={1.75} aria-hidden="true" />
        Menu
      </button>
      <nav className="crumbs" aria-label="Breadcrumb">
        <ol>
          <li>
            <button type="button" onClick={() => onSelect('overview')}>
              Codeforge
            </button>
          </li>
          <li aria-current="page">{page.label}</li>
        </ol>
      </nav>
      <button
          type="button"
          className="theme-toggle"
          onClick={onToggleTheme}
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
          title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
        >
          {theme === 'dark' ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
          <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
        </button>
        <ConnectionStatus {...status} />
    </header>
  )
}
