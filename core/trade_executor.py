"""
core/trade_executor.py
──────────────────────
Translates incoming JSON trade orders into MT5 order_send calls.

  • Auto-detects whether MetaTrader5 library is available.
  • Falls back to MOCK MODE on Mac / Linux for development.
  • Returns a structured response dict for every order (success or error).
  • All public methods are async so the UI event loop is never blocked.
"""

import asyncio
import platform
import random
import time
from dataclasses import dataclass, field, asdict
from enum import IntEnum
from typing import Callable, Optional

from loguru import logger

# ── MT5 import (Windows only) ─────────────────────────────────────────────────
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None  # type: ignore
    MT5_AVAILABLE = False


# ── Data models ───────────────────────────────────────────────────────────────

class OrderAction(str):
    BUY  = "BUY"
    SELL = "SELL"


@dataclass
class TradeOrder:
    """Normalised incoming order from the server."""
    order_id: str
    symbol:   str
    action:   str        # "BUY" | "SELL"
    volume:   float      # lots
    sl:       float = 0.0
    tp:       float = 0.0
    comment:  str   = "mt5bridge"
    magic:    int   = 20240101

    @classmethod
    def from_dict(cls, data: dict) -> "TradeOrder":
        return cls(
            order_id = str(data.get("order_id", f"ord_{int(time.time())}")),
            symbol   = str(data["symbol"]).upper(),
            action   = str(data["action"]).upper(),
            volume   = float(data.get("volume", 0.01)),
            sl       = float(data.get("sl", 0.0)),
            tp       = float(data.get("tp", 0.0)),
            comment  = str(data.get("comment", "mt5bridge")),
            magic    = int(data.get("magic", 20240101)),
        )


@dataclass
class TradeResult:
    """Structured result sent back to the server."""
    order_id:    str
    success:     bool
    retcode:     int
    description: str
    ticket:      int   = 0
    mode:        str   = "LIVE"     # "LIVE" | "MOCK"

    def to_dict(self) -> dict:
        return asdict(self)


# ── MT5 retcode descriptions (subset) ────────────────────────────────────────
_RETCODE_DESC = {
    10008: "Order placed",
    10009: "Request completed",
    10010: "Request partially filled",
    10013: "Invalid request",
    10014: "Invalid volume",
    10015: "Invalid price",
    10016: "Invalid SL/TP",
    10017: "Trade disabled",
    10018: "Market closed",
    10019: "Insufficient funds",
    10020: "Prices changed",
    10021: "No quotes",
    10026: "Autotrading disabled",
    10030: "Order frozen",
}


# ── TradeExecutor ─────────────────────────────────────────────────────────────

