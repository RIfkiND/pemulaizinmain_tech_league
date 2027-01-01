import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'
import { ApiClientError, apiRequest } from '../../../lib/apiClient'
import { formatWibDateTime } from '../../../lib/formatters'
import {
  buildMockAiProviderTestResult,
  FALLBACK_GROQ_MODELS,
  PRIMARY_GEMINI_MODELS,
  type AiProviderConfigPayload,
  type AiProviderTestResult,
} from '../../../mocks/perlicaMocks'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Input } from '../../ui/Input'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'

const aiProviderSettingsSchema = z.object({
  primaryProvider: z.literal('google'),
  primaryModel: z.string().trim().min(1, 'Select a primary Gemini model.'),
  fallbackEnabled: z.boolean(),
  fallbackProvider: z.literal('groq'),
  fallbackModel: z.string().trim().min(1, 'Select a fallback Groq model.'),
  requestTimeoutSeconds: z
    .number({ message: 'Enter a valid timeout in seconds.' })
    .int('Timeout must be a whole number.')
    .min(5, 'Timeout must be at least 5 seconds.')
    .max(60, 'Timeout cannot exceed 60 seconds.'),
  maxSelfHealingRetries: z
    .number({ message: 'Enter a valid retry count.' })
    .int('Retry count must be a whole number.')
    .min(1, 'Self-Healing max retries must be at least 1.')
    .max(3, 'Self-Healing max retries cannot exceed 3.'),
})

type AiProviderSettingsFormValues = z.infer<typeof aiProviderSettingsSchema>

interface AiProviderSettingsFormProps {
  initialConfig: AiProviderConfigPayload | null
  canEdit: boolean
  activeRoleLabel: string
  isLoading?: boolean
}

interface Rfc7807BannerState {
  title: string
  message: string
}

function toRfc7807Banner(err: unknown, fallbackTitle: string): Rfc7807BannerState {
  if (err instanceof ApiClientError) {
    const title = err.problem?.title ?? `${fallbackTitle} (HTTP ${err.status})`
    const detail = err.problem?.detail ?? err.message
    return { title, message: detail }
  }
  return {
    title: fallbackTitle,
    message: err instanceof Error ? err.message : 'An unexpected error occurred.',
  }
}

