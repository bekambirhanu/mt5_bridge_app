"""
core/socket_client.py
─────────────────────
Persistent Socket.IO client with:
  • Device Link Key authentication
  • Auto-reconnect with exponential back-off
  • Typed event callbacks for the UI layer
"""

import asyncio
import time
from typing import Callable, Optional
import socketio
from loguru import logger


# ── Event name constants (must match the server) ─────────────────────────────
EVT_AUTH          = "AUTH"
EVT_AUTH_OK       = "AUTH_OK"
EVT_AUTH_FAIL     = "AUTH_FAIL"
EVT_NEW_ORDER     = "NEW_ORDER"
EVT_TRADE_RESPONSE = "TRADE_RESPONSE"
EVT_PING          = "PING"
EVT_PONG          = "PONG"


class SocketClient:
    """
    Manages a Socket.IO connection to the central trade server.

    Usage
    -----
    client = SocketClient(server_url="wss://yourserver.com", link_key="XYZ")
    client.on_order(my_handler)          # async def my_handler(order: dict)
    client.on_status_change(ui_callback) # def ui_callback(connected: bool, msg: str)
    await client.connect()
    """

    # Back-off: 2s, 4s, 8s, 16s, 32s, 60s (cap)
    _BACKOFF_BASE    = 2
    _BACKOFF_MAX     = 60
    _BACKOFF_FACTOR  = 2

    def __init__(self, server_url: str, link_key: str):
        self.server_url  = server_url
        self.link_key    = link_key
        self._connected  = False
        self._running    = False
        self._attempt    = 0

        # Callbacks registered by the UI / orchestrator
        self._order_cb:  Optional[Callable]  = None
        self._status_cb: Optional[Callable]  = None

        # Underlying async Socket.IO client
        self._sio = socketio.AsyncClient(
            reconnection=False,   # We handle reconnect ourselves for full control
            logger=False,
            engineio_logger=False,
        )
        self._register_sio_events()

    # ── Public API ────────────────────────────────────────────────────────────

    def on_order(self, callback: Callable) -> None:
        """Register an async callback: async def handler(order: dict)"""
        self._order_cb = callback

    def on_status_change(self, callback: Callable) -> None:
        """Register a sync/async callback: def handler(connected: bool, message: str)"""
        self._status_cb = callback

    async def connect(self) -> None:
        """Start the connection loop (runs forever until stop() is called)."""
        self._running = True
        await self._connection_loop()

    async def stop(self) -> None:
        """Gracefully disconnect."""
        self._running = False
        if self._sio.connected:
            await self._sio.disconnect()
        logger.info("SocketClient stopped.")

    async def emit_trade_response(self, response: dict) -> None:
        """Send a TRADE_RESPONSE event back to the server."""
        if not self._sio.connected:
            logger.warning("Cannot emit TRADE_RESPONSE — not connected.")
            return
        try:
            await self._sio.emit(EVT_TRADE_RESPONSE, response)
            logger.debug(f"TRADE_RESPONSE emitted: {response}")
        except Exception as exc:
            logger.error(f"Failed to emit TRADE_RESPONSE: {exc}")

    # ── Connection loop with exponential back-off ─────────────────────────────

    async def _connection_loop(self) -> None:
        while self._running:
            try:
                self._attempt += 1
                logger.info(f"Connection attempt #{self._attempt} → {self.server_url}")
                self._notify_status(False, f"Connecting… (attempt {self._attempt})")

                await self._sio.connect(
                    self.server_url,
                    transports=["websocket"],
                    wait_timeout=10,
                )

                # Successful connection — reset back-off counter
                self._attempt = 0
                # Block here until disconnect event fires
                await self._sio.wait()

            except socketio.exceptions.ConnectionError as exc:
                logger.warning(f"Connection failed: {exc}")
                self._notify_status(False, f"Connection failed: {exc}")
            except Exception as exc:
                logger.error(f"Unexpected error in connection loop: {exc}")
                self._notify_status(False, f"Error: {exc}")

            if not self._running:
                break

            wait = min(
                self._BACKOFF_BASE * (self._BACKOFF_FACTOR ** min(self._attempt, 6)),
                self._BACKOFF_MAX,
            )
            logger.info(f"Reconnecting in {wait}s…")
            self._notify_status(False, f"Reconnecting in {wait}s…")
            await asyncio.sleep(wait)

    # ── Socket.IO event handlers ──────────────────────────────────────────────

    def _register_sio_events(self) -> None:
        sio = self._sio

        @sio.event
        async def connect():
            logger.info("Socket connected — authenticating…")
            self._notify_status(False, "Authenticating…")
            await sio.emit(EVT_AUTH, {"link_key": self.link_key})

        @sio.event
        async def disconnect():
            self._connected = False
            logger.warning("Socket disconnected.")
            self._notify_status(False, "Disconnected")

        @sio.on(EVT_AUTH_OK)
        async def on_auth_ok(data):
            self._connected = True
            msg = data.get("message", "Authenticated")
            logger.success(f"Auth OK: {msg}")
            self._notify_status(True, msg)

        @sio.on(EVT_AUTH_FAIL)
        async def on_auth_fail(data):
            reason = data.get("reason", "Invalid Link Key")
            logger.error(f"Auth failed: {reason}")
            self._notify_status(False, f"Auth failed: {reason}")
            # Stop reconnecting — bad key won't fix itself
            self._running = False
            await sio.disconnect()

        @sio.on(EVT_NEW_ORDER)
        async def on_new_order(data):
            logger.info(f"NEW_ORDER received: {data}")
            if self._order_cb:
                try:
                    await self._order_cb(data)
                except Exception as exc:
                    logger.error(f"Order callback raised: {exc}")

        @sio.on(EVT_PING)
        async def on_ping(data):
            await sio.emit(EVT_PONG, {"ts": time.time()})

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _notify_status(self, connected: bool, message: str) -> None:
        if self._status_cb:
            try:
                import inspect
                if inspect.iscoroutinefunction(self._status_cb):
                    asyncio.create_task(self._status_cb(connected, message))
                else:
                    self._status_cb(connected, message)
            except Exception as exc:
                logger.error(f"Status callback raised: {exc}")

    @property
    def is_connected(self) -> bool:
        return self._connected
