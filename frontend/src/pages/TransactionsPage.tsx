import { useState, type ChangeEvent } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/shared/EmptyState'
import { ErrorBanner } from '../components/shared/ErrorBanner'
import { PageHeader } from '../components/shared/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { Input } from '../components/ui/Input'
import { Button } from '../components/ui/Button'
import { buttonStyles } from '../lib/buttonStyles'
import { Card } from '../components/ui/Card'

interface CsvPreview {
  fileName: string
  headers: string[]
}

function readCsvHeaders(text: string): string[] {
  let record = ''
  let quoted = false
  let index = 0

  while (index < text.length) {
    const character = text[index]
    if (character === '"' && text[index + 1] === '"' && quoted) {
      record += '""'
      index += 2
      continue
    }
    if (character === '"') quoted = !quoted
    if ((character === '\n' || character === '\r') && !quoted) break
    record += character
    index += 1
  }

  if (quoted) throw new Error('The CSV header has an unmatched quotation mark.')

  const fields: string[] = []
  let field = ''
  quoted = false
  for (let cursor = 0; cursor < record.length; cursor += 1) {
    const character = record[cursor]
    if (character === '"' && record[cursor + 1] === '"' && quoted) {
      field += '"'
      cursor += 1
    } else if (character === '"') {
      quoted = !quoted
    } else if (character === ',' && !quoted) {
      fields.push(field.trim())
      field = ''
    } else {
      field += character
    }
  }
  fields.push(field.trim())

  return fields.filter(Boolean)
}

export function TransactionsPage() {
  const [preview, setPreview] = useState<CsvPreview | null>(null)
  const [isReading, setIsReading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>): Promise<void> {
    const file = event.currentTarget.files?.[0]
    if (!file) return
    event.currentTarget.value = ''

    setError(null)
    setPreview(null)
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setError('Choose a CSV file to check its header row.')
      return
    }

    setIsReading(true)
    try {
      const text = await file.text()
      const headers = readCsvHeaders(text)
      if (headers.length === 0) {
        setError('The selected file does not contain a readable header row.')
        return
      }
      setPreview({ fileName: file.name, headers })
    } catch (fileError) {
      setError(
        fileError instanceof Error
          ? fileError.message
          : 'The selected file could not be read.',
      )
    } finally {
      setIsReading(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-5xl">
      <PageHeader
        description="Check a transaction file before connecting it to a governed import workflow."
        eyebrow="Records"
        title="Transactions"
      />
      <Card className="grid gap-5">
        <div>
          <h2 className="m-0 text-lg font-bold text-[var(--text-primary)]">
            Check a CSV header
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
            This local preview reads only the first row. It does not upload, save, or
            import the file.
          </p>
        </div>
        <Input
          accept=".csv,text/csv"
          id="transaction-csv"
          label="CSV file to check"
          name="transaction-csv"
          onChange={handleFileChange}
          type="file"
        />
        {isReading && <Skeleton className="max-w-md" label="Reading CSV file" />}
        {error && (
          <ErrorBanner
            message={error}
            onDismiss={() => setError(null)}
            title="File could not be checked"
          />
        )}
        {preview ? (
          <section
            aria-live="polite"
            className="border-t border-[var(--border-subtle)] pt-5"
          >
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="m-0 mb-1.5 font-[var(--font-mono)] text-xs font-medium text-[#006BB8]">
                  Local header check
                </p>
                <h3 className="m-0 break-all text-base font-bold text-[var(--text-primary)]">
                  {preview.fileName}
                </h3>
              </div>
              <Button onClick={() => setPreview(null)} variant="quiet">
                Clear preview
              </Button>
            </div>
            <ul
              aria-label="CSV column names"
              className="mt-4 flex list-none flex-wrap gap-2 p-0"
            >
              {preview.headers.map((header, index) => (
                <li
                  className="max-w-full break-all rounded-md border border-[#BCE6FF] bg-[var(--color-primary-soft)] px-2.5 py-1.5 font-[var(--font-mono)] text-xs text-[#006BB8]"
                  key={`${header}-${index}`}
                >
                  {header}
                </li>
              ))}
            </ul>
          </section>
        ) : (
          !isReading &&
          !error && (
            <EmptyState
              description="No transaction records are connected. Select a CSV to inspect its column names in this browser."
              title="No transactions to review"
              action={
                <Link className={buttonStyles('secondary')} to="/ai-ops">
                  View AI operations
                </Link>
              }
            />
          )
        )}
      </Card>
    </div>
  )
}
