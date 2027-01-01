-- Migration: 0002_ai_providers.sql
-- Multi-AI provider management with app-layer AES-256-GCM encrypted keys,
-- HMAC-SHA256 keyed fingerprints, cooldown/status tracking, and strict RLS.

CREATE TABLE IF NOT EXISTS public.ai_providers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  provider_type TEXT NOT NULL,
  model_name TEXT NOT NULL,
  base_url TEXT,
  api_key_encrypted TEXT,
  api_key_hash TEXT,
  api_key_hint TEXT,
  key_version SMALLINT NOT NULL DEFAULT 1,
  env_var_name TEXT,
  priority INTEGER NOT NULL DEFAULT 100,
  is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  status TEXT NOT NULL DEFAULT 'UNCONFIGURED',
  failure_count INTEGER NOT NULL DEFAULT 0,
  cooldown_until TIMESTAMPTZ,
  last_error TEXT,
  last_error_at TIMESTAMPTZ,
  last_used_at TIMESTAMPTZ,
  last_verified_at TIMESTAMPTZ,
  updated_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  CONSTRAINT ai_providers_slug_non_empty CHECK (btrim(slug) <> ''),
  CONSTRAINT ai_providers_provider_type_chk CHECK (
    provider_type IN ('gemini', 'groq', 'openai_compatible')
  ),
  CONSTRAINT ai_providers_openai_base_url_chk CHECK (
    provider_type <> 'openai_compatible' OR (base_url IS NOT NULL AND btrim(base_url) <> '')
  ),
  CONSTRAINT ai_providers_encrypted_key_non_empty_chk CHECK (
    api_key_encrypted IS NULL OR btrim(api_key_encrypted) <> ''
  ),
  CONSTRAINT ai_providers_key_hash_hex64_chk CHECK (
    api_key_hash IS NULL OR api_key_hash ~ '^[0-9a-f]{64}$'
  ),
  CONSTRAINT ai_providers_priority_min_chk CHECK (priority >= 1),
  CONSTRAINT ai_providers_status_chk CHECK (
    status IN (
      'AVAILABLE',
      'UNCONFIGURED',
      'RATE_LIMITED',
      'EXHAUSTED',
      'INVALID_KEY',
      'ERROR',
      'DISABLED'
    )
  )
);

-- Partial index for active provider routing order
CREATE INDEX IF NOT EXISTS idx_ai_providers_active_order
  ON public.ai_providers (priority ASC, created_at ASC)
  WHERE is_enabled = TRUE;

-- Non-unique partial index for key fingerprint lookups (multiple models may share one account key)
CREATE INDEX IF NOT EXISTS idx_ai_providers_key_hash
  ON public.ai_providers (api_key_hash)
  WHERE api_key_hash IS NOT NULL;

-- Dedicated updated_at trigger function to avoid colliding with other table triggers
CREATE OR REPLACE FUNCTION public.set_ai_providers_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at := NOW();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_ai_providers_updated_at ON public.ai_providers;
CREATE TRIGGER trg_ai_providers_updated_at
  BEFORE UPDATE ON public.ai_providers
  FOR EACH ROW
  EXECUTE FUNCTION public.set_ai_providers_updated_at();

-- Strict Row Level Security: only backend service_role may read/write encrypted keys
ALTER TABLE public.ai_providers ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.ai_providers FROM anon, authenticated;
GRANT ALL ON TABLE public.ai_providers TO service_role;

-- Idempotent default provider seed rows (starting as UNCONFIGURED)
INSERT INTO public.ai_providers (
  slug,
  display_name,
  provider_type,
  model_name,
  base_url,
  env_var_name,
  priority,
  is_enabled,
  status
)
VALUES
  (
    'gemini-primary',
    'Google Gemini 3.5 Flash-Lite',
    'gemini',
    'gemini-3.5-flash-lite',
    NULL,
    'GEMINI_API_KEY',
    10,
    TRUE,
    'UNCONFIGURED'
  ),
  (
    'groq-fallback',
    'Groq OpenAI GPT-OSS 120B',
    'groq',
    'openai/gpt-oss-120b',
    NULL,
    'GROQ_API_KEY',
    20,
    TRUE,
    'UNCONFIGURED'
  )
ON CONFLICT (slug) DO NOTHING;
