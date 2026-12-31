import { useId, type InputHTMLAttributes } from 'react'
import { cn } from '../../lib/cn'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  hint?: string
}

export function Input({
  id,
  label,
  hint,
  className,
  'aria-describedby': describedBy,
  ...props
}: InputProps) {
  const generatedId = useId()
  const inputId = id ?? props.name ?? generatedId

  return (
    <div className="grid min-w-0 gap-2">
      <label
        className="text-sm font-semibold text-[var(--text-primary)]"
        htmlFor={inputId}
      >
        {label}
      </label>
      <input
        className={cn(
          'min-h-11 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] hover:border-[var(--pixel-mist)] focus-visible:border-[var(--color-link)]',
          className,
        )}
        id={inputId}
        {...props}
        aria-describedby={hint ? `${inputId}-hint` : describedBy}
      />
      {hint && (
        <p className="text-xs text-[var(--text-secondary)]" id={`${inputId}-hint`}>
          {hint}
        </p>
      )}
    </div>
  )
}
