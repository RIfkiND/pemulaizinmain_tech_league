import { useMemo, useState } from 'react'
import { formatIdrCurrency, formatWibDateTime } from '../../../lib/formatters'
import type { JournalEntryGroup } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { MoneyCell } from '../../shared/MoneyCell'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Input } from '../../ui/Input'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'

interface JournalLedgerSectionProps {
  entries: JournalEntryGroup[]
}

export function JournalLedgerSection({ entries }: JournalLedgerSectionProps) {
  const [postingFilter, setPostingFilter] = useState<'all' | 'posted' | 'pending'>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const filteredEntries = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return entries.filter((entry) => {
      if (postingFilter === 'posted' && !entry.postedAt) return false
      if (postingFilter === 'pending' && entry.postedAt) return false
      if (!query) return true
      const matchHeader =
        entry.description.toLowerCase().includes(query) ||
        (entry.reference ?? '').toLowerCase().includes(query)
      const matchLines = entry.lines.some(
        (line) =>
          line.accountCode.toLowerCase().includes(query) ||
          line.accountName.toLowerCase().includes(query),
      )
      return matchHeader || matchLines
    })
  }, [entries, postingFilter, searchQuery])

  const ledgerTotals = useMemo(() => {
    let debit = 0
    let credit = 0
    for (const entry of filteredEntries) {
      for (const line of entry.lines) {
        debit += line.debit
        credit += line.credit
      }
    }
    return { debit, credit }
  }, [filteredEntries])

  function handleResetFilters(): void {
    setError(null)
    setPostingFilter('all')
    setSearchQuery('')
    setIsLoading(true)
    window.setTimeout(() => setIsLoading(false), 250)
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <Input
          id="ledger-search"
          label="Search reference or account"
          onChange={(event) => setSearchQuery(event.currentTarget.value)}
          placeholder="e.g. INV-2026-1842 or 5203"
          value={searchQuery}
        />
        <Select
          id="ledger-posting-filter"
          label="Posting status"
          onChange={(event) =>
            setPostingFilter(event.currentTarget.value as 'all' | 'posted' | 'pending')
          }
          value={postingFilter}
        >
          <option value="all">All journal entries ({entries.length})</option>
          <option value="posted">Posted to general ledger</option>
          <option value="pending">Pending approval</option>
        </Select>
        <div className="flex items-end">
          <Button onClick={handleResetFilters} variant="secondary">
            Reset filters
          </Button>
        </div>
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Could not load journal ledger"
        />
      )}

      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24" label="Loading journal summary" />
          <Skeleton className="h-44" label="Loading double-entry lines" />
        </div>
      ) : filteredEntries.length === 0 ? (
        <Card>
          <EmptyState
            action={
              <Button onClick={handleResetFilters} variant="secondary">
                Clear ledger filters
              </Button>
            }
            description="No double-entry journal groups match your search or posting status filter."
            title="No matching journal entries"
          />
        </Card>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Total Debit
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(ledgerTotals.debit)}
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Total Credit
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(ledgerTotals.credit)}
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Trial Balance Check
              </p>
              <div className="mt-2 flex items-center gap-2">
                <Badge
                  tone={ledgerTotals.debit === ledgerTotals.credit ? 'positive' : 'critical'}
                >
                  {ledgerTotals.debit === ledgerTotals.credit ? 'Balanced' : 'Out of balance'}
                </Badge>
                <span className="text-sm tabular-nums text-[var(--text-secondary)]">
                  Variance: {formatIdrCurrency(ledgerTotals.debit - ledgerTotals.credit)}
                </span>
              </div>
            </Card>
          </div>

          <div className="space-y-4">
            {filteredEntries.map((entry) => {
              const entryDebit = entry.lines.reduce((sum, line) => sum + line.debit, 0)
              const entryCredit = entry.lines.reduce((sum, line) => sum + line.credit, 0)
              const isBalanced = entryDebit === entryCredit

              return (
                <Card key={entry.id}>
                  <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-[var(--text-muted)]">
                          {entry.reference ?? entry.id}
                        </span>
                        <Badge tone={entry.postedAt ? 'positive' : 'warning'}>
                          {entry.postedAt ? 'Posted' : 'Pending approval'}
                        </Badge>
                        <Badge tone={isBalanced ? 'positive' : 'critical'}>
                          {isBalanced ? 'Balanced' : 'Imbalanced'}
                        </Badge>
                      </div>
                      <h2 className="mt-1 text-base font-semibold text-[var(--text-primary)]">
                        {entry.description}
                      </h2>
                    </div>
                    <p className="text-xs tabular-nums text-[var(--text-secondary)]">
                      {entry.postedAt
                        ? `Posted ${formatWibDateTime(entry.postedAt)}`
                        : `Entry date ${entry.entryDate}`}
                    </p>
                  </div>

                  <Table caption={`Journal lines for ${entry.reference ?? entry.id}`}>
                    <thead>
                      <tr>
                        <th scope="col">Account Code</th>
                        <th scope="col">Account Name</th>
                        <th scope="col">Memo</th>
                        <th scope="col">Debit</th>
                        <th scope="col">Credit</th>
                      </tr>
                    </thead>
                    <tbody>
                      {entry.lines.map((line) => (
                        <tr key={line.id}>
                          <td className="font-mono text-xs text-[var(--text-secondary)]">
                            {line.accountCode}
                          </td>
                          <td className="font-medium text-[var(--text-primary)]">
                            {line.accountName}
                          </td>
                          <td className="text-sm text-[var(--text-secondary)]">
                            {line.memo ?? '-'}
                          </td>
                          <MoneyCell amount={line.debit} />
                          <MoneyCell amount={line.credit} />
                        </tr>
                      ))}
                      <tr>
                        <td className="font-semibold text-[var(--text-primary)]" colSpan={3}>
                          Entry Total
                        </td>
                        <MoneyCell amount={entryDebit} className="font-semibold" />
                        <MoneyCell amount={entryCredit} className="font-semibold" />
                      </tr>
                    </tbody>
                  </Table>
                </Card>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}
