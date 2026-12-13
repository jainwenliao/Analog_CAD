#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Global style configuration for the task-monitor / log workspace.

This is the single place where the panel's colours, opacity, radii, shadow,
fonts, status palette, DAG layout geometry and timers are defined. UI code never
hard-codes a hex colour or a stylesheet constant: it asks :class:`MonitorConfig`
for a resolved :class:`MonitorStyle` and reads tokens from it.

There is **no per-panel colour style setting**. The monitor is always embedded
into the current Analog CAD main window, so every colour is derived from the
main window's global theme variable (``glass.theme.current_theme`` /
``_ACTIVE_THEME_NAME``), which ``GlassThemeManager.apply()`` keeps in sync with
the user's style switch. Switching the main interface style therefore switches
the monitor's liquid-glass palette in the same pass; no QApplication-level
styling is involved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from glass.theme import current_theme, rgba


# Status name -> semantic token on the current GlassTheme. This is the *global
# status colour table*: editing it changes every card and node in the panel.
STATE_TOKENS = {
    "total": "heading",
    "waiting": "info",
    "running": "accent_a",
    "success": "success",
    "failed": "danger",
    "skipped": "warning",
}

STATE_LABELS = {
    "total": "总数 / TOTAL",
    "waiting": "等待 / WAITING",
    "running": "运行中 / RUNNING",
    "success": "成功 / SUCCESS",
    "failed": "失败 / FAILED",
    "skipped": "跳过 / SKIPPED",
}

STATES = ("total", "waiting", "running", "success", "failed", "skipped")


@dataclass(frozen=True)
class MonitorStyle:
    """Resolved, ready-to-use tokens for the current global theme."""

    theme_name: str
    # foreground
    text: str
    text_muted: str
    text_dim: str
    heading: str
    # accent
    accent_a: str
    accent_b: str
    # glass material
    canvas_top: str
    canvas_bottom: str
    surface: str
    surface_alt: str
    cell_bg: str
    rim: str
    rim_soft: str
    shadow: str
    # geometry / material parameters
    radius: int
    radius_sm: int
    spacing: int
    shadow_blur: int
    # DAG row layout (kept for compatibility with older configs)
    label_width: int
    node_width: int
    node_height: int
    node_gap: int
    node_radius: int
    connector_width: int
    arrow_size: int
    row_height: int
    row_gap: int
    row_bg: str
    row_bg_alt: str
    node_rim: str
    connector: str
    # compact job matrix
    cell_size: int
    cell_gap: int
    cell_radius: int
    cellname_width: int
    matrix_row_height: int
    matrix_row_gap: int
    detail_width: int
    shape_prep: str
    shape_lvs: str
    shape_pex: str
    cell_solid_alpha: float
    cell_mark: str
    # colour tables
    state_colors: dict = field(default_factory=dict)
    state_bg: dict = field(default_factory=dict)
    # text / log
    mono_font: str = "monospace"
    font_family: str = "sans-serif"
    highlight: str = ""
    highlight_text: str = ""
    tooltip_bg: str = ""
    popup_hover: str = ""

    def color(self, state: str) -> str:
        """Ink colour for a status; unknown states fall back to muted ink."""
        return self.state_colors.get(state, self.text_muted)

    def fill(self, state: str) -> str:
        """Translucent node wash for a status."""
        return self.state_bg.get(state, self.cell_bg)


