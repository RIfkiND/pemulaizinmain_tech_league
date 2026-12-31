import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/cn'

interface CardProps extends HTMLAttributes<HTMLElement> {
  children: ReactNode
}

export function Card({ children, className, ...props }: CardProps) {
  return (
    <section
      className={cn(
        'min-w-0 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6',
        className,
      )}
      {...props}
    >
      {children}
    </section>
  )
}
