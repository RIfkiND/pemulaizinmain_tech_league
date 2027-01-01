import {
  BookOpen,
  CheckCheck,
  ClipboardList,
  ChartNoAxesCombined,
  CircleDot,
  LayoutDashboard,
  ReceiptText,
  Settings,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import type { LucideIcon } from 'lucide-react'
import { cn } from '../../../lib/cn'
import type { UserRole } from '../../../types/contracts'

interface NavigationItem {
  label: string
  path: string
  icon: LucideIcon
  roles: UserRole[]
}

const navigationItems: NavigationItem[] = [
  { label: 'Overview', path: '/overview', icon: LayoutDashboard, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'Transactions', path: '/transactions', icon: ReceiptText, roles: ['owner', 'ops_manager', 'finance_staff', 'field_staff'] },
  { label: 'AI operations', path: '/ai-ops', icon: CircleDot, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'What-if', path: '/what-if', icon: SlidersHorizontal, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'Approvals', path: '/approvals', icon: CheckCheck, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'Ledger', path: '/ledger', icon: BookOpen, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'Audit', path: '/audit', icon: ClipboardList, roles: ['owner', 'ops_manager', 'finance_staff'] },
  { label: 'Settings', path: '/settings', icon: Settings, roles: ['owner'] },
]

interface AppSidebarProps {
  role: UserRole
  open: boolean
  onNavigate: () => void
  onClose: () => void
}

export function AppSidebar({ role, open, onNavigate, onClose }: AppSidebarProps) {
  const visibleItems = navigationItems.filter((item) => item.roles.includes(role))

  return (
    <aside
      aria-label="Workspace navigation"
      aria-modal={open || undefined}
      className={cn(
        'fixed inset-y-0 left-0 z-40 flex h-screen w-[248px] flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 pb-4 pt-5 transition-transform duration-150 lg:sticky lg:top-0 lg:z-20 lg:translate-x-0',
        open ? 'translate-x-0' : '-translate-x-full',
      )}
      id="workspace-navigation"
      role={open ? 'dialog' : undefined}
    >
      <div className="flex min-h-11 items-center justify-between px-2.5">
        <NavLink
          aria-label="PERLICA overview"
          className="inline-flex min-h-11 items-center gap-2 font-[var(--font-pixel)] text-lg font-bold tracking-wider text-[var(--text-primary)] no-underline"
          onClick={onNavigate}
          to="/overview"
        >
          <span aria-hidden="true" className="inline-block size-2.5 bg-[#0099FF]" />
          <span>PERLICA</span>
        </NavLink>
        <button
          aria-label="Close navigation menu"
          className="inline-flex size-11 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--color-primary-soft)] hover:text-[var(--text-primary)] lg:hidden"
          onClick={onClose}
          type="button"
        >
          <X aria-hidden="true" size={19} />
        </button>
      </div>
      <p className="mx-2.5 mb-3 mt-6 font-[var(--font-mono)] text-[11px] font-medium text-[var(--text-secondary)]">
        Workspace preview
      </p>
      <nav aria-label="Primary">
        <ul className="m-0 grid list-none gap-1 p-0">
          {visibleItems.map(({ icon: Icon, label, path }) => (
            <li key={path}>
              <NavLink
                className={({ isActive }) =>
                  cn(
                    'relative flex min-h-11 items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium no-underline transition-[color,background-color] duration-150',
                    isActive
                      ? 'bg-[var(--color-primary-soft)] font-semibold text-[#006BB8] before:absolute before:left-0 before:h-5 before:w-1 before:bg-[#0099FF] before:content-[""]'
                      : 'text-[var(--text-secondary)] hover:bg-[var(--color-primary-soft)] hover:text-[var(--text-primary)]',
                  )
                }
                onClick={onNavigate}
                to={path}
              >
                <Icon aria-hidden="true" size={18} strokeWidth={1.8} />
                <span>{label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="mt-auto flex items-center gap-2.5 border-t border-[var(--border-subtle)] px-2.5 pb-1 pt-3.5 text-xs text-[var(--text-secondary)]">
        <ChartNoAxesCombined aria-hidden="true" className="text-[#0099FF]" size={18} />
        <span>Records stay reviewable</span>
      </div>
    </aside>
  )
}
