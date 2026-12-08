"""Encryption at rest for the secrets in the settings database (provider API keys and
data-source credentials), so copying or backing up settings.db does not leak them.

Values are stored as `enc:v1:<Fernet token>`. A stored value without that prefix is
plaintext from before encryption existed: it still reads fine and is encrypted on the next
write (and once at startup, see db.py).

Where the key lives, first match wins:
  1. $CAUSLY_SECRET_KEY (a Fernet key): headless setups, tests.
  2. An existing `secret.key` file next to the database: whatever was used first sticks, so
     a key that already encrypted data is never replaced.
  3. The operating system's credential store (Windows Credential Manager, macOS Keychain,
     Secret Service), through `keyring`.
  4. A new `secret.key` file next to the database, when no credential store is available.
     This only protects against the database file being copied on its own, not against
     someone who can read the whole folder.
In-memory databases (tests) get a throwaway key.
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger("settings")

PREFIX = "enc:v1:"
KEY_ENV = "CAUSLY_SECRET_KEY"
KEYRING_SERVICE = "causly-analyst"
KEYRING_ACCOUNT = "settings-encryption-key"
KEY_FILE_NAME = "secret.key"


class SecretBox:
    def __init__(self, key: bytes) -> None:
        self._fernet = Fernet(key)

    def encrypt(self, plaintext: str) -> str:
        return PREFIX + self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, stored: str) -> str:
        if not stored.startswith(PREFIX):
            return stored  # plaintext from before encryption existed
        try:
            return self._fernet.decrypt(stored[len(PREFIX):].encode("ascii")).decode("utf-8")
        except InvalidToken:
            # The key was lost or replaced. Treat the secret as empty so the app still
            # starts; the user can enter it again.
            logger.warning("A stored secret cannot be decrypted with the current key; treating it as empty.")
            return ""


def _checked(key: bytes) -> bytes:
    Fernet(key)  # raises ValueError if it is not a valid Fernet key
    return key


def _key_from_env() -> bytes | None:
    value = os.environ.get(KEY_ENV)
    if not value:
        return None
    try:
        return _checked(value.strip().encode("ascii"))
    except Exception as exc:
        raise ValueError(f"{KEY_ENV} is not a valid key (expected a urlsafe base64 Fernet key).") from exc


def _key_from_keyring() -> bytes | None:
    try:
        import keyring

        stored = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        if stored:
            return _checked(stored.encode("ascii"))
        key = Fernet.generate_key()
        keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, key.decode("ascii"))
        return key
    except Exception:  # noqa: BLE001 - no keyring, no backend, locked vault...: fall back to a file
        logger.info("OS credential store unavailable; using a key file instead.", exc_info=True)
        return None


def _key_from_new_file(path: Path) -> bytes:
    key = Fernet.generate_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key)
    try:
        os.chmod(path, 0o600)  # best effort; Windows keeps the profile folder's permissions
    except OSError:
        pass
    return key


def resolve_key(key_dir: Path | None) -> bytes:
    env_key = _key_from_env()
    if env_key:
        return env_key
    if key_dir is None:
        return Fernet.generate_key()

    key_file = key_dir / KEY_FILE_NAME
    if key_file.exists():
        return _checked(key_file.read_bytes().strip())
    return _key_from_keyring() or _key_from_new_file(key_file)


_lock = threading.Lock()
_key_dir: Path | None = None
_box: SecretBox | None = None


def configure(key_dir: Path | None) -> None:
    """Say where the database lives (None for in-memory). Called when an engine is created."""
    global _key_dir, _box
    with _lock:
        _key_dir = key_dir
        _box = None


def get_box() -> SecretBox:
    global _box
    with _lock:
        if _box is None:
            _box = SecretBox(resolve_key(_key_dir))
        return _box
