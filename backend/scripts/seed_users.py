"""Idempotent local PostgreSQL user & RBAC seeder for PERLICA.

Seeds the 4 competition demo personas into `auth.users`, `public.users`, and
`public.user_roles`, and prints ready-to-use HS256 Bearer tokens for Swagger UI
(`/docs`) and API testing.

Usage:
    python -m scripts.seed_users
    python -m scripts.seed_users --tokens-only

WARNING: Run ONLY against local Postgres (with `00_supabase_shim.sql`), never
against Supabase Cloud (`auth.users` in Cloud is managed by Supabase Auth).
"""

from __future__ import annotations

import argparse
import asyncio
import time
from dataclasses import dataclass
from uuid import UUID

import asyncpg
import jwt

from app.config import get_settings
from app.features.auth.schemas import RoleCode


@dataclass(frozen=True, slots=True)
class DemoUserSpec:
    user_id: UUID
    full_name: str
    email: str
    role: RoleCode


DEMO_USERS: tuple[DemoUserSpec, ...] = (
    DemoUserSpec(
        user_id=UUID("11111111-1111-4111-8111-111111111101"),
        full_name="H. Budi Santoso",
        email="budi.owner@berkahjaya.id",
        role="owner",
    ),
    DemoUserSpec(
        user_id=UUID("11111111-1111-4111-8111-111111111102"),
        full_name="Rina Kartika",
        email="rina.ops@berkahjaya.id",
        role="ops_manager",
    ),
    DemoUserSpec(
        user_id=UUID("11111111-1111-4111-8111-111111111103"),
        full_name="Sari Rahmawati",
        email="sari.finance@berkahjaya.id",
        role="finance_staff",
    ),
    DemoUserSpec(
        user_id=UUID("11111111-1111-4111-8111-111111111104"),
        full_name="Dimas Pratama",
        email="dimas.field@berkahjaya.id",
        role="field_staff",
    ),
)


def mint_demo_jwt(
    spec: DemoUserSpec,
    secret: str,
    *,
    audience: str = "authenticated",
    ttl_seconds: int = 7 * 24 * 3600,
) -> str:
    """Create an HS256 Supabase-compatible JWT for local development and testing."""
    now = int(time.time())
    payload = {
        "sub": str(spec.user_id),
        "email": spec.email,
        "full_name": spec.full_name,
        "aud": audience,
        "role": "authenticated",
        "app_role": spec.role,
        "user_metadata": {"full_name": spec.full_name},
        "iat": now,
        "exp": now + ttl_seconds,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


async def seed_database(database_url: str) -> None:
    """Idempotently upsert the 4 demo users and their exact RBAC roles in local Postgres."""
    conn = await asyncpg.connect(database_url)
    try:
        async with conn.transaction():
            for spec in DEMO_USERS:
                await conn.execute(
                    """
                    INSERT INTO auth.users (id, email, raw_user_meta_data)
                    VALUES ($1, $2, jsonb_build_object('full_name', $3::text))
                    ON CONFLICT (id) DO UPDATE SET
                      email = EXCLUDED.email,
                      raw_user_meta_data = EXCLUDED.raw_user_meta_data
                    """,
                    spec.user_id,
                    spec.email,
                    spec.full_name,
                )
                await conn.execute(
                    """
                    INSERT INTO public.users (id, full_name, email)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (id) DO UPDATE SET
                      full_name = EXCLUDED.full_name,
                      email = EXCLUDED.email,
                      updated_at = now()
                    """,
                    spec.user_id,
                    spec.full_name,
                    spec.email,
                )
                # Replace default trigger role ('field_staff') with the persona's exact role
                await conn.execute(
                    "DELETE FROM public.user_roles WHERE user_id = $1 AND role_code <> $2",
                    spec.user_id,
                    spec.role,
                )
                await conn.execute(
                    """
                    INSERT INTO public.user_roles (user_id, role_code)
                    VALUES ($1, $2)
                    ON CONFLICT (user_id, role_code) DO NOTHING
                    """,
                    spec.user_id,
                    spec.role,
                )
    finally:
        await conn.close()


async def run(tokens_only: bool = False) -> None:
    settings = get_settings()
    secret = (
        settings.supabase_jwt_secret.get_secret_value()
        if settings.supabase_jwt_secret is not None
        else ""
    )
    if not secret:
        raise SystemExit(
            "SUPABASE_JWT_SECRET must be set in .env (min 32 characters) to mint local demo JWTs."
        )

    if not tokens_only:
        await seed_database(settings.database_url)
        print(f"Seeded {len(DEMO_USERS)} PERLICA demo users into {settings.database_url}\n")

    print("=== PERLICA Local Demo Bearer Tokens (7-day expiry) ===")
    for spec in DEMO_USERS:
        token = mint_demo_jwt(spec, secret, audience=settings.supabase_jwt_audience)
        print(f"[{spec.role}] {spec.full_name} <{spec.email}>")
        print(f"Authorization: Bearer {token}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PERLICA local demo users and print JWTs.")
    parser.add_argument(
        "--tokens-only",
        action="store_true",
        help="Print signed HS256 demo JWTs without connecting to PostgreSQL.",
    )
    args = parser.parse_args()
    asyncio.run(run(tokens_only=args.tokens_only))


if __name__ == "__main__":
    main()
