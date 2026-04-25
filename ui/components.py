"""
ui/components.py
────────────────
Reusable Flet UI primitives that maintain the app's visual language:
dark terminal aesthetic, monospace trade log, status pill.
"""

import flet as ft
from core.logger import Level, LogEntry


# ── Colour palette ────────────────────────────────────────────────────────────
class C:
    BG          = "#0D0F14"
    SURFACE     = "#161A22"
    BORDER      = "#252B38"
    TEXT        = "#C8D0DC"
    MUTED       = "#5A6478"
    GREEN       = "#22C55E"
    RED         = "#EF4444"
    AMBER       = "#F59E0B"
    BLUE        = "#3B82F6"
    TRADE_GOLD  = "#F0A830"


# ── Status pill ───────────────────────────────────────────────────────────────

def status_pill(label: str, connected: bool) -> ft.Container:
    color = C.GREEN if connected else C.RED
    dot_color = color
    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    width=8, height=8,
                    border_radius=4,
                    bgcolor=dot_color,
                ),
                ft.Text(label, size=12, color=color, weight=ft.FontWeight.W_600),
            ],
            spacing=6,
            tight=True,
        ),
        padding=ft.padding.symmetric(horizontal=10, vertical=5),
        border_radius=20,
        border=ft.border.all(1, color),
        bgcolor=f"{color}18",
    )


# ── Stat card ─────────────────────────────────────────────────────────────────

def stat_card(title: str, value: str, icon: str, accent: str = C.BLUE) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(icon, color=accent, size=16),
                        ft.Text(title, size=11, color=C.MUTED),
                    ],
                    spacing=6,
                ),
                ft.Text(value, size=24, weight=ft.FontWeight.BOLD, color=C.TEXT),
            ],
            spacing=6,
        ),
        padding=16,
        border_radius=10,
        bgcolor=C.SURFACE,
        border=ft.border.all(1, C.BORDER),
        expand=True,
    )


# ── Log row ───────────────────────────────────────────────────────────────────

_LEVEL_COLOR = {
    Level.INFO:    C.TEXT,
    Level.SUCCESS: C.GREEN,
    Level.WARNING: C.AMBER,
    Level.ERROR:   C.RED,
    Level.TRADE:   C.TRADE_GOLD,
}

_LEVEL_ICON = {
    Level.INFO:    ft.icons.INFO_OUTLINE,
    Level.SUCCESS: ft.icons.CHECK_CIRCLE_OUTLINE,
    Level.WARNING: ft.icons.WARNING_AMBER_OUTLINED,
    Level.ERROR:   ft.icons.ERROR_OUTLINE,
    Level.TRADE:   ft.icons.SWAP_HORIZ,
}


def log_row(entry: LogEntry) -> ft.Container:
    color = _LEVEL_COLOR.get(entry.level, C.TEXT)
    icon  = _LEVEL_ICON.get(entry.level,  ft.icons.CIRCLE)
    return ft.Container(
        content=ft.Row(
            [
                ft.Text(entry.time_str, size=11, color=C.MUTED,
                        font_family="monospace", width=60),
                ft.Icon(icon, color=color, size=13),
                ft.Text(
                    entry.message,
                    size=12,
                    color=color,
                    font_family="monospace",
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
        padding=ft.padding.symmetric(horizontal=12, vertical=6),
        border=ft.border.only(bottom=ft.BorderSide(1, C.BORDER)),
    )


# ── Section header ────────────────────────────────────────────────────────────

def section_header(title: str) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            [
                ft.Text(title.upper(), size=10, color=C.MUTED,
                        weight=ft.FontWeight.W_700, letter_spacing=2),
                ft.Container(expand=True, height=1, bgcolor=C.BORDER),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        margin=ft.margin.only(bottom=8, top=4),
    )


# ── Input field ──────────────────────────────────────────────────────────────

def styled_field(
    label: str,
    value: str = "",
    password: bool = False,
    hint: str = "",
) -> ft.TextField:
    return ft.TextField(
        label=label,
        value=value,
        password=password,
        can_reveal_password=password,
        hint_text=hint,
        text_style=ft.TextStyle(color=C.TEXT, font_family="monospace"),
        label_style=ft.TextStyle(color=C.MUTED, size=12),
        border_color=C.BORDER,
        focused_border_color=C.BLUE,
        cursor_color=C.BLUE,
        bgcolor=C.SURFACE,
        border_radius=8,
    )


# ── Primary button ────────────────────────────────────────────────────────────

def primary_button(text: str, on_click, icon=None, color=C.BLUE) -> ft.ElevatedButton:
    return ft.ElevatedButton(
        text=text,
        icon=icon,
        on_click=on_click,
        style=ft.ButtonStyle(
            bgcolor={ft.ControlState.DEFAULT: color,
                     ft.ControlState.HOVERED: f"{color}CC"},
            color={ft.ControlState.DEFAULT: "#FFFFFF"},
            shape=ft.RoundedRectangleBorder(radius=8),
            padding=ft.padding.symmetric(horizontal=20, vertical=12),
        ),
    )
