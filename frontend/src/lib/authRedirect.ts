/** Known internal workspace destinations allowed after sign-in. */
export const ALLOWED_INTERNAL_PATHS: ReadonlySet<string> = new Set([
  '/overview',
  '/transactions',
  '/ai-ops',
  '/what-if',
  '/approvals',
  '/ledger',
  '/audit',
  '/settings',
])

/**
 * Validate a post-login redirect target so open redirects (external URLs,
 * protocol-relative URLs, javascript: URIs, or unknown paths) are rejected.
 */
export function sanitizeInternalRedirect(
  candidate: string | null | undefined,
  fallback = '/overview',
): string {
  if (!candidate) return fallback
  const trimmed = candidate.trim()
  if (!trimmed.startsWith('/') || trimmed.startsWith('//')) {
    return fallback
  }

  try {
    const parsed = new URL(trimmed, 'https://perlica.local')
    if (parsed.origin !== 'https://perlica.local') {
      return fallback
    }
    if (!ALLOWED_INTERNAL_PATHS.has(parsed.pathname)) {
      return fallback
    }
    return `${parsed.pathname}${parsed.search}${parsed.hash}`
  } catch {
    return fallback
  }
}
