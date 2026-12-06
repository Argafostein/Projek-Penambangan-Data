"""Design system terpusat (palet warna, QSS stylesheet, dan generator ikon vektor SVG)."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Palet warna resmi aplikasi scientific desktop
PRIMARY_BG = "#F8FAFC"
SIDEBAR_BG = "#142438"
SIDEBAR_HOVER = "#1E334D"
SIDEBAR_BORDER = "#1E3A5F"
ACCENT_PRIMARY = "#2563EB"
ACCENT_HOVER = "#1D4ED8"
CARD_BG = "#FFFFFF"
TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#64748B"
BORDER_COLOR = "#E2E8F0"
INPUT_BORDER = "#CBD5E1"
SUCCESS = "#15803D"
SUCCESS_BG = "#DCFCE7"
WARNING = "#D97706"
WARNING_BG = "#FEF3C7"
ERROR = "#DC2626"
ERROR_BG = "#FEE2E2"
NEUTRAL_BG = "#F1F5F9"

APP_STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {PRIMARY_BG};
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 9.5pt;
}}

QScrollArea {{
    border: none;
    background-color: {PRIMARY_BG};
}}

QMenuBar {{
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
    border-bottom: 1px solid {BORDER_COLOR};
    padding: 2px 6px;
}}

QMenuBar::item {{
    padding: 5px 10px;
    border-radius: 4px;
}}

QMenuBar::item:selected {{
    background-color: {NEUTRAL_BG};
}}

QMenu {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 20px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: #DBEAFE;
    color: {TEXT_PRIMARY};
}}

/* Header Aplikasi */
QFrame#appHeader {{
    background-color: {CARD_BG};
    border-bottom: 1px solid {BORDER_COLOR};
}}

QLabel#appHeaderTitle {{
    font-size: 12pt;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#appHeaderSubtitle {{
    font-size: 8.5pt;
    color: {TEXT_SECONDARY};
}}

QLabel#headerPill {{
    background-color: {NEUTRAL_BG};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}

/* Sidebar Navigasi Navy */
QFrame#sidebarContainer {{
    background-color: {SIDEBAR_BG};
    border-right: 1px solid {SIDEBAR_BORDER};
}}

QLabel#sidebarBrand {{
    color: #F8FAFC;
    font-size: 9.5pt;
    font-weight: 700;
    letter-spacing: 0.6px;
    padding: 12px 14px 6px 14px;
    background-color: transparent;
}}

QLabel#sidebarSubBrand {{
    color: #94A3B8;
    font-size: 8pt;
    padding: 0px 14px 10px 14px;
    border-bottom: 1px solid {SIDEBAR_BORDER};
    background-color: transparent;
}}

QListWidget#navSidebar {{
    background-color: {SIDEBAR_BG};
    color: #E2E8F0;
    border: none;
    outline: none;
    padding: 8px;
    font-size: 9.5pt;
}}

QListWidget#navSidebar::item {{
    padding: 8px 10px;
    margin: 2px 0px;
    border-radius: 6px;
    border-left: 3px solid transparent;
}}

QListWidget#navSidebar::item:hover {{
    background-color: {SIDEBAR_HOVER};
}}

QListWidget#navSidebar::item:selected {{
    background-color: {ACCENT_PRIMARY};
    color: #FFFFFF;
    font-weight: 600;
    border-left: 3px solid #93C5FD;
}}

/* Heading Halaman */
QLabel#pageTitle {{
    font-size: 15pt;
    font-weight: 700;
    color: {TEXT_PRIMARY};
    background-color: transparent;
}}

QLabel#pageSubtitle {{
    font-size: 9pt;
    color: {TEXT_SECONDARY};
    background-color: transparent;
}}

QLabel#presetBadge {{
    background-color: #DBEAFE;
    color: #1E40AF;
    border: 1px solid #BFDBFE;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 700;
}}

/* Card Permukaan */
QFrame#sectionCard, QFrame#metricCard, QFrame#qualityCard, QFrame#emptyStateCard {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
}}

QFrame#sectionCard QLabel, QFrame#metricCard QLabel, QFrame#qualityCard QLabel, QFrame#emptyStateCard QLabel {{
    background-color: transparent;
}}

QLabel#sectionHeading {{
    font-size: 10.5pt;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#mutedText {{
    color: {TEXT_SECONDARY};
    font-size: 8.5pt;
}}

QLabel#metricTitle {{
    color: {TEXT_SECONDARY};
    font-size: 8.5pt;
    font-weight: 600;
}}

QLabel#metricValue {{
    color: {TEXT_PRIMARY};
    font-size: 14pt;
    font-weight: 700;
}}

/* Status Pill Badges */
QLabel#statusBadge {{
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 600;
    border: 1px solid {BORDER_COLOR};
    background-color: {NEUTRAL_BG};
    color: {TEXT_SECONDARY};
}}
QLabel#statusBadge[statusVariant="info"] {{
    background-color: #DBEAFE;
    color: #1D4ED8;
    border-color: #BFDBFE;
}}
QLabel#statusBadge[statusVariant="success"] {{
    background-color: {SUCCESS_BG};
    color: {SUCCESS};
    border-color: #BBF7D0;
}}
QLabel#statusBadge[statusVariant="warning"] {{
    background-color: {WARNING_BG};
    color: {WARNING};
    border-color: #FDE68A;
}}
QLabel#statusBadge[statusVariant="error"] {{
    background-color: {ERROR_BG};
    color: {ERROR};
    border-color: #FECACA;
}}

/* Banner Info / Preset / Peringatan */
QFrame#infoBanner {{
    background-color: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 8px;
}}
QFrame#infoBanner QLabel {{
    background-color: transparent;
    color: #1E3A8A;
}}

QFrame#warningBanner {{
    background-color: #FFFBEB;
    border: 1px solid #FDE68A;
    border-radius: 8px;
}}
QFrame#warningBanner QLabel {{
    background-color: transparent;
    color: #92400E;
}}

/* Tombol */
QPushButton {{
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
    border: 1px solid {INPUT_BORDER};
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {NEUTRAL_BG};
    border-color: #94A3B8;
}}

QPushButton:pressed {{
    background-color: #E2E8F0;
}}

QPushButton:disabled {{
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: {BORDER_COLOR};
}}

QPushButton[variant="primary"] {{
    background-color: {ACCENT_PRIMARY};
    color: #FFFFFF;
    border: 1px solid {ACCENT_PRIMARY};
}}

QPushButton[variant="primary"]:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}

QPushButton[variant="primary"]:disabled {{
    background-color: #93C5FD;
    border-color: #93C5FD;
    color: #EFF6FF;
}}

/* Input & Dropdown */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QListWidget {{
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
    border: 1px solid {INPUT_BORDER};
    border-radius: 6px;
    padding: 5px 8px;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{
    border: 1.5px solid {ACCENT_PRIMARY};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

/* Tabs */
QTabWidget::pane {{
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    background-color: {CARD_BG};
    padding: 6px;
    top: -1px;
}}

QTabBar::tab {{
    background-color: {NEUTRAL_BG};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_COLOR};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 7px 14px;
    margin-right: 4px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background-color: {CARD_BG};
    color: {ACCENT_PRIMARY};
    border-bottom: 2px solid {ACCENT_PRIMARY};
}}

/* Tabel */
QTableView {{
    background-color: {CARD_BG};
    alternate-background-color: #F8FAFC;
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
    gridline-color: {BORDER_COLOR};
    selection-background-color: #DBEAFE;
    selection-color: {TEXT_PRIMARY};
}}

QHeaderView::section {{
    background-color: {NEUTRAL_BG};
    color: #334155;
    font-weight: 700;
    padding: 6px 8px;
    border: none;
    border-right: 1px solid {BORDER_COLOR};
    border-bottom: 1px solid {BORDER_COLOR};
}}

/* Progress bar (Skala netral kartu metrik & status bar) */
QProgressBar {{
    border: 1px solid {BORDER_COLOR};
    border-radius: 4px;
    background-color: {NEUTRAL_BG};
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {ACCENT_PRIMARY};
    border-radius: 3px;
}}

QProgressBar#qualityScaleBar {{
    border: none;
    border-radius: 3px;
    background-color: #E2E8F0;
    max-height: 6px;
    min-height: 6px;
}}

QProgressBar#qualityScaleBar::chunk {{
    background-color: #475569;
    border-radius: 3px;
}}

/* Petri Net Viewer */
QGraphicsView#petriCanvas {{
    background-color: #FFFFFF;
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
}}

QFrame#petriLegend {{
    background-color: {NEUTRAL_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
}}

QStatusBar {{
    background-color: {CARD_BG};
    color: {TEXT_SECONDARY};
    border-top: 1px solid {BORDER_COLOR};
}}

/* ScrollBar minimalis */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    border-radius: 5px;
    min-width: 24px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
"""

