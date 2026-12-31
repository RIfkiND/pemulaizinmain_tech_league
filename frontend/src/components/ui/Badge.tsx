import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/cn'

export type BadgeTone = 'neutral' | 'positive' | 'warning' | 'critical' | 'info'

const toneStyles: Record<BadgeTone, string> = {
  neutral:
    'border-[var(--border-subtle)] bg-[var(--color-primary-soft)] text-[var(--text-secondary)]',
  positive: 'border-emerald-200 bg-emerald-50 text-[#047857]',
  warning: 'border-amber-200 bg-amber-50 text-[#B45309]',
  critical: 'border-rose-200 bg-rose-50 text-[#BE123C]',
  info: 'border-[#BCE6FF] bg-[#F2FAFF] text-[#006BB8]',
}

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone
  children: ReactNode
}

export function Badge({
  tone = 'neutral',
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex min-h-6 items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-semibold leading-tight',
        toneStyles[tone],
        className,
      )}
      {...props}
    >
      {children}
    </span>
  )
}