@dataclass
class MonitorConfig:
    """All tunable parameters of the monitor workspace, in one object.

    Colour *hues* are intentionally absent: they come from the main window's
    global theme. Only opacity, geometry, shadow and behaviour live here.
    """

    # ---- material (opacity + geometry + shadow, never a fixed colour) ------
    surface_alpha: float = 0.34
    surface_alt_alpha: float = 0.18
    cell_alpha: float = 0.14
    rim_alpha: float = 0.20
    rim_soft_alpha: float = 0.09
    shadow_alpha: float = 0.30
    shadow_blur: int = 18
    radius: int = 14
    radius_sm: int = 8
    spacing: int = 12

    # ---- DAG flow row geometry ---------------------------------------------
    label_width: int = 168
    node_width: int = 104
    node_height: int = 46
    node_gap: int = 8
    node_radius: int = 10
    connector_width: int = 20
    arrow_size: int = 5
    row_height: int = 62
    row_gap: int = 8
    node_rim_alpha: float = 0.30
    connector_alpha: float = 0.38
    row_alpha: float = 0.08
    row_alt_alpha: float = 0.14

    # ---- compact job matrix (cellname column + shape matrix) ----------------
    cell_size: int = 22
    cell_gap: int = 5
    cell_radius: int = 5
    cellname_width: int = 176
    matrix_row_height: int = 30
    matrix_row_gap: int = 2
    detail_width: int = 268
    # LVS and PEX are told apart by shape, not by colour.
    shape_prep: str = "square"
    shape_lvs: str = "diamond"
    shape_pex: str = "circle"
    cell_solid_alpha: float = 0.88
    cell_mark_alpha: float = 0.95

    # ---- the one status colour table ---------------------------------------
    state_tokens: dict = field(default_factory=lambda: dict(STATE_TOKENS))
    state_bg_alpha: float = 0.18
    highlight_alpha: float = 0.38

    # ---- independent timers ------------------------------------------------
    task_interval_ms: int = 1200
    log_interval_ms: int = 600

    # ---- log tail ----------------------------------------------------------
    log_path: str = "~/.analog_cad/flow.log"
    max_log_lines: int = 4000
    max_highlights: int = 400
    max_read_bytes: int = 256 * 1024

    # ---- fonts -------------------------------------------------------------
    mono_font: str = ""        # empty -> theme.font_mono

    def resolve(self, theme=None, widget=None) -> MonitorStyle:
        """Derive tokens from the main window's **global** theme variable.

        ``theme`` / ``widget`` are optional narrowings for callers that already
        hold a scoped widget; by default ``current_theme()`` reads the active
        Analog CAD theme set by ``GlassThemeManager.apply()``.
        """
        app_theme = theme or current_theme(widget)
        dark = bool(app_theme.dark)
        white = (255, 255, 255)
        ink_rgb = _rgb(app_theme.text)
        rim_rgb = white if dark else ink_rgb

        state_colors = {}
        state_bg = {}
        for state in STATES:
            token = self.state_tokens.get(state, "text_muted")
            colour = getattr(app_theme, token, app_theme.text_muted)
            if state == "total":
                colour = app_theme.heading
            state_colors[state] = colour
            r, g, b = _rgb(colour)
            state_bg[state] = rgba(r, g, b, self.state_bg_alpha)

        r, g, b = _rgb(app_theme.accent_a)
        # The frosted veil is always white (it lifts a dark canvas and keeps a
        # light canvas airy); only rims/row striping use the ink colour.
        glass_rgb = white
        stripe_k = 1.0 if dark else 0.45
        return MonitorStyle(
            theme_name=app_theme.name,
            text=app_theme.text,
            text_muted=app_theme.text_muted,
            text_dim=app_theme.text_dim,
            heading=app_theme.heading,
            accent_a=app_theme.accent_a,
            accent_b=app_theme.accent_b,
            canvas_top=app_theme.bg_top,
            canvas_bottom=app_theme.bg_bottom,
            surface=rgba(*glass_rgb, self.surface_alpha),
            surface_alt=rgba(*glass_rgb, self.surface_alt_alpha),
            cell_bg=rgba(*glass_rgb, self.cell_alpha),
            rim=rgba(*rim_rgb, self.rim_alpha),
            rim_soft=rgba(*rim_rgb, self.rim_soft_alpha),
            shadow=rgba(0, 0, 0, self.shadow_alpha),
            radius=self.radius,
            radius_sm=self.radius_sm,
            spacing=self.spacing,
            shadow_blur=self.shadow_blur,
            label_width=self.label_width,
            node_width=self.node_width,
            node_height=self.node_height,
            node_gap=self.node_gap,
            node_radius=self.node_radius,
            connector_width=self.connector_width,
            arrow_size=self.arrow_size,
            row_height=self.row_height,
            row_gap=self.row_gap,
            row_bg=rgba(*rim_rgb, self.row_alpha * stripe_k),
            row_bg_alt=rgba(*rim_rgb, self.row_alt_alpha * stripe_k),
            node_rim=rgba(*rim_rgb, self.node_rim_alpha),
            connector=rgba(*rim_rgb, self.connector_alpha),
            cell_size=self.cell_size,
            cell_gap=self.cell_gap,
            cell_radius=self.cell_radius,
            cellname_width=self.cellname_width,
            matrix_row_height=self.matrix_row_height,
            matrix_row_gap=self.matrix_row_gap,
            detail_width=self.detail_width,
            shape_prep=self.shape_prep,
            shape_lvs=self.shape_lvs,
            shape_pex=self.shape_pex,
            cell_solid_alpha=self.cell_solid_alpha,
            cell_mark=rgba(*white, self.cell_mark_alpha),
            state_colors=state_colors,
            state_bg=state_bg,
            mono_font=self.mono_font or app_theme.font_mono,
            font_family=app_theme.font_family,
            highlight=rgba(r, g, b, self.highlight_alpha),
            highlight_text=app_theme.heading,
            tooltip_bg=_solid(app_theme, dark),
            popup_hover=_solid(app_theme, dark, 0.22),
        )

    def resolved_log_path(self) -> Path:
        return Path(self.log_path).expanduser()

    def stylesheet(self, s: MonitorStyle) -> str:
        """Scoped QSS for the monitor subtree, built only from resolved tokens."""
        return """
QWidget#monitorRoot, QFrame#monitorCard { background: transparent; }
#monitorRoot * { color: %(text)s; font-family: %(font)s; }
QLabel#monitorCaption { color: %(dim)s; font-size: 10px; letter-spacing: 0.8px; }
QLabel#monitorValue { color: %(heading)s; font-weight: 700; }
QLabel#monitorHint { color: %(dim)s; }
QScrollArea#jobMatrix {
    background: %(surface_alt)s; border: 1px solid %(rim_soft)s;
    border-radius: %(r)spx;
}
QWidget#jobMatrixContainer, QWidget#jobMatrixRow { background: transparent; }
QFrame#jobDetail {
    background: %(surface)s; border: 1px solid %(rim_soft)s;
    border-radius: %(r)spx;
}
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical {
    background: %(rim)s; border-radius: %(rs)spx; min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QTextEdit#logView {
    background: %(surface_alt)s; color: %(text)s;
    border: 1px solid %(rim_soft)s; border-radius: %(r)spx;
    selection-background-color: %(highlight)s; selection-color: %(heading)s;
    font-family: %(mono)s; font-size: 12px; padding: 6px;
}
QToolTip {
    background: %(tooltip)s; color: %(text)s;
    border: 1px solid %(rim)s; border-radius: %(rs)spx; padding: 6px 9px;
    font-family: %(font)s;
}
""" % {
            "text": s.text, "dim": s.text_dim, "heading": s.heading,
            "surface": s.surface, "surface_alt": s.surface_alt,
            "cell": s.cell_bg,
            "rim": s.rim, "rim_soft": s.rim_soft,
            "highlight": s.highlight, "tooltip": s.tooltip_bg,
            "font": s.font_family, "mono": s.mono_font,
            "r": s.radius, "rs": s.radius_sm,
        }