class TradeExecutor:
    """
    Executes trade orders against MT5 (or a mock) and fires a result callback.

    Usage
    -----
    executor = TradeExecutor(login=12345, password="secret", server="Broker-Demo")
    executor.on_result(async_callback)   # async def cb(result: TradeResult)
    await executor.initialize()
    result = await executor.execute(order_dict)
    """

    def __init__(
        self,
        login:    int  = 0,
        password: str  = "",
        server:   str  = "",
        mock:     bool = not MT5_AVAILABLE,
    ):
        self.login    = login
        self.password = password
        self.server   = server
        self.mock     = mock or not MT5_AVAILABLE

        self._initialized = False
        self._result_cb: Optional[Callable] = None

        if self.mock:
            logger.warning(
                "⚠  MetaTrader5 not available — running in MOCK MODE. "
                "Trades will be simulated."
            )

    # ── Public API ────────────────────────────────────────────────────────────

    def on_result(self, callback: Callable) -> None:
        """Register async callback: async def handler(result: TradeResult)"""
        self._result_cb = callback

    async def initialize(self) -> bool:
        """
        Start the MT5 terminal and log in.
        Returns True on success (always True in mock mode).
        """
        if self.mock:
            logger.info("[MOCK] MT5 initialised (simulated).")
            self._initialized = True
            return True

        return await asyncio.get_event_loop().run_in_executor(None, self._mt5_init)

    async def shutdown(self) -> None:
        """Release MT5 resources."""
        if not self.mock and MT5_AVAILABLE and self._initialized:
            await asyncio.get_event_loop().run_in_executor(None, mt5.shutdown)
            logger.info("MT5 shutdown complete.")
        self._initialized = False

    async def execute(self, order_data: dict) -> TradeResult:
        """
        Accept raw order dict from the server, execute, and return a TradeResult.
        Also fires the on_result callback.
        """
        try:
            order = TradeOrder.from_dict(order_data)
        except (KeyError, ValueError, TypeError) as exc:
            result = TradeResult(
                order_id    = str(order_data.get("order_id", "unknown")),
                success     = False,
                retcode     = -1,
                description = f"Invalid order payload: {exc}",
                mode        = "MOCK" if self.mock else "LIVE",
            )
            await self._fire_result(result)
            return result

        if self.mock:
            result = await self._mock_execute(order)
        else:
            result = await asyncio.get_event_loop().run_in_executor(
                None, self._mt5_execute, order
            )

        await self._fire_result(result)
        return result

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    @property
    def mode_label(self) -> str:
        return "MOCK" if self.mock else "LIVE"

    # ── MT5 live execution ────────────────────────────────────────────────────

    def _mt5_init(self) -> bool:
        """Blocking — run via executor."""
        if not mt5.initialize():
            logger.error(f"MT5 initialize() failed: {mt5.last_error()}")
            return False

        auth = mt5.login(self.login, password=self.password, server=self.server)
        if not auth:
            err = mt5.last_error()
            logger.error(f"MT5 login failed: {err}")
            mt5.shutdown()
            return False

        info = mt5.account_info()
        logger.success(
            f"MT5 connected — Account: {info.login}  "
            f"Balance: {info.balance} {info.currency}"
        )
        self._initialized = True
        return True

    def _mt5_execute(self, order: TradeOrder) -> TradeResult:
        """Blocking — run via executor."""
        if not self._initialized:
            return TradeResult(
                order_id    = order.order_id,
                success     = False,
                retcode     = -2,
                description = "MT5 not initialised",
            )

        # Map action string to MT5 constant
        if order.action == "BUY":
            order_type  = mt5.ORDER_TYPE_BUY
            price       = mt5.symbol_info_tick(order.symbol).ask
        elif order.action == "SELL":
            order_type  = mt5.ORDER_TYPE_SELL
            price       = mt5.symbol_info_tick(order.symbol).bid
        else:
            return TradeResult(
                order_id    = order.order_id,
                success     = False,
                retcode     = -3,
                description = f"Unknown action: {order.action}",
            )

        request = {
            "action":    mt5.TRADE_ACTION_DEAL,
            "symbol":    order.symbol,
            "volume":    order.volume,
            "type":      order_type,
            "price":     price,
            "sl":        order.sl,
            "tp":        order.tp,
            "deviation": 20,          # max price deviation in points
            "magic":     order.magic,
            "comment":   order.comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        logger.debug(f"Sending MT5 order: {request}")
        result = mt5.order_send(request)

        if result is None:
            err = mt5.last_error()
            return TradeResult(
                order_id    = order.order_id,
                success     = False,
                retcode     = err[0],
                description = err[1],
            )

        success = result.retcode in (10008, 10009)
        desc    = _RETCODE_DESC.get(result.retcode, f"Retcode {result.retcode}")

        if success:
            logger.success(
                f"Order filled — Ticket: {result.order}  "
                f"Symbol: {order.symbol}  Vol: {order.volume}"
            )
        else:
            logger.warning(f"Order rejected — {desc}")

        return TradeResult(
            order_id    = order.order_id,
            success     = success,
            retcode     = result.retcode,
            description = desc,
            ticket      = result.order if success else 0,
            mode        = "LIVE",
        )

    # ── Mock execution ────────────────────────────────────────────────────────

    async def _mock_execute(self, order: TradeOrder) -> TradeResult:
        """Simulate network + execution latency."""
        await asyncio.sleep(random.uniform(0.05, 0.3))

        # 90% success rate for realistic simulation
        if random.random() < 0.90:
            ticket = random.randint(100_000, 999_999)
            logger.info(
                f"[MOCK] ✓ {order.action} {order.volume} {order.symbol} "
                f"— ticket #{ticket}"
            )
            return TradeResult(
                order_id    = order.order_id,
                success     = True,
                retcode     = 10009,
                description = "Request completed (mock)",
                ticket      = ticket,
                mode        = "MOCK",
            )
        else:
            logger.warning(f"[MOCK] ✗ Order rejected (simulated slippage)")
            return TradeResult(
                order_id    = order.order_id,
                success     = False,
                retcode     = 10020,
                description = "Prices changed (mock simulation)",
                mode        = "MOCK",
            )

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _fire_result(self, result: TradeResult) -> None:
        if self._result_cb:
            try:
                import inspect
                if inspect.iscoroutinefunction(self._result_cb):
                    await self._result_cb(result)
                else:
                    self._result_cb(result)
            except Exception as exc:
                logger.error(f"Result callback raised: {exc}")
