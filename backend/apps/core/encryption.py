"""Application-level authenticated symmetric encryption at rest (ADR-5, NFR-05).

Uses Fernet (AES-128-CBC + HMAC-SHA256) with the key supplied via environment variable.
Values stored in the database carry the ``enc::`` prefix and are opaque ciphertext.
"""

from datetime import date

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models

CIPHERTEXT_PREFIX = "enc::"


def _get_fernet() -> Fernet:
    key = settings.FIELD_ENCRYPTION_KEY
    key_bytes = key.encode("ascii") if isinstance(key, str) else key
    return Fernet(key_bytes)


def encrypt_value(plaintext: str) -> str:
    """Encrypt a plaintext string and prefix it with ``enc::``."""
    if plaintext.startswith(CIPHERTEXT_PREFIX):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return f"{CIPHERTEXT_PREFIX}{token}"


def decrypt_value(ciphertext: str) -> str:
    """Decrypt a stored ciphertext string."""
    if not ciphertext.startswith(CIPHERTEXT_PREFIX):
        return ciphertext
    token = ciphertext[len(CIPHERTEXT_PREFIX) :].encode("ascii")
    try:
        return _get_fernet().decrypt(token).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored field value with configured key.") from exc


class EncryptedCharField(models.TextField):
    """Text column transparently encrypted at rest using Fernet."""

    def get_prep_value(self, value: str | None) -> str | None:
        if value is None or value == "":
            return value
        return encrypt_value(str(value))

    def from_db_value(self, value: str | None, expression, connection) -> str | None:
        if value is None or value == "":
            return value
        return decrypt_value(value)

    def to_python(self, value: str | None) -> str | None:
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith(CIPHERTEXT_PREFIX):
            return decrypt_value(value)
        return str(value)


class EncryptedDateField(models.TextField):
    """Date column stored as encrypted ISO-8601 ciphertext at rest (ADR-5)."""

    def get_prep_value(self, value: date | str | None) -> str | None:
        if value is None or value == "":
            return None
        if isinstance(value, date):
            return encrypt_value(value.isoformat())
        return encrypt_value(date.fromisoformat(str(value)).isoformat())

    def from_db_value(self, value: str | None, expression, connection) -> date | None:
        if value is None or value == "":
            return None
        return date.fromisoformat(decrypt_value(value))

    def to_python(self, value: date | str | None) -> date | None:
        if value is None or value == "":
            return None
        if isinstance(value, date):
            return value
        raw = decrypt_value(str(value))
        return date.fromisoformat(raw)