def _rgb(value: str):
    """``#RRGGBB`` or ``rgba(r,g,b,a)`` -> ``(r, g, b)``."""
    text = str(value).strip()
    if text.startswith("#"):
        body = text.lstrip("#")
        return tuple(int(body[i:i + 2], 16) for i in (0, 2, 4))
    import re
    match = re.match(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)", text, re.I)
    if match:
        return tuple(int(float(match.group(i))) for i in (1, 2, 3))
    return (255, 255, 255)


def _solid(theme, dark: bool, mix: float = 0.0) -> str:
    """Opaque popup colour derived from the global theme, never app-wide."""
    r, g, b = _rgb(theme.bg_mid)
    if dark:
        r, g, b = int(r * 0.72 + 6), int(g * 0.75 + 8), int(b * 0.78 + 10)
    else:
        r, g, b = (int(c * 0.42 + 255 * 0.58) for c in (r, g, b))
    if mix:
        ar, ag, ab = _rgb(theme.accent_a)
        r, g, b = (int(r * (1 - mix) + ar * mix),
                   int(g * (1 - mix) + ag * mix),
                   int(b * (1 - mix) + ab * mix))
    return "rgb(%d, %d, %d)" % (r, g, b)


# Single shared instance: "change the whole style in one place" literally means
# editing this object (or replacing it before constructing the page). Colours
# are *not* here on purpose — they follow the main window's global theme.
CONFIG = MonitorConfig()
