import type { ReactNode } from 'react'

interface EmptyStateProps {
  title: string
  description: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <section className="grid justify-items-start gap-2.5 rounded-xl border border-[#BCE6FF] bg-[var(--color-primary-soft)] p-5">
      <div aria-hidden="true" className="flex items-center gap-2">
        <span className="inline-block size-2 bg-[#0099FF]" />
        <span className="inline-block size-2 bg-[#57C1FF]" />
        <span className="inline-block size-2 bg-[#BCE6FF]" />
      </div>
      <h2 className="m-0 text-base font-bold text-[var(--text-primary)]">{title}</h2>
      <p className="m-0 max-w-xl text-sm leading-relaxed text-[var(--text-secondary)]">
        {description}
      </p>
      {action && <div className="mt-2">{action}</div>}
    </section>
  )
}
