import { useEffect, useState } from 'react'
import { API_BASE_URL } from '../lib/supabaseClient'

export interface LiveTraceEvent {
  run_id: string
  seq: number
  timestamp: string
  agent: 'data_engineer' | 'economist' | 'business_advisor' | 'orchestrator'
  event_type:
    | 'step_started'
    | 'tool_called'
    | 'tool_result'
    | 'self_heal_retry'
    | 'pending_action_created'
    | 'fallback_triggered'
    | 'run_completed'
    | 'run_failed'
  summary: string
  metadata: Record<string, unknown>
}

interface UseAgentTraceStreamResult {
  events: LiveTraceEvent[]
  isStreaming: boolean
  streamError: string | null
}

const STREAM_EVENT_TYPES: LiveTraceEvent['event_type'][] = [
  'step_started',
  'tool_called',
  'tool_result',
  'self_heal_retry',
  'pending_action_created',
  'fallback_triggered',
  'run_completed',
  'run_failed',
]

/**
 * Subscribe to live PERLICA Glass-Box SSE trace events for a given run_id.
 */
export function useAgentTraceStream(
  runId: string | null,
  accessToken: string | null,
  initialEvents: LiveTraceEvent[] = [],
): UseAgentTraceStreamResult {
  const [streamEvents, setStreamEvents] = useState<LiveTraceEvent[]>([])
  const [isStreaming, setIsStreaming] = useState(false)
  const [streamError, setStreamError] = useState<string | null>(null)

  useEffect(() => {
    if (!runId || !accessToken) {
      return
    }

    const url = new URL(`${API_BASE_URL}/agent/runs/${encodeURIComponent(runId)}/stream`)
    url.searchParams.set('token', accessToken)

    const source = new EventSource(url.toString())
    let closed = false

    const handleEvent = (rawEvent: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(rawEvent.data) as LiveTraceEvent
        setStreamEvents((prev) => {
          if (prev.some((e) => e.seq === parsed.seq)) return prev
          return [...prev, parsed].sort((a, b) => a.seq - b.seq)
        })
        if (parsed.event_type === 'run_completed' || parsed.event_type === 'run_failed') {
          closed = true
          setIsStreaming(false)
          source.close()
        }
      } catch {
        // Ignore malformed SSE frames cleanly
      }
    }

    source.onopen = () => {
      if (!closed) {
        setIsStreaming(true)
        setStreamError(null)
      }
    }

    for (const evtType of STREAM_EVENT_TYPES) {
      source.addEventListener(evtType, handleEvent as EventListener)
    }

    source.onerror = () => {
      if (!closed) {
        setIsStreaming(false)
        setStreamError('Trace stream disconnected.')
        source.close()
      }
    }

    return () => {
      closed = true
      source.close()
    }
  }, [runId, accessToken])

  const merged = streamEvents.length > 0 ? streamEvents : initialEvents
  return { events: merged, isStreaming, streamError }
}
