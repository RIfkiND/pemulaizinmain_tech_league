import { formatIdrCurrency } from '../../lib/formatters'
import { cn } from '../../lib/cn'

interface MoneyCellProps {
  amount: number
  className?: string
}

export function MoneyCell({ amount, className }: MoneyCellProps) {
  return (
    <td
      className={cn(
        'whitespace-nowrap text-right font-semibold tabular-nums text-[var(--text-primary)]',
        className,
      )}
    >
      {formatIdrCurrency(amount)}
    </td>
  )
}
