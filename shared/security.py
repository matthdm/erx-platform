"""
eRx Platform — PHI field-level encryption and JWT utilities.

PHI encryption:
    Uses Fernet (AES-128-CBC + HMAC-SHA256). Encrypt all PHI fields
    (SSN, MBI, DOB, full name, address) before writing to MongoDB.
    The key is loaded from PHI_ENCRYPTION_KEY env var (base64 Fernet key).

    Generate a key: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

JWT:
    HS256 tokens for session auth. SECRET_KEY env var controls signing.
    Tokens expire after ACCESS_TOKEN_EXPIRE_MINUTES (default 60).
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic_settings import BaseSettings


class SecuritySettings(BaseSettings):
    PHI_ENCRYPTION_KEY: str = ""          # base64 Fernet key — REQUIRED in production
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    model_config = {"env_file": ".env", "extra": "ignore"}


_settings = SecuritySettings()
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Fernet cipher (lazy init) ─────────────────────────────────────────────────

_cipher: Fernet | None = None


def _get_cipher() -> Fernet:
    global _cipher
    if _cipher is None:
        key = _settings.PHI_ENCRYPTION_KEY
        if not key:
            raise RuntimeError(
                "PHI_ENCRYPTION_KEY is not set. "
                "Generate one: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
            )
        _cipher = Fernet(key.encode())
    return _cipher


# ── PHI field encryption ──────────────────────────────────────────────────────

def encrypt_phi(value: str) -> str:
    """Encrypt a PHI string. Returns base64-encoded ciphertext."""
    return _get_cipher().encrypt(value.encode()).decode()


def decrypt_phi(ciphertext: str) -> str:
    """Decrypt a PHI ciphertext. Raises InvalidToken if key is wrong or data corrupted."""
    try:
        return _get_cipher().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("PHI decryption failed — invalid key or corrupted data") from exc


def encrypt_phi_optional(value: str | None) -> str | None:
    """Encrypt if value is not None."""
    return encrypt_phi(value) if value is not None else None


def decrypt_phi_optional(ciphertext: str | None) -> str | None:
    """Decrypt if value is not None."""
    return decrypt_phi(ciphertext) if ciphertext is not None else None


# ── Password hashing ──────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
    """Create a signed JWT access token."""
    expires = datetime.now(timezone.utc) + timedelta(
        minutes=_settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload: dict[str, Any] = {"sub": subject, "exp": expires}
    if extra:
        payload.update(extra)
    return jwt.encode(payload, _settings.SECRET_KEY, algorithm=_settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT token. Raises JWTError on failure."""
    try:
        return jwt.decode(token, _settings.SECRET_KEY, algorithms=[_settings.ALGORITHM])
    except JWTError:
        raise


# ── Audit-safe ID hashing ─────────────────────────────────────────────────────

def hash_for_audit(value: str) -> str:
    """
    One-way hash for audit log entries. Use this instead of raw patient IDs
    in audit_log documents to avoid storing PHI in logs.
    SHA-256 truncated to 16 hex chars — enough for correlation, not reversible.
    """
    import hashlib
    return hashlib.sha256(value.encode()).hexdigest()[:16]
