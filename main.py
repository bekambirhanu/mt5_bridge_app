"""
main.py
───────
Entry point for the MT5 Bridge desktop application.

Responsibilities:
  • Boot the Flet UI.
  • Read saved credentials.
  • Initialise TradeExecutor and SocketClient.
  • Wire events between socket, executor, and dashboard.
  • Handle graceful shutdown.
"""

import asyncio
import platform
import sys

import flet as ft

from core.auth import CredentialStore
from core.logger import AppLogger
from core.socket_client import SocketClient
from core.trade_executor import TradeExecutor, TradeResult, MT5_AVAILABLE
from ui.components import C
from ui.dashboard import DashboardView
from ui.settings import SettingsView


# ── Detect mock mode ──────────────────────────────────────────────────────────
IS_MOCK = not MT5_AVAILABLE or platform.system() != "Windows"


# ── App state (shared mutable dict threaded through UI) ───────────────────────
APP_STATE: dict = {
    "mode":          "MOCK" if IS_MOCK else "LIVE",
    "orders_ok":     0,
    "orders_err":    0,
    "socket_client": None,
    "executor":      None,
}


async def main(page: ft.Page) -> None:
    # ── Page config ───────────────────────────────────────────────────────────
    page.title            = "MT5 Bridge"
    page.theme_mode       = ft.ThemeMode.DARK
    page.bgcolor          = C.BG
    page.padding          = 0
    page.window_width     = 900
    page.window_height    = 680
    page.window_min_width = 700
    page.fonts            = {"monospace": "Courier New"}

    # ── UI views ──────────────────────────────────────────────────────────────
    dashboard_view = DashboardView(APP_STATE)
    settings_view  = SettingsView(on_save_callback=_on_settings_saved)

    tabs = ft.Tabs(
        tabs=[
            ft.Tab(text="Dashboard", icon=ft.icons.DASHBOARD_OUTLINED,
                   content=dashboard_view),
            ft.Tab(text="Settings",  icon=ft.icons.SETTINGS_OUTLINED,
                   content=settings_view),
        ],
        selected_index=0,
        expand=True,
        label_color=C.TEXT,
        unselected_label_color=C.MUTED,
        indicator_color=C.BLUE,
        tab_alignment=ft.TabAlignment.START,
    )

    page.add(tabs)

    # ── Load credentials & boot services ─────────────────────────────────────
    creds = CredentialStore.load_broker()
    link_key   = CredentialStore.load("link_key")   or ""
    server_url = CredentialStore.load("server_url") or ""

    if not link_key or not server_url:
        AppLogger.warning("No credentials found. Go to Settings to configure.")
        tabs.selected_index = 1
        page.update()
        return

    await _boot_services(
        page, dashboard_view, link_key, server_url,
        login    = int(creds["login"]) if creds["login"].isdigit() else 0,
        password = creds["password"],
        mt5_server = creds["server"],
    )


async def _boot_services(
    page: ft.Page,
    dashboard: DashboardView,
    link_key: str,
    server_url: str,
    login: int,
    password: str,
    mt5_server: str,
) -> None:

    # ── 1. Boot TradeExecutor ────────────────────────────────────────────────
    executor = TradeExecutor(
        login    = login,
        password = password,
        server   = mt5_server,
        mock     = IS_MOCK,
    )

    AppLogger.info(f"Starting in {'MOCK' if IS_MOCK else 'LIVE'} mode "
                   f"({platform.system()}).")

    ok = await executor.initialize()
    dashboard.update_mt5_status(
        ok,
        label=f"{'Mock' if IS_MOCK else 'Live'} — {'Ready' if ok else 'Failed'}"
    )

    executor.on_result(_make_result_handler(dashboard, page))
    APP_STATE["executor"] = executor

    # ── 2. Boot SocketClient ─────────────────────────────────────────────────
    client = SocketClient(server_url=server_url, link_key=link_key)
    client.on_status_change(_make_status_handler(dashboard, page))
    client.on_order(_make_order_handler(executor))
    APP_STATE["socket_client"] = client

    # Run the connection loop as a background task
    asyncio.create_task(client.connect())


# ── Callback factories ────────────────────────────────────────────────────────

def _make_status_handler(dashboard: DashboardView, page: ft.Page):
    async def handler(connected: bool, message: str) -> None:
        dashboard.update_server_status(connected, message)
        if connected:
            AppLogger.success(f"Server: {message}")
        else:
            AppLogger.warning(f"Server: {message}")
    return handler


def _make_order_handler(executor: TradeExecutor):
    async def handler(order_data: dict) -> None:
        AppLogger.trade(
            f"→ {order_data.get('action')} {order_data.get('volume')} "
            f"{order_data.get('symbol')}  (id={order_data.get('order_id')})"
        )
        result = await executor.execute(order_data)
        # Emit result back to server via socket
        sc: SocketClient = APP_STATE.get("socket_client")
        if sc:
            await sc.emit_trade_response(result.to_dict())
    return handler


def _make_result_handler(dashboard: DashboardView, page: ft.Page):
    async def handler(result: TradeResult) -> None:
        if result.success:
            APP_STATE["orders_ok"] += 1
            AppLogger.success(
                f"✓ Filled #{result.ticket}  [{result.mode}]  {result.description}"
            )
        else:
            APP_STATE["orders_err"] += 1
            AppLogger.error(
                f"✗ Rejected  retcode={result.retcode}  {result.description}"
            )
    return handler


def _on_settings_saved(new_cfg: dict) -> None:
    """Called by SettingsView after user saves. Schedules a reconnect."""
    AppLogger.info("Settings updated — reconnect to apply changes.")
    sc: SocketClient = APP_STATE.get("socket_client")
    if sc:
        asyncio.create_task(sc.stop())
        APP_STATE["socket_client"] = None


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    ft.app(target=main)
