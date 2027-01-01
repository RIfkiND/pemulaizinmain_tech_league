import { useId, useState, type KeyboardEvent, type ReactNode } from 'react'
import { cn } from '../../lib/cn'

export interface TabItem {
  label: string
  content: ReactNode
}

interface TabsProps {
  items: TabItem[]
  label: string
  className?: string
}

export function Tabs({ items, label, className }: TabsProps) {
  const id = useId()
  const [activeIndex, setActiveIndex] = useState(0)

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>): void {
    let nextIndex = activeIndex
    if (event.key === 'ArrowRight') nextIndex = (activeIndex + 1) % items.length
    if (event.key === 'ArrowLeft') {
      nextIndex = (activeIndex - 1 + items.length) % items.length
    }
    if (event.key === 'Home') nextIndex = 0
    if (event.key === 'End') nextIndex = items.length - 1
    if (nextIndex !== activeIndex) {
      event.preventDefault()
      setActiveIndex(nextIndex)
      document.getElementById(`${id}-tab-${nextIndex}`)?.focus()
    }
  }

  return (
    <div className={cn('min-w-0', className)}>
      <div
        aria-label={label}
        className="flex gap-1.5 overflow-x-auto border-b border-[var(--border-subtle)]"
        role="tablist"
      >
        {items.map((item, index) => (
          <button
            aria-controls={`${id}-panel-${index}`}
            aria-selected={activeIndex === index}
            className={cn(
              'min-h-11 whitespace-nowrap border-b-2 px-3.5 py-2.5 text-sm transition-[color,background-color,border-color] duration-150',
              activeIndex === index
                ? 'border-[var(--pixel-blue)] font-semibold text-[var(--color-link)]'
                : 'border-transparent text-[var(--text-secondary)] hover:bg-[var(--color-primary-soft)] hover:text-[var(--text-primary)]',
            )}
            id={`${id}-tab-${index}`}
            key={item.label}
            onClick={() => setActiveIndex(index)}
            onKeyDown={handleKeyDown}
            role="tab"
            tabIndex={activeIndex === index ? 0 : -1}
            type="button"
          >
            {item.label}
          </button>
        ))}
      </div>
      <section
        aria-labelledby={`${id}-tab-${activeIndex}`}
        className="py-5"
        id={`${id}-panel-${activeIndex}`}
        role="tabpanel"
        tabIndex={0}
      >
        {items[activeIndex]?.content}
      </section>
    </div>
  )
}
