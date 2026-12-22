"""SMKGestura Cyber Lime Design System: centralized tokens, Light/Dark themes, and Qt Style Sheets."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

FONT_FAMILY = '"Segoe UI"'


def resolve_font_family() -> str:
    """Use Inter when installed, otherwise fall back reliably to Segoe UI."""
    if QApplication.instance() is not None:
        families = set(QFontDatabase.families())
        if "Inter" in families:
            return "Inter"
    return "Segoe UI"


# Spacing scale (multiples of 4)
SPACE_1 = 4
SPACE_2 = 8
SPACE_3 = 12
SPACE_4 = 16
SPACE_5 = 20
SPACE_6 = 24
SPACE_7 = 28
SPACE_8 = 32

# Border radii (6px - 10px)
RADIUS_SM = 6
RADIUS_MD = 8
RADIUS_LG = 10

# Typography scale
TYPE_PAGE = 20
TYPE_SECTION = 15
TYPE_COMPONENT = 14
TYPE_BODY = 13
TYPE_SECONDARY = 12
TYPE_STATUS = 11

# Brand constants
CYBER_LIME = "#B8F34B"
CYBER_LIME_HOVER = "#A6E13A"
CYBER_LIME_PRESSED = "#92C72E"
BRAND_CHARCOAL = "#171717"
NEUTRAL_GRAY = "#737373"
OFF_WHITE = "#F5F5F5"
PURE_WHITE = "#FFFFFF"

SEMANTIC_SUCCESS = "#63D471"
SEMANTIC_WARNING = "#F4B942"
SEMANTIC_ERROR = "#E85D5D"
SEMANTIC_INFO = "#5C8DFF"


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str
    surface: str
    surface_secondary: str
    text: str
    text_secondary: str
    muted: str
    border: str
    hover: str
    selected: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_text: str
    button_text: str
    input_bg: str
    preview_bg: str
    success: str
    success_text: str
    success_bg: str
    warning: str
    warning_text: str
    warning_bg: str
    error: str
    error_text: str
    error_bg: str
    info: str
    info_text: str
    info_bg: str
    disabled_text: str
    scrollbar: str


LIGHT_PALETTE = ThemePalette(
    name="light",
    bg="#F5F5F5",
    surface="#FFFFFF",
    surface_secondary="#F0F0F0",
    text="#171717",
    text_secondary="#5F5F5F",
    muted="#737373",
    border="#E4E4E4",
    hover="#EEEEEE",
    selected="#EEF9D2",
    accent=CYBER_LIME,
    accent_hover=CYBER_LIME_HOVER,
    accent_pressed=CYBER_LIME_PRESSED,
    accent_text="#3F6208",
    button_text="#171717",
    input_bg="#FFFFFF",
    preview_bg="#171717",
    success=SEMANTIC_SUCCESS,
    success_text="#1B6E2C",
    success_bg="#EAF9EC",
    warning=SEMANTIC_WARNING,
    warning_text="#8D5B00",
    warning_bg="#FEF6E2",
    error=SEMANTIC_ERROR,
    error_text="#C43131",
    error_bg="#FDECEC",
    info=SEMANTIC_INFO,
    info_text="#275AD4",
    info_bg="#ECF2FF",
    disabled_text="#A3A3A3",
    scrollbar="#D4D4D4",
)

DARK_PALETTE = ThemePalette(
    name="dark",
    bg="#171717",
    surface="#222222",
    surface_secondary="#2B2B2B",
    text="#F5F5F5",
    text_secondary="#CFCFCF",
    muted="#9A9A9A",
    border="#353535",
    hover="#303030",
    selected="#2D3D13",
    accent=CYBER_LIME,
    accent_hover=CYBER_LIME_HOVER,
    accent_pressed=CYBER_LIME_PRESSED,
    accent_text=CYBER_LIME,
    button_text="#171717",
    input_bg="#202020",
    preview_bg="#121212",
    success=SEMANTIC_SUCCESS,
    success_text=SEMANTIC_SUCCESS,
    success_bg="#1A311E",
    warning=SEMANTIC_WARNING,
    warning_text=SEMANTIC_WARNING,
    warning_bg="#352A13",
    error=SEMANTIC_ERROR,
    error_text="#F07878",
    error_bg="#381D1D",
    info=SEMANTIC_INFO,
    info_text="#7EA6FF",
    info_bg="#1B2842",
    disabled_text="#666666",
    scrollbar="#454545",
)

PALETTES = {
    "light": LIGHT_PALETTE,
    "dark": DARK_PALETTE,
}


def build_stylesheet(p: ThemePalette, font_family: str = "Segoe UI") -> str:
    return f"""