_SVG_PATHS: dict[str, str] = {
    "dataset": '<path d="M4 6c0-1.66 3.58-3 8-3s8 1.34 8 3v12c0 1.66-3.58 3-8 3s-8-1.34-8-3V6zm0 4c0 1.66 3.58 3 8 3s8-1.34 8-3M4 14c0 1.66 3.58 3 8 3s8-1.34 8-3" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "overview": '<rect x="3" y="12" width="4" height="8" rx="1" fill="none" stroke="{c}" stroke-width="1.8"/><rect x="10" y="7" width="4" height="13" rx="1" fill="none" stroke="{c}" stroke-width="1.8"/><rect x="17" y="4" width="4" height="16" rx="1" fill="none" stroke="{c}" stroke-width="1.8"/>',
    "discovery": '<circle cx="5" cy="12" r="2.5" fill="none" stroke="{c}" stroke-width="1.8"/><rect x="10" y="5" width="4" height="4" rx="0.8" fill="none" stroke="{c}" stroke-width="1.8"/><rect x="10" y="15" width="4" height="4" rx="0.8" fill="none" stroke="{c}" stroke-width="1.8"/><circle cx="19" cy="12" r="2.5" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M7.3 10.8L10 7.5M7.3 13.2L10 16.5M14 7.5L16.7 10.8M14 16.5L16.7 13.2" fill="none" stroke="{c}" stroke-width="1.6"/>',
    "exercise": '<path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2M9 12h6M9 16h4" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "explorer": '<circle cx="11" cy="11" r="6" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M15.5 15.5L20 20" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    "export": '<path d="M12 4v10m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 002 2h12a2 2 0 002-2v-2" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "zoom_in": '<circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M15.5 15.5L20 20M10.5 7.5v6M7.5 10.5h6" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "zoom_out": '<circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M15.5 15.5L20 20M7.5 10.5h6" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "fit": '<path d="M4 9V5h4M20 9V5h-4M4 15v4h4M20 15v4h-4" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "reset": '<path d="M4 12a8 8 0 102.3-5.6L4 8.5M4 4v4.5h4.5" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "play": '<polygon points="6,4 20,12 6,20" fill="{c}"/>',
    "check": '<path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "upload": '<path d="M12 16V6m0 0l-4 4m4-4l4 4M4 17v2a2 2 0 002 2h12a2 2 0 002-2v-2" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
}


def make_icon(kind: str, color: str = "#E2E8F0", size: int = 18) -> QIcon:
    """Bangun QIcon vektor tajam dari definisi SVG internal tanpa dependensi eksternal."""
    body = _SVG_PATHS.get(kind, _SVG_PATHS["dataset"]).format(c=color)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'.encode("utf-8")
    renderer = QSvgRenderer(QByteArray(svg))
    pix = QPixmap(QSize(size, size))
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)
