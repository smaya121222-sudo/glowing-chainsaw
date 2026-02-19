"""Fernet-based encryption for credential storage."""
from __future__ import annotations

import base64
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken


def generate_key() -> str:
    """Generate a new Fernet key (URL-safe base64)."""
    return Fernet.generate_key().decode()


def _get_fernet(key: str | None = None) -> Fernet:
    raw_key = key or os.environ.get("ENCRYPTION_KEY", "")
    if not raw_key:
        raise ValueError(
            "ENCRYPTION_KEY not set. Run: python -c "
            "\"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
            " and add to .env"
        )
    return Fernet(raw_key.encode())


def encrypt(plaintext: str, key: str | None = None) -> bytes:
    """Encrypt a plaintext string to bytes."""
    f = _get_fernet(key)
    return f.encrypt(plaintext.encode())


def decrypt(ciphertext: bytes, key: str | None = None) -> str:
    """Decrypt bytes back to a plaintext string."""
    f = _get_fernet(key)
    try:
        return f.decrypt(ciphertext).decode()
    except InvalidToken as e:
        raise ValueError("Decryption failed — wrong key or corrupted data") from e


def mask(value: str, show_chars: int = 4) -> str:
    """Mask a secret for display purposes."""
    if len(value) <= show_chars:
        return "****"
    return value[:show_chars] + "*" * (len(value) - show_chars)