* {{
    font-family: "{font_family}";
    font-size: {TYPE_BODY}px;
    color: {p.text};
}}

QMainWindow, QDialog, QStackedWidget, QScrollArea, #page {{
    background: {p.bg};
}}
QScrollArea {{
    border: none;
}}
QToolTip {{
    background: {p.surface_secondary};
    color: {p.text};
    border: 1px solid {p.border};
    border-radius: {RADIUS_SM}px;
    padding: 5px 8px;
    font-size: {TYPE_SECONDARY}px;
}}

/* Desktop shell */
#appHeader, #appNav, #appStatus {{
    background: {p.surface};
}}
#appHeader, #appNav {{ border-bottom: 1px solid {p.border}; }}
#appStatus {{ border-top: 1px solid {p.border}; }}
#brandTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {p.text};
}}
#appNavTab, #navTool {{
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0;
    padding: 8px 12px;
    min-height: 24px;
    color: {p.text_secondary};
    font-size: {TYPE_BODY}px;
    font-weight: 500;
}}
#appNavTab:hover, #navTool:hover {{
    background: {p.hover};
    color: {p.text};
}}
#appNavTab:checked {{
    background: {p.surface};
    color: {p.text};
    font-weight: 600;
    border-bottom: 2px solid {p.accent};
}}
#appNavTab:focus, #navTool:focus {{ border: 1px solid {p.accent_hover}; }}
#workspaceToolbar {{ background: {p.surface}; border: 1px solid {p.border}; }}
#viewportPanel {{ background: {p.preview_bg}; border: 1px solid {p.border}; }}
#viewportHeader {{ background: {p.surface_secondary}; border-bottom: 1px solid {p.border}; }}
#viewportCaption, #inspectorKey {{ font-size: 10px; font-weight: 700; color: {p.muted}; }}
#inspector {{ background: {p.surface}; border: 1px solid {p.border}; border-left: none; }}
#inspectorRow {{ border-bottom: 1px solid {p.border}; }}
#inspectorValue {{ font-size: {TYPE_BODY}px; color: {p.text}; }}
#rowAction {{ color: {p.text}; font-weight: 500; }}
#appListRow {{ background: {p.surface}; border-bottom: 1px solid {p.border}; }}
#appListRow:hover {{ background: {p.hover}; }}

/* Typography */
#title {{
    font-size: {TYPE_PAGE}px;
    font-weight: 600;
    color: {p.text};
}}
#subtitle {{
    font-size: {TYPE_SECONDARY}px;
    color: {p.text_secondary};
}}
#muted {{
    font-size: {TYPE_SECONDARY}px;
    color: {p.muted};
}}
#section {{
    font-size: {TYPE_SECTION}px;
    font-weight: 600;
    color: {p.text};
}}
#componentTitle {{
    font-size: {TYPE_COMPONENT}px;
    font-weight: 600;
    color: {p.text};
}}
#rowTitle {{
    font-size: {TYPE_COMPONENT}px;
    font-weight: 600;
    color: {p.text};
}}
#statusLabel {{
    font-size: {TYPE_STATUS}px;
    font-weight: 500;
    color: {p.text_secondary};
}}
#accentText {{
    color: {p.accent_text};
    font-weight: 500;
}}
#successText {{
    color: {p.success_text};
    font-weight: 500;
}}
#warning {{
    color: {p.warning_text};
    font-weight: 500;
}}
#error {{
    color: {p.error_text};
    font-weight: 500;
}}