export function AiProviderSettingsForm({
  initialConfig,
  canEdit,
  activeRoleLabel,
  isLoading = false,
}: AiProviderSettingsFormProps) {
  const [savedAt, setSavedAt] = useState<string | null>(initialConfig?.updatedAt ?? null)
  const [saveNotice, setSaveNotice] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)
  const [isTesting, setIsTesting] = useState(false)
  const [testResult, setTestResult] = useState<AiProviderTestResult | null>(null)
  const [rfcError, setRfcError] = useState<Rfc7807BannerState | null>(null)

  const {
    register,
    handleSubmit,
    getValues,
    control,
    formState: { errors, isDirty },
  } = useForm<AiProviderSettingsFormValues>({
    resolver: zodResolver(aiProviderSettingsSchema),
    defaultValues: {
      primaryProvider: initialConfig?.primaryProvider ?? 'google',
      primaryModel: initialConfig?.primaryModel ?? PRIMARY_GEMINI_MODELS[1],
      fallbackEnabled: initialConfig?.fallbackEnabled ?? true,
      fallbackProvider: initialConfig?.fallbackProvider ?? 'groq',
      fallbackModel: initialConfig?.fallbackModel ?? FALLBACK_GROQ_MODELS[0],
      requestTimeoutSeconds: initialConfig?.requestTimeoutSeconds ?? 25,
      maxSelfHealingRetries: initialConfig?.maxSelfHealingRetries ?? 2,
    },
  })

  const fallbackEnabled = useWatch({ control, name: 'fallbackEnabled' })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-44" label="Loading primary LLM provider settings" />
        <Skeleton className="h-40" label="Loading fallback provider settings" />
        <Skeleton className="h-36" label="Loading execution guardrails" />
      </div>
    )
  }

  if (!initialConfig) {
    return (
      <Card>
        <EmptyState
          description="AI provider configuration has not been initialized for this workspace. Contact your system administrator to provision server environment keys."
          title="AI provider settings unconfigured"
        />
      </Card>
    )
  }

  const hasMissingServerKey =
    !initialConfig.primaryKeyConfigured ||
    (fallbackEnabled && !initialConfig.fallbackKeyConfigured)

  async function onSubmit(values: AiProviderSettingsFormValues): Promise<void> {
    if (!canEdit) return

    setRfcError(null)
    setSaveNotice(null)
    setIsSaving(true)

    const payload: AiProviderConfigPayload = {
      ...values,
      primaryKeyConfigured: initialConfig?.primaryKeyConfigured ?? false,
      fallbackKeyConfigured: initialConfig?.fallbackKeyConfigured ?? false,
      updatedAt: new Date().toISOString(),
    }

    try {
      const response = await apiRequest<AiProviderConfigPayload>(
        '/api/v1/settings/ai-provider',
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
      )
      setSavedAt(response.data?.updatedAt ?? payload.updatedAt)
      setSaveNotice('Provider settings saved to workspace configuration.')
    } catch (err) {
      if (err instanceof ApiClientError && err.status >= 400 && err.status !== 404) {
        setRfcError(toRfc7807Banner(err, 'Failed to save AI provider settings'))
      } else {
        setSavedAt(payload.updatedAt)
        setSaveNotice('Provider settings saved in demo mode (no live backend connected).')
      }
    } finally {
      setIsSaving(false)
    }
  }

  async function handleTestConnection(): Promise<void> {
    setRfcError(null)
    setIsTesting(true)
    const values = getValues()

    try {
      const response = await apiRequest<AiProviderTestResult>(
        '/api/v1/settings/ai-provider/test',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(values),
        },
      )
      if (response.data) {
        setTestResult(response.data)
      } else {
        setTestResult(
          buildMockAiProviderTestResult({
            primaryModel: values.primaryModel,
            primaryKeyConfigured: initialConfig?.primaryKeyConfigured ?? false,
            fallbackEnabled: values.fallbackEnabled,
            fallbackModel: values.fallbackModel,
            fallbackKeyConfigured: initialConfig?.fallbackKeyConfigured ?? false,
          }),
        )
      }
    } catch (err) {
      if (err instanceof ApiClientError && err.status >= 400 && err.status !== 404) {
        setRfcError(toRfc7807Banner(err, 'Provider connection test failed'))
      } else {
        setTestResult(
          buildMockAiProviderTestResult({
            primaryModel: values.primaryModel,
            primaryKeyConfigured: initialConfig?.primaryKeyConfigured ?? false,
            fallbackEnabled: values.fallbackEnabled,
            fallbackModel: values.fallbackModel,
            fallbackKeyConfigured: initialConfig?.fallbackKeyConfigured ?? false,
          }),
        )
      }
    } finally {
      setIsTesting(false)
    }
  }

  return (
    <form className="space-y-6" noValidate onSubmit={handleSubmit(onSubmit)}>
      {rfcError && (
        <ErrorBanner
          message={rfcError.message}
          onDismiss={() => setRfcError(null)}
          title={rfcError.title}
        />
      )}

      {!canEdit && (
        <Card className="border-[var(--border)] bg-[var(--surface-muted)]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Read-only governance view
              </h2>
              <p className="text-sm text-[var(--text-secondary)]">
                Signed in as {activeRoleLabel}. Only Owner or Ops Manager can modify AI provider routing and guardrails.
              </p>
            </div>
            <Badge tone="info">View only</Badge>
          </div>
        </Card>
      )}

      {hasMissingServerKey && (
        <Card className="border-[var(--warning)] bg-[var(--warning-surface)]">
          <h2 className="text-sm font-semibold text-[var(--warning)]">
            Server API key configuration incomplete
          </h2>
          <p className="mt-1 text-sm text-[var(--text-primary)]">
            One or more enabled providers show Not Configured on the server. Provision the corresponding backend environment variable before running live AI categorization.
          </p>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Primary LLM Provider
              </p>
              <h2 className="mt-1 text-base font-semibold text-[var(--text-primary)]">
                Google Gemini
              </h2>
            </div>
            <Badge tone={initialConfig.primaryKeyConfigured ? 'positive' : 'warning'}>
              {initialConfig.primaryKeyConfigured ? 'Configured' : 'Not Configured'}
            </Badge>
          </div>

          <div className="space-y-4">
            <Select
              disabled={!canEdit || isSaving}
              id="ai-primary-provider"
              label="Primary provider"
              {...register('primaryProvider')}
            >
              <option value="google">Google Gemini</option>
            </Select>

            <div>
              <Select
                aria-invalid={errors.primaryModel ? 'true' : 'false'}
                disabled={!canEdit || isSaving}
                id="ai-primary-model"
                label="Primary Gemini model"
                {...register('primaryModel')}
              >
                {PRIMARY_GEMINI_MODELS.map((modelName) => (
                  <option key={modelName} value={modelName}>
                    {modelName}
                  </option>
                ))}
              </Select>
              {errors.primaryModel && (
                <p className="mt-1 text-xs text-[var(--critical)]" role="alert">
                  {errors.primaryModel.message}
                </p>
              )}
            </div>

            <p className="text-xs text-[var(--text-secondary)]">
              Server key status is read-only. Raw API keys are never stored or exposed in browser state.
            </p>
          </div>
        </Card>

        <Card>
          <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Low-Latency Fallback Provider
              </p>
              <h2 className="mt-1 text-base font-semibold text-[var(--text-primary)]">
                Groq Automatic Failover
              </h2>
            </div>
            <Badge tone={initialConfig.fallbackKeyConfigured ? 'positive' : 'warning'}>
              {initialConfig.fallbackKeyConfigured ? 'Configured' : 'Not Configured'}
            </Badge>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between gap-3 rounded-md border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2.5">
              <div>
                <label
                  className="text-sm font-medium text-[var(--text-primary)]"
                  htmlFor="ai-fallback-enabled"
                >
                  Enable automatic fallback
                </label>
                <p className="text-xs text-[var(--text-secondary)]">
                  Route to Groq if Gemini times out or hits rate limits.
                </p>
              </div>
              <input
                className="h-4 w-4 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus)]"
                disabled={!canEdit || isSaving}
                id="ai-fallback-enabled"
                role="switch"
                type="checkbox"
                {...register('fallbackEnabled')}
              />
            </div>

            <Select
              disabled={!canEdit || isSaving || !fallbackEnabled}
              id="ai-fallback-provider"
              label="Fallback provider"
              {...register('fallbackProvider')}
            >
              <option value="groq">Groq</option>
            </Select>

            <div>
              <Select
                aria-invalid={errors.fallbackModel ? 'true' : 'false'}
                disabled={!canEdit || isSaving || !fallbackEnabled}
                id="ai-fallback-model"
                label="Fallback Groq model"
                {...register('fallbackModel')}
              >
                {FALLBACK_GROQ_MODELS.map((modelName) => (
                  <option key={modelName} value={modelName}>
                    {modelName}
                  </option>
                ))}
              </Select>
              {errors.fallbackModel && (
                <p className="mt-1 text-xs text-[var(--critical)]" role="alert">
                  {errors.fallbackModel.message}
                </p>
              )}
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Execution Guardrails
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              Bounded timeout and retry limits keep worker memory usage safe within Render&apos;s 512 MB RAM ceiling.
            </p>
          </div>
          {savedAt && (
            <span className="text-xs tabular-nums text-[var(--text-muted)]">
              Last saved: {formatWibDateTime(savedAt)}
            </span>
          )}
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <Input
              aria-invalid={errors.requestTimeoutSeconds ? 'true' : 'false'}
              className="tabular-nums"
              disabled={!canEdit || isSaving}
              hint="Allowed range: 5 to 60 seconds. Prevents stalled LLM calls from holding Render 512 MB RAM worker threads."
              id="ai-request-timeout"
              label="Request timeout (seconds)"
              max={60}
              min={5}
              step={1}
              type="number"
              {...register('requestTimeoutSeconds', { valueAsNumber: true })}
            />
            {errors.requestTimeoutSeconds && (
              <p className="mt-1 text-xs text-[var(--critical)]" role="alert">
                {errors.requestTimeoutSeconds.message}
              </p>
            )}
          </div>

          <div>
            <Input
              aria-invalid={errors.maxSelfHealingRetries ? 'true' : 'false'}
              className="tabular-nums"
              disabled={!canEdit || isSaving}
              hint="Allowed range: 1 to 3 retries. Caps Self-Healing repair loops to protect Render 512 MB RAM."
              id="ai-max-retries"
              label="Self-Healing max retries"
              max={3}
              min={1}
              step={1}
              type="number"
              {...register('maxSelfHealingRetries', { valueAsNumber: true })}
            />
            {errors.maxSelfHealingRetries && (
              <p className="mt-1 text-xs text-[var(--critical)]" role="alert">
                {errors.maxSelfHealingRetries.message}
              </p>
            )}
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4">
          <div className="text-sm text-[var(--text-secondary)]" aria-live="polite">
            {saveNotice ?? (isDirty ? 'Unsaved changes ready to apply.' : 'Settings up to date.')}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={isTesting || isSaving}
              onClick={handleTestConnection}
              variant="secondary"
            >
              {isTesting ? 'Testing connection...' : 'Test Provider Connection'}
            </Button>
            <Button
              disabled={!canEdit || isSaving}
              type="submit"
              variant="primary"
            >
              {isSaving ? 'Saving...' : 'Save Provider Settings'}
            </Button>
          </div>
        </div>
      </Card>

      {testResult && (
        <Card aria-live="polite">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Provider Connection Probe
              </h2>
              <p className="text-xs tabular-nums text-[var(--text-secondary)]">
                Checked at {formatWibDateTime(testResult.checkedAt)}
              </p>
            </div>
            <Badge
              tone={
                testResult.primary.reachable &&
                (!testResult.fallback.enabled || testResult.fallback.reachable)
                  ? 'positive'
                  : 'warning'
              }
            >
              Probe complete
            </Badge>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-md border border-[var(--border)] bg-[var(--surface-muted)] p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">
                  {testResult.primary.provider} ({testResult.primary.model})
                </span>
                <Badge tone={testResult.primary.reachable ? 'positive' : 'critical'}>
                  {testResult.primary.reachable ? 'Reachable' : 'Unreachable'}
                </Badge>
              </div>
              <p className="mt-1 text-xs tabular-nums text-[var(--text-secondary)]">
                Latency: {testResult.primary.latencyMs} ms
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {testResult.primary.message}
              </p>
            </div>

            <div className="rounded-md border border-[var(--border)] bg-[var(--surface-muted)] p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">
                  {testResult.fallback.provider} ({testResult.fallback.model})
                </span>
                <Badge
                  tone={
                    !testResult.fallback.enabled
                      ? 'neutral'
                      : testResult.fallback.reachable
                        ? 'positive'
                        : 'critical'
                  }
                >
                  {!testResult.fallback.enabled
                    ? 'Disabled'
                    : testResult.fallback.reachable
                      ? 'Reachable'
                      : 'Unreachable'}
                </Badge>
              </div>
              <p className="mt-1 text-xs tabular-nums text-[var(--text-secondary)]">
                Latency: {testResult.fallback.latencyMs} ms
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {testResult.fallback.message}
              </p>
            </div>
          </div>
        </Card>
      )}
    </form>
  )
}
