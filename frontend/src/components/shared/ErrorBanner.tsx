import { AlertCircle } from 'lucide-react'

interface ErrorBannerProps {
  title: string
  message: string
  onDismiss?: () => void
}

export function ErrorBanner({ title, message, onDismiss }: ErrorBannerProps) {
  return (
    <section
      aria-live="assertive"
      className="flex items-start justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3.5 text-[#BE123C]"
      role="alert"
    >
      <div className="flex items-start gap-3">
        <AlertCircle aria-hidden="true" className="mt-0.5 shrink-0" size={18} />
        <div>
          <h2 className="m-0 mb-1 text-sm font-bold">{title}</h2>
          <p className="m-0 text-sm leading-relaxed">{message}</p>
        </div>
      </div>
      {onDismiss && (
        <button
          aria-label="Dismiss error"
          className="min-h-11 shrink-0 rounded-md px-2 text-xs font-semibold underline underline-offset-4 hover:text-[#0B0D10]"
          onClick={onDismiss}
          type="button"
        >
          Dismiss
        </button>
      )}
    </section>
  )
}
