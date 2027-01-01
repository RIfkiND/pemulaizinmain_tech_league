import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/cn'

interface TableProps extends HTMLAttributes<HTMLTableElement> {
  caption: string
  children: ReactNode
}

export function Table({ caption, children, className, ...props }: TableProps) {
  return (
    <div
      aria-label={`${caption}, horizontally scrollable`}
      className="max-w-full overflow-x-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]"
      role="region"
      tabIndex={0}
    >
      <table
        className={cn(
          'w-full border-collapse text-left text-sm [&_td]:min-w-[112px] [&_td]:border-b [&_td]:border-[var(--border-subtle)] [&_td]:px-3.5 [&_td]:py-3 [&_th]:min-w-[112px] [&_th]:border-b [&_th]:border-[var(--border-subtle)] [&_th]:bg-[var(--color-primary-soft)] [&_th]:px-3.5 [&_th]:py-3 [&_th]:text-xs [&_th]:font-semibold [&_th]:text-[var(--text-secondary)] [&_tr:last-child_td]:border-b-0',
          className,
        )}
        {...props}
      >
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </div>
  )
}
