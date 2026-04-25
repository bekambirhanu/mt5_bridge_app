"""
core/logger.py
──────────────
Lightweight in-app logger that maintains a bounded ring buffer of log entries
the UI can read, plus ships to loguru for file/console output.
"""

import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Deque, List, Optional

from loguru import logger as _loguru


class Level(str, Enum):
    INFO    = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR   = "ERROR"
    TRADE   = "TRADE"   # custom level for executed orders


@dataclass
class LogEntry:
    ts:      float
    level:   Level
    message: str

    @property
    def time_str(self) -> str:
        t = time.localtime(self.ts)
        return f"{t.tm_hour:02d}:{t.tm_min:02d}:{t.tm_sec:02d}"


class AppLogger:
    """
    Singleton-style in-process log bus.

    Any component can call AppLogger.info / .trade / .error etc.
    The UI subscribes via AppLogger.on_new_entry(callback).
    """

    _buffer: Deque[LogEntry] = deque(maxlen=200)
    _subscribers: List[Callable] = []

    # ── Logging methods ───────────────────────────────────────────────────────

    @classmethod
    def info(cls, msg: str) -> None:
        cls._add(Level.INFO, msg)
        _loguru.info(msg)

    @classmethod
    def success(cls, msg: str) -> None:
        cls._add(Level.SUCCESS, msg)
        _loguru.success(msg)

    @classmethod
    def warning(cls, msg: str) -> None:
        cls._add(Level.WARNING, msg)
        _loguru.warning(msg)

    @classmethod
    def error(cls, msg: str) -> None:
        cls._add(Level.ERROR, msg)
        _loguru.error(msg)

    @classmethod
    def trade(cls, msg: str) -> None:
        """Special level for trade events — shown highlighted in the UI."""
        cls._add(Level.TRADE, msg)
        _loguru.info(f"[TRADE] {msg}")

    # ── Subscription ──────────────────────────────────────────────────────────

    @classmethod
    def on_new_entry(cls, callback: Callable) -> None:
        """Register a callback: def cb(entry: LogEntry)"""
        cls._subscribers.append(callback)

    @classmethod
    def get_recent(cls, n: int = 50) -> List[LogEntry]:
        entries = list(cls._buffer)
        return entries[-n:]

    # ── Internal ──────────────────────────────────────────────────────────────

    @classmethod
    def _add(cls, level: Level, message: str) -> None:
        entry = LogEntry(ts=time.time(), level=level, message=message)
        cls._buffer.append(entry)
        for cb in cls._subscribers:
            try:
                cb(entry)
            except Exception:
                pass
