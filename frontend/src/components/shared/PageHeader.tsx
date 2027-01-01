import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  description: string
  actions?: ReactNode
  eyebrow?: string
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: PageHeaderProps) {
  return (
    <header className="mb-8 flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end sm:gap-6">
      <div className="min-w-0">
        {eyebrow && (
          <p className="m-0 mb-2 font-[var(--font-mono)] text-xs font-medium tracking-wide text-[#006BB8]">
            {eyebrow}
          </p>
        )}
        <h1 className="m-0 text-3xl font-bold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {title}
        </h1>
        <p className="mt-2.5 max-w-2xl text-base leading-relaxed text-[var(--text-secondary)]">
          {description}
        </p>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </header>
  )
}
