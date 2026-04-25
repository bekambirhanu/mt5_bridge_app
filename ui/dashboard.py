"""
ui/dashboard.py
───────────────
Main dashboard tab: connection status, MT5 status, live trade log.
"""

import flet as ft
from core.logger import AppLogger, LogEntry
from ui.components import (
    C, log_row, section_header, stat_card, status_pill,
)


class DashboardView(ft.Column):
    def __init__(self, app_state: dict):
        super().__init__(spacing=0, expand=True)
        self._state = app_state          # shared mutable dict from main.py
        self._log_column = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO,
                                     expand=True)
        self._socket_pill_ref  = ft.Ref[ft.Container]()
        self._mt5_pill_ref     = ft.Ref[ft.Container]()
        self._orders_stat_ref  = ft.Ref[ft.Text]()
        self._errors_stat_ref  = ft.Ref[ft.Text]()

        # Pre-populate log from buffer
        for entry in AppLogger.get_recent(50):
            self._log_column.controls.append(log_row(entry))

        AppLogger.on_new_entry(self._append_log)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        self.controls = [
            # ── Status bar ────────────────────────────────────────────────────
            ft.Container(
                content=ft.Row(
                    [
                        ft.Text("MT5 Bridge", size=15,
                                weight=ft.FontWeight.BOLD, color=C.TEXT),
                        ft.Container(expand=True),
                        ft.Container(
                            ref=self._socket_pill_ref,
                            content=status_pill("Server: Disconnected", False),
                        ),
                        ft.Container(width=8),
                        ft.Container(
                            ref=self._mt5_pill_ref,
                            content=status_pill("MT5: Offline", False),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=ft.padding.symmetric(horizontal=20, vertical=14),
                bgcolor=C.SURFACE,
                border=ft.border.only(bottom=ft.BorderSide(1, C.BORDER)),
            ),

            # ── Stat cards ────────────────────────────────────────────────────
            ft.Container(
                content=ft.Row(
                    [
                        stat_card("Orders Executed", "0",
                                  ft.icons.SWAP_HORIZ, C.GREEN),
                        ft.Container(width=12),
                        stat_card("Errors", "0",
                                  ft.icons.ERROR_OUTLINE, C.RED),
                        ft.Container(width=12),
                        stat_card("Mode", self._state.get("mode", "—"),
                                  ft.icons.DEVELOPER_MODE, C.BLUE),
                    ],
                    expand=True,
                ),
                padding=ft.padding.symmetric(horizontal=20, vertical=16),
            ),

            # ── Trade log ─────────────────────────────────────────────────────
            ft.Container(
                content=ft.Column(
                    [
                        section_header("Trade Log"),
                        ft.Container(
                            content=self._log_column,
                            border=ft.border.all(1, C.BORDER),
                            border_radius=10,
                            bgcolor=C.SURFACE,
                            expand=True,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        ),
                    ],
                    spacing=0,
                    expand=True,
                ),
                padding=ft.padding.symmetric(horizontal=20),
                expand=True,
            ),
        ]

    # ── External update hooks (called from main.py) ───────────────────────────

    def update_server_status(self, connected: bool, message: str) -> None:
        pill = status_pill(f"Server: {message}", connected)
        if self._socket_pill_ref.current:
            self._socket_pill_ref.current.content = pill
            try:
                self._socket_pill_ref.current.update()
            except Exception:
                pass

    def update_mt5_status(self, online: bool, label: str = "") -> None:
        text = f"MT5: {label}" if label else ("MT5: Online" if online else "MT5: Offline")
        pill = status_pill(text, online)
        if self._mt5_pill_ref.current:
            self._mt5_pill_ref.current.content = pill
            try:
                self._mt5_pill_ref.current.update()
            except Exception:
                pass

    # ── Log append ────────────────────────────────────────────────────────────

    def _append_log(self, entry: LogEntry) -> None:
        self._log_column.controls.append(log_row(entry))
        # Keep at most 200 rows
        if len(self._log_column.controls) > 200:
            self._log_column.controls.pop(0)
        try:
            self._log_column.update()
        except Exception:
            pass