/* Surfaces & Cards */
#card {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: {RADIUS_LG}px;
}}
#cardSecondary {{
    background: {p.surface_secondary};
    border: 1px solid {p.border};
    border-radius: {RADIUS_MD}px;
}}
#welcomeCard {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-left: 4px solid {p.accent};
    border-radius: {RADIUS_LG}px;
}}
#bannerInfo {{
    background: {p.info_bg};
    border: 1px solid {p.info};
    border-radius: {RADIUS_MD}px;
}}
#bannerWarning {{
    background: {p.warning_bg};
    border: 1px solid {p.warning};
    border-radius: {RADIUS_MD}px;
}}
#bannerSuccess {{
    background: {p.success_bg};
    border: 1px solid {p.success};
    border-radius: {RADIUS_MD}px;
}}
#bannerError {{
    background: {p.error_bg};
    border: 1px solid {p.error};
    border-radius: {RADIUS_MD}px;
}}
#poseCard {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: {RADIUS_LG}px;
}}
#poseCard:hover {{
    background: {p.hover};
    border-color: {p.muted};
}}
#poseCard:focus {{ border: 2px solid {p.accent_hover}; }}
#poseCard[selected="true"] {{
    border: 2px solid {p.accent};
    background: {p.selected};
}}
#tileValue {{
    font-size: 20px;
    font-weight: 600;
    color: {p.text};
}}
#tileLabel {{
    color: {p.muted};
    font-size: {TYPE_STATUS}px;
    font-weight: 600;
}}
#preview {{
    background: {p.preview_bg};
    border: 1px solid {p.border};
    border-radius: {RADIUS_MD}px;
    color: #CFCFCF;
}}
#miniView {{
    background: {p.surface};
    border: 1px solid {p.border};
}}
#miniPicture {{
    background: {p.preview_bg};
    color: #CFCFCF;
}}
#miniTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {p.text};
}}
#miniTitle[tone="active"] {{
    color: {p.accent_text};
}}
#miniTitle[tone="paused"] {{
    color: {p.warning_text};
}}
#miniDetail {{
    color: {p.muted};
    font-size: {TYPE_SECONDARY}px;
}}

/* Status Badges */
#badge {{
    background: {p.surface_secondary};
    border: 1px solid {p.border};
    border-radius: {RADIUS_SM}px;
    padding: 3px 8px;
    font-size: {TYPE_STATUS}px;
    font-weight: 600;
    color: {p.text_secondary};
}}
#badge[tone="accent"] {{
    background: {p.selected};
    border-color: {p.accent};
    color: {p.accent_text};
}}
#badge[tone="success"] {{
    background: {p.success_bg};
    border-color: {p.success};
    color: {p.success_text};
}}
#badge[tone="warning"] {{
    background: {p.warning_bg};
    border-color: {p.warning};
    color: {p.warning_text};
}}
#badge[tone="error"] {{
    background: {p.error_bg};
    border-color: {p.error};
    color: {p.error_text};
}}
#badge[tone="info"] {{
    background: {p.info_bg};
    border-color: {p.info};
    color: {p.info_text};
}}

/* Buttons */
QPushButton {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: {RADIUS_MD}px;
    padding: 7px 14px;
    min-height: 20px;
    font-weight: 500;
    color: {p.text};
}}
QPushButton:hover {{
    background: {p.hover};
    border-color: {p.muted};
}}
QPushButton:pressed {{
    background: {p.surface_secondary};
}}
QPushButton:disabled {{
    color: {p.disabled_text};
    border-color: {p.border};
    background: {p.surface_secondary};
}}
QPushButton:focus {{
    border-color: {p.accent_hover};
}}
QPushButton#primary {{
    background: {p.accent};
    color: {p.button_text};
    border: 1px solid {p.accent_hover};
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background: {p.accent_hover};
}}
QPushButton#primary:pressed {{
    background: {p.accent_pressed};
}}
QPushButton#primary:disabled {{
    background: {p.surface_secondary};
    border-color: {p.border};
    color: {p.disabled_text};
}}
QPushButton#startButton {{
    background: {p.accent};
    color: {p.button_text};
    border: 1px solid {p.accent_hover};
    font-weight: 700;
    font-size: 14px;
    padding: 8px 24px;
    border-radius: {RADIUS_MD}px;
    min-height: 22px;
}}
QPushButton#startButton:hover {{
    background: {p.accent_hover};
}}
QPushButton#startButton:pressed {{
    background: {p.accent_pressed};
}}
QPushButton#startButton[running="true"] {{
    background: {p.error};
    color: #FFFFFF;
    border: 1px solid {p.error};
}}
QPushButton#startButton[running="true"]:hover {{
    background: #D44B4B;
}}
QPushButton#startButton:disabled {{
    background: {p.surface_secondary};
    border-color: {p.border};
    color: {p.disabled_text};
}}
QPushButton#danger {{
    color: {p.error_text};
    border-color: {p.border};
}}
QPushButton#danger:hover {{
    background: {p.error_bg};
    border-color: {p.error};
}}
QPushButton#filterPill {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: {RADIUS_SM}px;
    padding: 5px 12px;
    min-height: 16px;
    font-size: {TYPE_SECONDARY}px;
    color: {p.text_secondary};
}}
QPushButton#filterPill:hover {{
    background: {p.hover};
    color: {p.text};
}}
QPushButton#filterPill:checked {{
    background: {p.selected};
    border-color: {p.accent};
    color: {p.text};
    font-weight: 600;
}}
QPushButton#quickTile {{
    background: {p.surface_secondary};
    border: 1px solid {p.border};
    border-radius: {RADIUS_MD}px;
    padding: 8px 10px;
    text-align: left;
    font-size: {TYPE_SECONDARY}px;
    font-weight: 500;
}}
QPushButton#quickTile:hover {{
    background: {p.hover};
    border-color: {p.accent_hover};
}}

