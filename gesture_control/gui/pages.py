"""Public export barrel for all SMKGestura GUI pages and helpers."""

from gesture_control.gui.page_apps import AppOverridesDialog, AppsPage, connected_summary
from gesture_control.gui.page_calibration import CalibrationPage
from gesture_control.gui.page_dashboard import DashboardPage
from gesture_control.gui.page_gestures import (
    DemoDialog,
    GesturesPage,
    gesture_display_name,
    gesture_summary,
)
from gesture_control.gui.page_practice import PracticePage
from gesture_control.gui.page_system import (
    AboutPage,
    GestureGuidePage,
    PermissionsPage,
    SettingsPage,
)

__all__ = [
    "AboutPage",
    "AppOverridesDialog",
    "AppsPage",
    "CalibrationPage",
    "DashboardPage",
    "DemoDialog",
    "GestureGuidePage",
    "GesturesPage",
    "PermissionsPage",
    "PracticePage",
    "SettingsPage",
    "connected_summary",
    "gesture_display_name",
    "gesture_summary",
]
