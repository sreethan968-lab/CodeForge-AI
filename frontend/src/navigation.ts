import {
  BarChart3,
  BookOpen,
  Braces,
  ClipboardCheck,
  FolderGit2,
  History,
  LayoutGrid,
  ListChecks,
  Server,
  Settings,
  Terminal,
  Share2,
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
  { id: 'demo', label: 'Public demo', icon: BookOpen, availability: 'Synthetic · read-only' },
  {
    id: 'repositories',
    label: 'Repositories',
    icon: FolderGit2,
    availability: 'Available · read-only',
  },
  { id: 'assistant', label: 'Assistant', icon: Terminal, availability: 'Local RAG · provider-dependent' },
  { id: 'analysis', label: 'Search', icon: Braces, availability: 'Keyword + semantic' },
  { id: 'research', label: 'Research analytics', icon: BarChart3, availability: 'Evaluation results · local' },
  { id: 'research-validation', label: 'Research validation', icon: ClipboardCheck, availability: 'Human review · validation' },
  { id: 'graph', label: 'Intelligence map', icon: Share2, availability: 'Repository graph' },
  { id: 'tests', label: 'Workflows', icon: ListChecks, availability: 'Review-only drafts' },
]

export const secondaryNav: NavItem[] = [
  { id: 'activity', label: 'Activity', icon: History, availability: 'Approval log' },
  { id: 'mcp', label: 'MCP configuration', icon: Server, availability: 'Separate · disabled by default' },
  { id: 'settings', label: 'Settings', icon: Settings, availability: 'Provider status' },
]

const navItems = [...primaryNav, ...secondaryNav]

export function navItem(id: ViewId): NavItem {
  const item = navItems.find((entry) => entry.id === id)
  if (!item) {
    return primaryNav[0]
  }
  return item
}
