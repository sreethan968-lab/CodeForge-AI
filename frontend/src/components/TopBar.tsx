import { Menu } from 'lucide-react'

import { navItem } from '../navigation.ts'
import type { BackendStatus, ViewId } from '../types.ts'
import { ConnectionStatus } from './ConnectionStatus.tsx'

type TopBarProps = {
  current: ViewId
  status: BackendStatus
  menuOpen: boolean
  onOpenMenu: () => void
  onSelect: (view: ViewId) => void
}

export function TopBar({ current, status, menuOpen, onOpenMenu, onSelect }: TopBarProps) {
  const page = navItem(current)

  return (
    <header className="topbar">
      <button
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
      <ConnectionStatus {...status} />
    </header>
  )
}
