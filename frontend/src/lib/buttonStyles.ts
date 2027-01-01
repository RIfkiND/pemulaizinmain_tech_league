import { cn } from './cn'

export type ButtonVariant = 'primary' | 'secondary' | 'quiet' | 'danger'

const baseStyles =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border px-4 py-2.5 text-sm font-semibold leading-tight no-underline transition-[color,background-color,border-color,transform] duration-150 ease-out active:translate-y-px disabled:pointer-events-none disabled:opacity-55'

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    'border-transparent bg-[var(--color-primary)] text-[var(--bg-canvas)] hover:bg-[var(--color-primary-hover)]',
  secondary:
    'border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:border-[var(--pixel-mist)] hover:bg-[var(--color-primary-soft)]',
  quiet:
    'border-transparent bg-transparent text-[var(--text-secondary)] hover:bg-[var(--color-primary-soft)] hover:text-[var(--text-primary)]',
  danger:
    'border-rose-200 bg-rose-50 text-[#BE123C] hover:bg-rose-100',
}

export function buttonStyles(
  variant: ButtonVariant = 'primary',
  className?: string,
): string {
  return cn(baseStyles, variantStyles[variant], className)
}
