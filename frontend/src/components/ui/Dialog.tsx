import { useEffect, useId, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'
import { Button } from './Button'

interface DialogProps {
  open: boolean
  title: string
  onOpenChange: (open: boolean) => void
  children: ReactNode
}

export function Dialog({
  open,
  title,
  onOpenChange,
  children,
}: DialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return

    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      aria-labelledby={titleId}
      className="max-h-[min(80vh,720px)] w-[min(520px,calc(100vw-32px))] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0 text-[var(--text-primary)] backdrop:bg-[#0B0D10]/55"
      onCancel={(event) => {
        event.preventDefault()
        onOpenChange(false)
      }}
      onClick={(event) => {
        if (event.target === dialogRef.current) onOpenChange(false)
      }}
      ref={dialogRef}
    >
      <header className="flex items-center justify-between gap-4 border-b border-[var(--border-subtle)] px-5 py-4">
        <h2 className="m-0 text-lg font-bold tracking-tight" id={titleId}>
          {title}
        </h2>
        <Button
          aria-label="Close dialog"
          className="w-11 min-w-11 p-0"
          onClick={() => onOpenChange(false)}
          variant="quiet"
        >
          <X aria-hidden="true" size={18} />
        </Button>
      </header>
      <div className="p-5">{children}</div>
    </dialog>
  )
}
