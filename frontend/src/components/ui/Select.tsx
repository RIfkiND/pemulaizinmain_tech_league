import { useId, type ReactNode, type SelectHTMLAttributes } from 'react'
import { cn } from '../../lib/cn'

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  children: ReactNode
}

export function Select({ id, label, children, className, ...props }: SelectProps) {
  const generatedId = useId()
  const selectId = id ?? props.name ?? generatedId

  return (
    <div className="grid min-w-0 gap-2">
      <label
        className="text-sm font-semibold text-[var(--text-primary)]"
        htmlFor={selectId}
      >
        {label}
      </label>
      <select
        className={cn(
          'min-h-11 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2.5 text-sm text-[var(--text-primary)] hover:border-[var(--pixel-mist)] focus-visible:border-[var(--color-link)]',
          className,
        )}
        id={selectId}
        {...props}
      >
        {children}
      </select>
    </div>
  )
}
