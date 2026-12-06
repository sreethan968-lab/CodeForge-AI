import { useEffect, useRef } from 'react'

import { primaryNav, secondaryNav } from '../navigation.ts'
import type { BackendStatus, ViewId } from '../types.ts'
import { Logo } from './Logo.tsx'

type SidebarProps = {
  current: ViewId
  status: BackendStatus
  open: boolean
  onSelect: (view: ViewId) => void
  onClose: () => void
}
export function Sidebar({ current, status, open, onSelect, onClose }: SidebarProps) {
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (open) {
      closeRef.current?.focus()
    }
  }, [open])

  function select(view: ViewId) {
    onSelect(view)
    onClose()
  }

  return (
    <aside className={open ? 'sidebar is-open' : 'sidebar'} id="sidebar">
      <div className="sidebar-brand">
        <button type="button" className="brand" onClick={() => select('overview')}>
          <Logo />
          <span className="brand-name">CodeForge AI</span>
        </button>
        <button
          ref={closeRef}
          type="button"
          className="sidebar-close"
          onClick={onClose}
        >
          Close
        </button>
      </div>
      <nav className="sidebar-nav" aria-label="Workspace">
        <ul>
          {primaryNav.map((item) => (
            <li key={item.id}>
              <NavButton itemId={item.id} current={current} onSelect={select} />
            </li>
          ))}
        </ul>
        <div className="sidebar-rule" />
        <ul>
          {secondaryNav.map((item) => (
            <li key={item.id}>
              <NavButton itemId={item.id} current={current} onSelect={select} />
            </li>
          ))}
        </ul>
      </nav>
      <p className="sidebar-foot">
        <span className="mono">{status.serviceName}</span>
        <span className="mono">{status.serviceVersion}</span>
      </p>
    </aside>
  )
}

type NavButtonProps = {
  itemId: ViewId
  current: ViewId
  onSelect: (view: ViewId) => void
}

function NavButton({ itemId, current, onSelect }: NavButtonProps) {
  const item = [...primaryNav, ...secondaryNav].find((entry) => entry.id === itemId)
  if (!item) {
    return null
  }
  const Icon = item.icon
  const selected = current === item.id
  return (
    <button
      type="button"
      className="nav-item"
      aria-current={selected ? 'page' : undefined}
      onClick={() => onSelect(item.id)}
    >
      <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
      <span>{item.label}</span>
    </button>
  )
}

