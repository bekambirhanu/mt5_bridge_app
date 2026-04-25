"""
ui/settings.py
──────────────
Settings tab: Device Link Key, server URL, broker credentials.
All values are persisted to the OS keychain via CredentialStore.
"""

import flet as ft
from core.auth import CredentialStore
from core.logger import AppLogger
from ui.components import (
    C, primary_button, section_header, styled_field,
)


class SettingsView(ft.Column):
    def __init__(self, on_save_callback=None):
        super().__init__(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)
        self._on_save = on_save_callback
        self._creds   = CredentialStore.load_broker()

        # Fields
        self._f_link_key   = styled_field(
            "Device Link Key", CredentialStore.load("link_key") or "",
            password=True, hint="Paste your link key here")
        self._f_server_url = styled_field(
            "Server URL", CredentialStore.load("server_url") or "wss://",
            hint="wss://yourserver.com")
        self._f_login      = styled_field(
            "Broker Login", self._creds["login"], hint="Account number")
        self._f_password   = styled_field(
            "Broker Password", self._creds["password"], password=True)
        self._f_mt5_server = styled_field(
            "Broker Server", self._creds["server"], hint="e.g. ICMarkets-Demo")

        self._status_text  = ft.Text("", size=12, color=C.GREEN)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        def _wrap(*controls):
            return ft.Container(
                content=ft.Column(list(controls), spacing=12),
                padding=ft.padding.symmetric(horizontal=20, vertical=12),
            )

        self.controls = [
            ft.Container(
                content=ft.Text("Settings", size=15, weight=ft.FontWeight.BOLD,
                                color=C.TEXT),
                padding=ft.padding.symmetric(horizontal=20, vertical=14),
                bgcolor=C.SURFACE,
                border=ft.border.only(bottom=ft.BorderSide(1, C.BORDER)),
            ),

            _wrap(
                section_header("Connection"),
                self._f_link_key,
                self._f_server_url,
            ),

            _wrap(
                section_header("MetaTrader 5 Broker"),
                self._f_login,
                self._f_password,
                self._f_mt5_server,
            ),

            ft.Container(
                content=ft.Column(
                    [
                        primary_button("Save & Apply", self._on_save_click,
                                       icon=ft.icons.SAVE_OUTLINED),
                        self._status_text,
                    ],
                    spacing=10,
                ),
                padding=ft.padding.symmetric(horizontal=20, vertical=8),
            ),
        ]

    # ── Handlers ──────────────────────────────────────────────────────────────

    def _on_save_click(self, _) -> None:
        link_key   = self._f_link_key.value.strip()
        server_url = self._f_server_url.value.strip()
        login      = self._f_login.value.strip()
        password   = self._f_password.value
        mt5_server = self._f_mt5_server.value.strip()

        if not link_key:
            self._show_status("Device Link Key is required.", error=True)
            return

        CredentialStore.save("link_key",    link_key)
        CredentialStore.save("server_url",  server_url)
        CredentialStore.save_broker(login, password, mt5_server)

        AppLogger.info("Settings saved to keychain.")
        self._show_status("Saved! Restart the connection to apply.", error=False)

        if self._on_save:
            self._on_save({
                "link_key":   link_key,
                "server_url": server_url,
                "login":      int(login) if login.isdigit() else 0,
                "password":   password,
                "mt5_server": mt5_server,
            })

    def _show_status(self, msg: str, error: bool = False) -> None:
        self._status_text.value = msg
        self._status_text.color = C.RED if error else C.GREEN
        try:
            self._status_text.update()
        except Exception:
            pass