/* Inputs & Controls */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
    background: {p.input_bg};
    border: 1px solid {p.border};
    border-radius: {RADIUS_SM}px;
    padding: 6px 10px;
    min-height: 20px;
    color: {p.text};
    selection-background-color: {p.selected};
    selection-color: {p.text};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {{
    border-color: {p.accent_hover};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {p.surface};
    border: 1px solid {p.border};
    color: {p.text};
    selection-background-color: {p.selected};
    selection-color: {p.text};
    outline: none;
}}
QMenu {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: {RADIUS_SM}px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px;
    border-radius: 4px;
    color: {p.text};
}}
QMenu::item:selected {{
    background: {p.selected};
    color: {p.text};
}}
QMenu::item:disabled {{
    color: {p.disabled_text};
}}
QRadioButton {{
    spacing: 8px;
    color: {p.text};
}}
QListWidget::item:selected {{
    background: {p.selected};
    color: {p.text};
}}
QListWidget {{
    background: transparent;
    border: none;
    color: {p.text_secondary};
    font-size: {TYPE_SECONDARY}px;
}}
QListWidget::item {{
    padding: 5px 4px;
    border-bottom: 1px solid {p.border};
}}
QSlider::groove:horizontal {{
    background: {p.border};
    height: 4px;
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {p.accent};
    height: 4px;
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {p.accent};
    border: 1px solid {p.button_text};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 7px;
}}
QProgressBar {{
    background: {p.border};
    border: none;
    border-radius: 3px;
    max-height: 6px;
}}
QProgressBar::chunk {{
    background: {p.accent};
    border-radius: 3px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p.scrollbar};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p.muted};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""


def _build_qpalette(p: ThemePalette) -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(p.bg))
    pal.setColor(QPalette.WindowText, QColor(p.text))
    pal.setColor(QPalette.Base, QColor(p.input_bg))
    pal.setColor(QPalette.AlternateBase, QColor(p.surface_secondary))
    pal.setColor(QPalette.ToolTipBase, QColor(p.surface_secondary))
    pal.setColor(QPalette.ToolTipText, QColor(p.text))
    pal.setColor(QPalette.Text, QColor(p.text))
    pal.setColor(QPalette.Button, QColor(p.surface))
    pal.setColor(QPalette.ButtonText, QColor(p.text))
    pal.setColor(QPalette.Highlight, QColor(p.selected))
    pal.setColor(QPalette.HighlightedText, QColor(p.text))
    pal.setColor(QPalette.PlaceholderText, QColor(p.muted))
    return pal


class ThemeManager(QObject):
    """Centralized theme state supporting immediate Light/Dark switching across all widgets."""

    theme_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.mode = "light"
        self.palette = LIGHT_PALETTE

    def apply(self, mode: str, app: QApplication | None = None) -> None:
        normalized = "dark" if mode == "dark" else "light"
        self.mode = normalized
        self.palette = PALETTES[normalized]
        target = app or QApplication.instance()
        family = resolve_font_family()
        _sync_module_globals(self.palette, family)
        if target is not None:
            target.setFont(QFont(family, TYPE_BODY))
            target.setPalette(_build_qpalette(self.palette))
            target.setStyleSheet(STYLE)
        self.theme_changed.emit(normalized)


manager = ThemeManager()

