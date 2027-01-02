import { LogOut, Menu, Moon, Sun } from 'lucide-react'
import type { RefObject } from 'react'
import { Button } from '../../ui/Button'
import type { Theme } from '../../../hooks/useTheme'

interface AppTopbarProps {
  menuButtonRef: RefObject<HTMLButtonElement | null>
  theme: Theme
  onToggleTheme: () => void
  onOpenMenu: () => void
  menuOpen: boolean
  workspaceName?: string | null
  userName?: string | null
  userEmail?: string | null
  onSignOut?: () => void
}

export function AppTopbar({
  menuButtonRef,
  theme,
  onToggleTheme,
  onOpenMenu,
  menuOpen,
  workspaceName,
  userName,
  userEmail,
  onSignOut,
}: AppTopbarProps) {
  const ThemeIcon = theme === 'light' ? Moon : Sun

  return (
    <header className="sticky top-0 z-10 flex h-16 items-center justify-between gap-3.5 border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/95 px-5 backdrop-blur-xs sm:px-8">
      <Button
        aria-controls="workspace-navigation"
        aria-expanded={menuOpen}
        aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
        className="px-3 lg:hidden"
        onClick={onOpenMenu}
        ref={menuButtonRef}
        variant="quiet"
      >
        <Menu aria-hidden="true" size={19} />
        <span>Menu</span>
      </Button>
      <p className="m-0 mr-auto truncate text-sm font-medium text-[var(--text-secondary)]">
        {workspaceName || 'PERLICA'}
        {userEmail ? (
          <span className="font-[var(--font-mono)] text-xs">
            {' · '}
            {userName ? `${userName} (${userEmail})` : userEmail}
          </span>
        ) : null}
      </p>
      <div className="flex items-center gap-1.5">
        <Button
          aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
          aria-pressed={theme === 'dark'}
          className="px-3"
          onClick={onToggleTheme}
          variant="quiet"
        >
          <ThemeIcon aria-hidden="true" size={18} />
          <span className="hidden text-xs font-semibold sm:inline">
            {theme === 'light' ? 'Dark mode' : 'Light mode'}
          </span>
        </Button>
        {onSignOut && (
          <Button
            aria-label="Sign out"
            className="px-3"
            onClick={onSignOut}
            variant="quiet"
          >
            <LogOut aria-hidden="true" size={17} />
            <span className="hidden text-xs font-semibold sm:inline">Sign out</span>
          </Button>
        )}
      </div>
    </header>
  )
}
