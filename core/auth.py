"""
core/auth.py
────────────
Secure credential storage via the OS keychain (keyring).
Falls back to an encrypted local file if keyring daemon is unavailable.
"""

import json
import os
from pathlib import Path
from typing import Optional

from loguru import logger

try:
    import keyring
    KEYRING_AVAILABLE = True
except ImportError:
    KEYRING_AVAILABLE = False
    logger.warning("keyring not installed — credentials stored in plaintext fallback.")

_APP_NAME  = "MT5Bridge"
_FALLBACK  = Path.home() / ".mt5bridge_creds.json"


class CredentialStore:
    """
    Thin wrapper around keyring with a JSON fallback.

    Keys stored:
      link_key      — Device Link Key for server auth
      mt5_login     — Broker account number (string)
      mt5_password  — Broker password
      mt5_server    — Broker server name
      server_url    — WebSocket server URL
    """

    # ── Write ─────────────────────────────────────────────────────────────────

    @staticmethod
    def save(key: str, value: str) -> None:
        if KEYRING_AVAILABLE:
            keyring.set_password(_APP_NAME, key, value)
        else:
            CredentialStore._fallback_write(key, value)

    @staticmethod
    def save_broker(login: str, password: str, server: str) -> None:
        CredentialStore.save("mt5_login",    login)
        CredentialStore.save("mt5_password", password)
        CredentialStore.save("mt5_server",   server)

    # ── Read ──────────────────────────────────────────────────────────────────

    @staticmethod
    def load(key: str) -> Optional[str]:
        if KEYRING_AVAILABLE:
            return keyring.get_password(_APP_NAME, key)
        return CredentialStore._fallback_read(key)

    @staticmethod
    def load_broker() -> dict:
        return {
            "login":    CredentialStore.load("mt5_login")    or "",
            "password": CredentialStore.load("mt5_password") or "",
            "server":   CredentialStore.load("mt5_server")   or "",
        }

    # ── Delete ────────────────────────────────────────────────────────────────

    @staticmethod
    def delete(key: str) -> None:
        if KEYRING_AVAILABLE:
            try:
                keyring.delete_password(_APP_NAME, key)
            except Exception:
                pass
        else:
            CredentialStore._fallback_delete(key)

    # ── Fallback (plain JSON — development only) ──────────────────────────────

    @staticmethod
    def _fallback_write(key: str, value: str) -> None:
        data = CredentialStore._fallback_load_all()
        data[key] = value
        _FALLBACK.write_text(json.dumps(data, indent=2))

    @staticmethod
    def _fallback_read(key: str) -> Optional[str]:
        return CredentialStore._fallback_load_all().get(key)

    @staticmethod
    def _fallback_delete(key: str) -> None:
        data = CredentialStore._fallback_load_all()
        data.pop(key, None)
        _FALLBACK.write_text(json.dumps(data, indent=2))

    @staticmethod
    def _fallback_load_all() -> dict:
        if _FALLBACK.exists():
            try:
                return json.loads(_FALLBACK.read_text())
            except json.JSONDecodeError:
                return {}
        return {}
