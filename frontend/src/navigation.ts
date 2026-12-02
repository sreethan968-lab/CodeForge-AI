import {
  Braces,
  FolderGit2,
  History,
  LayoutGrid,
  ListChecks,
  Settings,
  Terminal,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import type { ViewId } from './types.ts'

export type NavItem = {
  id: ViewId
  label: string
  icon: LucideIcon
  availability: string
}

export const primaryNav: NavItem[] = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid, availability: 'Available' },
  {
    id: 'repositories',
    label: 'Repositories',
    icon: FolderGit2,
    availability: 'Not implemented',
  },
  { id: 'assistant', label: 'Assistant', icon: Terminal, availability: 'Not implemented' },
  { id: 'analysis', label: 'Analysis', icon: Braces, availability: 'Not implemented' },
  { id: 'tests', label: 'Tests', icon: ListChecks, availability: 'Not implemented' },
]

export const secondaryNav: NavItem[] = [
  { id: 'activity', label: 'Activity', icon: History, availability: 'Not implemented' },
  { id: 'settings', label: 'Settings', icon: Settings, availability: 'Connection only' },
]

const navItems = [...primaryNav, ...secondaryNav]

export function navItem(id: ViewId): NavItem {
  const item = navItems.find((entry) => entry.id === id)
  if (!item) {
    return primaryNav[0]
  }
  return item
}
