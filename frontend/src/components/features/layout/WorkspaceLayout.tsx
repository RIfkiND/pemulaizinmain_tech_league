import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { Outlet } from 'react-router-dom'
import type { Theme } from '../../../hooks/useTheme'
import type { AuthPermissions, UserRole } from '../../../types/contracts'
import { AppSidebar } from './AppSidebar'
import { AppTopbar } from './AppTopbar'

interface WorkspaceLayoutProps {
  role?: UserRole
  permissions?: AuthPermissions
  workspaceName?: string | null
  theme: Theme
  onToggleTheme: () => void
  userName?: string | null
  userEmail?: string | null
  onSignOut?: () => void
  children?: ReactNode
}

export function WorkspaceLayout({
  role = 'owner',
  permissions,
  workspaceName,
  theme,
  onToggleTheme,
  userName,
  userEmail,
  onSignOut,
  children,
}: WorkspaceLayoutProps) {
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButtonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (menuOpen) {
      document.querySelector<HTMLAnchorElement>('#workspace-navigation a[href]')?.focus()
    }
  }, [menuOpen])

  function closeMenu(): void {
    setMenuOpen(false)
    menuButtonRef.current?.focus()
  }

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (!menuOpen) return
    if (event.key === 'Escape') {
      closeMenu()
      return
    }
    if (event.key === 'Tab') {
      const focusableItems = document.querySelectorAll<HTMLElement>(
        '#workspace-navigation a[href], #workspace-navigation button:not(:disabled)',
      )
      const firstItem = focusableItems.item(0)
      const lastItem = focusableItems.item(focusableItems.length - 1)
      if (event.shiftKey && document.activeElement === firstItem) {
        event.preventDefault()
        lastItem?.focus()
      } else if (!event.shiftKey && document.activeElement === lastItem) {
        event.preventDefault()
        firstItem?.focus()
      }
    }
  }

  return (
    <div
      className="grid min-h-screen grid-cols-1 bg-[var(--bg-canvas)] lg:grid-cols-[248px_minmax(0,1fr)]"
      onKeyDown={handleKeyDown}
    >
      {menuOpen && (
        <div
          aria-hidden="true"
          className="fixed inset-0 z-30 bg-[#0B0D10]/50 lg:hidden"
          onClick={closeMenu}
        />
      )}
      <AppSidebar
        onClose={closeMenu}
        onNavigate={closeMenu}
        open={menuOpen}
        permissions={permissions}
        role={role}
        workspaceName={workspaceName}
      />
      <div className="flex min-w-0 flex-col">
        <AppTopbar
          menuButtonRef={menuButtonRef}
          menuOpen={menuOpen}
          onOpenMenu={() => (menuOpen ? closeMenu() : setMenuOpen(true))}
          onSignOut={onSignOut}
          onToggleTheme={onToggleTheme}
          theme={theme}
          userEmail={userEmail}
          userName={userName}
          workspaceName={workspaceName}
        />
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-8 sm:px-10 sm:py-10">
          {children ?? <Outlet />}
        </main>
        <footer className="flex min-h-14 items-center justify-between gap-4 border-t border-[var(--border-subtle)] px-5 py-3 text-xs text-[var(--text-secondary)] sm:px-10">
          <span className="font-[var(--font-pixel)] text-sm font-bold tracking-wider text-[var(--text-primary)]">
            PERLICA
          </span>
          <span>Workspace preview</span>
        </footer>
      </div>
    </div>
  )
}
