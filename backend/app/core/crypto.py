"""AES-256-GCM encryption, domain-separated HMAC-SHA256 hashing, masking, and error redaction."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

KEY_VERSION = 1
_AES_256_KEY_BYTES = 32
_GCM_NONCE_BYTES = 12
_HASH_DOMAIN = b"perlica-ai-provider-key-hash-v1"

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bAIza[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"\bgsk_[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"(?i)(bearer\s+)[0-9A-Za-z\._\-+/=]{12,}"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)[^\s,;\"']+"),
)


def _load_master_key() -> bytes:
    """Load and validate the 32-byte (256-bit) urlsafe base64 ENCRYPTION_MASTER_KEY."""
    raw = os.environ.get("ENCRYPTION_MASTER_KEY")
    if not raw:
        settings_key = get_settings().encryption_master_key
        raw = settings_key.get_secret_value() if settings_key is not None else ""

    cleaned = (raw or "").strip()
    if not cleaned:
        raise RuntimeError(
            "ENCRYPTION_MASTER_KEY is missing. Set a 32-byte urlsafe base64 key in environment."
        )

    try:
        key_bytes = base64.urlsafe_b64decode(cleaned.encode("ascii"))
    except (ValueError, binascii.Error) as exc:
        raise RuntimeError(
            "ENCRYPTION_MASTER_KEY is not valid urlsafe base64."
        ) from exc

    if len(key_bytes) != _AES_256_KEY_BYTES:
        raise RuntimeError(
            f"ENCRYPTION_MASTER_KEY must decode to exactly {_AES_256_KEY_BYTES} bytes "
            f"(256-bit AES-256), got {len(key_bytes)} bytes."
        )
    return key_bytes


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a non-empty secret using AES-256-GCM with a random 12-byte nonce."""
    if not isinstance(plaintext, str) or not plaintext.strip():
        raise ValueError("Secret plaintext must be a non-empty string")

    cleaned = plaintext.strip()
    master_key = _load_master_key()
    nonce = os.urandom(_GCM_NONCE_BYTES)
    aesgcm = AESGCM(master_key)
    ciphertext = aesgcm.encrypt(nonce, cleaned.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(token: str) -> str:
    """Decrypt an AES-256-GCM urlsafe base64 token; raise clean ValueError on tamper/wrong key."""
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Encrypted secret token must be a non-empty string")

    master_key = _load_master_key()
    try:
        raw = base64.urlsafe_b64decode(token.strip().encode("ascii"))
        if len(raw) <= _GCM_NONCE_BYTES + 16:
            raise ValueError("Invalid encrypted token length")
        nonce = raw[:_GCM_NONCE_BYTES]
        ciphertext = raw[_GCM_NONCE_BYTES:]
        aesgcm = AESGCM(master_key)
        plaintext_bytes = aesgcm.decrypt(nonce, ciphertext, None)
        return plaintext_bytes.decode("utf-8")
    except (InvalidTag, ValueError, TypeError, binascii.Error, UnicodeDecodeError) as exc:
        raise ValueError("Failed to decrypt secret token") from exc


def hash_secret(plaintext: str) -> str:
    """Return a deterministic 64-char lowercase hex domain-separated HMAC-SHA256 fingerprint."""
    if not isinstance(plaintext, str) or not plaintext.strip():
        raise ValueError("Secret plaintext must be a non-empty string")

    cleaned = plaintext.strip()
    master_key = _load_master_key()
    pepper = hmac.new(master_key, _HASH_DOMAIN, hashlib.sha256).digest()
    return hmac.new(pepper, cleaned.encode("utf-8"), hashlib.sha256).hexdigest()


def mask_secret(plaintext: str) -> str:
    """Return a safe display hint: '' if blank, '****' if len <= 8, else 'XXXX...YYYY'."""
    cleaned = (plaintext or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def sanitize_error_message(
    message: str,
    secret: str | None = None,
    max_len: int = 500,
) -> str:
    """Redact any secret or token-like substring from error text and truncate safely."""
    text = str(message or "").strip()
    if secret:
        cleaned_secret = secret.strip()
        if cleaned_secret:
            text = text.replace(cleaned_secret, "[REDACTED]")

    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(
            lambda m: f"{m.group(1)}[REDACTED]" if m.lastindex else "[REDACTED]",
            text,
        )

    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text