# Active theme globals (default: Light Mode)
CURRENT_MODE: str = "light"
BG: str = LIGHT_PALETTE.bg
CARD: str = LIGHT_PALETTE.surface
SURFACE_2: str = LIGHT_PALETTE.surface_secondary
CARD_HOVER: str = LIGHT_PALETTE.hover
SELECTED: str = LIGHT_PALETTE.selected
BORDER: str = LIGHT_PALETTE.border
TEXT: str = LIGHT_PALETTE.text
TEXT_SECONDARY: str = LIGHT_PALETTE.text_secondary
MUTED: str = LIGHT_PALETTE.muted
ACCENT: str = LIGHT_PALETTE.accent
ACCENT_HOVER: str = LIGHT_PALETTE.accent_hover
ACCENT_PRESSED: str = LIGHT_PALETTE.accent_pressed
ACCENT_DARK: str = LIGHT_PALETTE.selected
ACCENT_TEXT: str = LIGHT_PALETTE.accent_text
BUTTON_TEXT: str = LIGHT_PALETTE.button_text
INPUT_BG: str = LIGHT_PALETTE.input_bg
PREVIEW_BG: str = LIGHT_PALETTE.preview_bg
SUCCESS: str = LIGHT_PALETTE.success
SUCCESS_TEXT: str = LIGHT_PALETTE.success_text
SUCCESS_BG: str = LIGHT_PALETTE.success_bg
AMBER: str = LIGHT_PALETTE.warning
WARNING_TEXT: str = LIGHT_PALETTE.warning_text
WARNING_BG: str = LIGHT_PALETTE.warning_bg
RED: str = LIGHT_PALETTE.error
ERROR_TEXT: str = LIGHT_PALETTE.error_text
ERROR_BG: str = LIGHT_PALETTE.error_bg
INFO: str = LIGHT_PALETTE.info
INFO_TEXT: str = LIGHT_PALETTE.info_text
INFO_BG: str = LIGHT_PALETTE.info_bg
STYLE: str = build_stylesheet(LIGHT_PALETTE)


def _sync_module_globals(p: ThemePalette, font_family: str = "Segoe UI") -> None:
    global CURRENT_MODE, BG, CARD, SURFACE_2, CARD_HOVER, SELECTED, BORDER
    global TEXT, TEXT_SECONDARY, MUTED, ACCENT, ACCENT_HOVER, ACCENT_PRESSED
    global ACCENT_DARK, ACCENT_TEXT, BUTTON_TEXT, INPUT_BG, PREVIEW_BG
    global SUCCESS, SUCCESS_TEXT, SUCCESS_BG, AMBER, WARNING_TEXT, WARNING_BG
    global RED, ERROR_TEXT, ERROR_BG, INFO, INFO_TEXT, INFO_BG, STYLE

    CURRENT_MODE = p.name
    BG = p.bg
    CARD = p.surface
    SURFACE_2 = p.surface_secondary
    CARD_HOVER = p.hover
    SELECTED = p.selected
    BORDER = p.border
    TEXT = p.text
    TEXT_SECONDARY = p.text_secondary
    MUTED = p.muted
    ACCENT = p.accent
    ACCENT_HOVER = p.accent_hover
    ACCENT_PRESSED = p.accent_pressed
    ACCENT_DARK = p.selected
    ACCENT_TEXT = p.accent_text
    BUTTON_TEXT = p.button_text
    INPUT_BG = p.input_bg
    PREVIEW_BG = p.preview_bg
    SUCCESS = p.success
    SUCCESS_TEXT = p.success_text
    SUCCESS_BG = p.success_bg
    AMBER = p.warning
    WARNING_TEXT = p.warning_text
    WARNING_BG = p.warning_bg
    RED = p.error
    ERROR_TEXT = p.error_text
    ERROR_BG = p.error_bg
    INFO = p.info
    INFO_TEXT = p.info_text
    INFO_BG = p.info_bg
    STYLE = build_stylesheet(p, font_family)


def apply_theme(mode: str, app: QApplication | None = None) -> None:
    """Apply Light or Dark theme immediately across the application."""
    manager.apply(mode, app=app)


def bind_theme(widget, callback) -> None:
    """Connect a QObject slot to theme changes (Qt auto-disconnects QObject slots on destruction)."""
    manager.theme_changed.connect(callback)
