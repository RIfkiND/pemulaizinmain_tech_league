"""Authentication, OAuth callback exchange, and RBAC resolution service for PERLICA."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
import jwt

from app.config import Database, Settings
from app.errors import BadRequest, Unauthorized
from app.features.auth.jwt import Principal, TokenVerifier
from app.features.auth.repository import (
    AuthRepository,
    InMemoryAuthRepository,
    PostgresAuthRepository,
    StoredUserRecord,
)
from app.features.auth.schemas import (
    AuthenticatedUser,
    OAuthCallbackOut,
    PermissionsSummary,
    SupabaseTokenResponse,
    UserProfileOut,
)


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


class AuthService:
    """Resolves verified JWT principals into RBAC-aware user profiles and handles OAuth."""

    def __init__(
        self,
        database: Database | None,
        settings: Settings,
        repository: AuthRepository | None = None,
    ) -> None:
        self.database = database
        self.settings = settings
        if repository is not None:
            self.repository = repository
        elif database is not None and database.pool is not None:
            self.repository = PostgresAuthRepository(database)
        else:
            self.repository = InMemoryAuthRepository()

    async def resolve_user(self, principal: Principal) -> AuthenticatedUser:
        record = await self.repository.get_or_sync_user(principal.user_id, principal.claims)
        permissions = PermissionsSummary.from_roles(record.roles)
        return AuthenticatedUser(
            user_id=record.user_id,
            email=record.email,
            full_name=record.full_name,
            roles=record.roles,
            permissions=permissions,
            claims=principal.claims,
        )

    async def current_profile(
        self,
        principal: Principal,
        *,
        workspace_repo: Any | None = None,
    ) -> UserProfileOut:
        record: StoredUserRecord = await self.repository.get_or_sync_user(
            principal.user_id,
            principal.claims,
        )
        if workspace_repo is None:
            return self._record_to_profile(record)

        workspace = await workspace_repo.get_workspace()
        roles = list(record.roles)
        has_operational_role = any(r != "user" for r in roles)

        if workspace is None:
            needs_setup = not has_operational_role
            permissions = (
                PermissionsSummary.empty()
                if needs_setup
                else PermissionsSummary.from_roles(roles)
            )
            primary = roles[0] if roles else None
            return UserProfileOut(
                id=record.user_id,
                email=record.email,
                full_name=record.full_name,
                role=primary,
                primary_role=primary,
                roles=roles,
                permissions=permissions,
                workspace=None,
                needs_workspace_setup=needs_setup,
                can_create_workspace=needs_setup,
                pending_invitations=[],
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

        if not roles:
            roles = await workspace_repo.ensure_default_user_role(record.user_id)

        email_verified = principal.claims.get("email_verified") is not False
        meta = principal.claims.get("user_metadata")
        if isinstance(meta, dict) and meta.get("email_verified") is False:
            email_verified = False

        pending_invitations = (
            await workspace_repo.list_pending_invitations_for_email(record.email)
            if email_verified
            else []
        )
        primary = roles[0] if roles else None
        return UserProfileOut(
            id=record.user_id,
            email=record.email,
            full_name=record.full_name,
            role=primary,
            primary_role=primary,
            roles=roles,
            permissions=PermissionsSummary.from_roles(roles),
            workspace=workspace,
            needs_workspace_setup=False,
            can_create_workspace=False,
            pending_invitations=pending_invitations,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    def authorization_url(self, provider: str) -> tuple[str, str]:
        if not self.settings.supabase_url or not self.settings.supabase_anon_key.get_secret_value():
            raise BadRequest("SUPABASE_URL and SUPABASE_ANON_KEY must be configured")

        normalized = provider.strip().lower()
        if normalized not in self.settings.supabase_oauth_providers_list:
            raise BadRequest(f"OAuth provider '{normalized}' is not allowed")

        state_secret = self.settings.supabase_oauth_state_secret
        redirect_url = self.settings.supabase_oauth_redirect_url
        if state_secret is None or not redirect_url:
            raise BadRequest(
                "Backend OAuth is not configured "
                "(set SUPABASE_OAUTH_REDIRECT_URL and SUPABASE_OAUTH_STATE_SECRET)"
            )

        code_verifier, code_challenge = _pkce_pair()
        now = int(time.time())
        state = jwt.encode(
            {
                "provider": normalized,
                "redirect_uri": redirect_url,
                "code_verifier": code_verifier,
                "iat": now,
                "exp": now + 600,
            },
            state_secret.get_secret_value(),
            algorithm="HS256",
        )
        query = urlencode(
            {
                "provider": normalized,
                "redirect_to": redirect_url,
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        base = self.settings.supabase_url.rstrip("/")
        return f"{base}/auth/v1/authorize?{query}", state

    async def exchange_code(
        self,
        code: str,
        state: str | None,
        verifier: TokenVerifier,
    ) -> OAuthCallbackOut:
        if not code.strip():
            raise BadRequest("OAuth authorization code is required")

        state_claims = self._verify_state(state)
        code_verifier = state_claims.get("code_verifier")
        payload = await self._post_token(code.strip(), code_verifier)

        try:
            claims = verifier.verify(payload.access_token)
            user_id = UUID(claims["sub"])
        except (Unauthorized, KeyError, ValueError) as exc:
            raise Unauthorized("Supabase OAuth access token verification failed") from exc

        if user_id != payload.user.id:
            raise Unauthorized("OAuth token subject does not match Supabase user identity")

        merged_claims: dict[str, Any] = {
            **claims,
            "email": claims.get("email") or payload.user.email,
            "user_metadata": claims.get("user_metadata") or payload.user.metadata,
        }
        record = await self.repository.get_or_sync_user(user_id, merged_claims)
        return OAuthCallbackOut(
            access_token=payload.access_token,
            refresh_token=payload.refresh_token,
            token_type=payload.token_type,
            expires_in=payload.expires_in,
            user=self._record_to_profile(record),
        )

    def _verify_state(self, state: str | None) -> dict[str, Any]:
        secret = self.settings.supabase_oauth_state_secret
        if secret is None or not state:
            raise BadRequest("OAuth state parameter is required")
        try:
            claims = jwt.decode(state, secret.get_secret_value(), algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise BadRequest("OAuth state is invalid or expired") from exc
        if claims.get("redirect_uri") != self.settings.supabase_oauth_redirect_url:
            raise BadRequest("OAuth state redirect URI mismatch")
        return claims

    async def _post_token(
        self,
        code: str,
        code_verifier: str | None = None,
    ) -> SupabaseTokenResponse:
        url = f"{self.settings.supabase_url.rstrip('/')}/auth/v1/token"
        headers = {"apikey": self.settings.supabase_anon_key.get_secret_value()}
        body: dict[str, str] = {"auth_code": code}
        if code_verifier:
            body["code_verifier"] = code_verifier

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.supabase_auth_timeout_seconds
            ) as client:
                response = await client.post(
                    url,
                    params={"grant_type": "authorization_code"},
                    json=body,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise Unauthorized("Supabase Auth service is unavailable") from exc

        if response.is_error:
            raise Unauthorized("OAuth authorization code exchange failed")
        try:
            return SupabaseTokenResponse.model_validate(response.json())
        except (ValueError, TypeError) as exc:
            raise Unauthorized("Invalid token response from Supabase Auth") from exc

    @staticmethod
    def _record_to_profile(record: StoredUserRecord) -> UserProfileOut:
        permissions = PermissionsSummary.from_roles(record.roles)
        primary = record.roles[0] if record.roles else None
        return UserProfileOut(
            id=record.user_id,
            email=record.email,
            full_name=record.full_name,
            role=primary,
            primary_role=primary,
            roles=record.roles,
            permissions=permissions,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
