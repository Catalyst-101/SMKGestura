"""SMKGestura desktop shell, horizontal navigation, tray, and startup."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import time

from PySide6.QtCore import (
    QEvent,
    QObject,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSplashScreen,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from config import ROOT
from gesture_control import APP_NAME, APP_TAGLINE, __version__
from gesture_control.gui import icons, theme
from gesture_control.gui import widgets as ui
from gesture_control.gui.mini_view import MiniCameraView
from gesture_control.gui.pages import (
    AppsPage,
    CalibrationPage,
    DashboardPage,
    GestureGuidePage,
    GesturesPage,
    PermissionsPage,
    PracticePage,
    SettingsPage,
)
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import StatusBadge, label
from gesture_control.shell_integration import ICON_PATH

from .spatial import Dial
from .workflows import Studio, WheelPage

log = logging.getLogger("gesture_control")

_INSTANCE_NAME = "SMKGestura-instance"
_LOG_PATH = ROOT / "user_data" / "app.log"
_ACTIVITY_SKIP_PREFIX = "[dry-run]"


class _ActivitySignals(QObject):
    message = Signal(str)


class _ActivityHandler(logging.Handler):
    """Passes log messages to the UI safely across threads."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.signals = _ActivitySignals()

    def emit(self, record: logging.LogRecord) -> None:
        text = record.getMessage()
        if not text.startswith(_ACTIVITY_SKIP_PREFIX):
            self.signals.message.emit(text)


class MainWindow(QMainWindow):
    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__()
        self.state = state
        self.controller = controller
        self.really_quit = False
        self.tray: QSystemTrayIcon | None = None
        self._tray_tip_shown = False
        self._nav_meta: list[tuple[QPushButton, str, str, str, QWidget]] = []

        # Apply persisted theme only when needed (avoids redundant QSS re-polishing)
        target_theme = "dark" if state.profile.general.theme == "dark" else "light"
        app_inst = QApplication.instance()
        if theme.CURRENT_MODE != target_theme or (app_inst is not None and not app_inst.styleSheet()):
            theme.apply_theme(target_theme, app=app_inst)

        self.setWindowTitle(f"{APP_NAME} — {APP_TAGLINE}")
        self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1240, 820)
        self.setMinimumSize(760, 560)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.top_bar = QFrame()
        self.top_bar.setObjectName("appHeader")
        self.top_bar.setFixedHeight(52)
        header = QHBoxLayout(self.top_bar)
        header.setContentsMargins(16, 4, 16, 4)
        header.setSpacing(10)
        self._brand_logo = QLabel()
        self._brand_logo.setFixedSize(30, 30)
        self._brand_logo.setAlignment(Qt.AlignCenter)
        header.addWidget(self._brand_logo)
        header.addWidget(label(APP_NAME, "brandTitle"))
        header.addStretch(1)
        self.topbar_camera_badge = StatusBadge("Camera: Offline", "neutral", "camera_off")
        header.addWidget(self.topbar_camera_badge)
        self.topbar_tracking_badge = StatusBadge("Tracking: Off", "neutral")
        header.addWidget(self.topbar_tracking_badge)
        self.theme_toggle_btn = QPushButton()
        self.theme_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.theme_toggle_btn.setToolTip("Switch between Light Mode and Dark Mode")
        self.theme_toggle_btn.clicked.connect(self.toggle_theme)
        header.addWidget(self.theme_toggle_btn)
        outer.addWidget(self.top_bar)

        self.stack = QStackedWidget()
        self.dashboard = DashboardPage(state, controller)
        self.gestures = GesturesPage(state, controller)
        from .interaction_pages import AirPage, DualPage

        self.dual = DualPage(state, controller)
        self.air = AirPage(state, controller)
        from .gaze_page import GazePage

        self.gaze = GazePage(state, controller)
        self.apps = AppsPage(state, controller)
        self.practice = PracticePage(state, controller)
        self.calibration = CalibrationPage(state, controller)
        self.permissions = PermissionsPage(state, controller)
        self.guide = GestureGuidePage(state)
        self.settings = SettingsPage(state, controller)
        self.wheel = WheelPage(state, controller)
        self.studio = Studio(state, controller)
        self.dial = Dial(True)
        self._nav = QButtonGroup(self)
        self.nav_buttons: dict[str, QPushButton] = {}

        self.nav_bar = QFrame()
        self.nav_bar.setObjectName("appNav")
        nav_layout = QHBoxLayout(self.nav_bar)
        nav_layout.setContentsMargins(12, 0, 12, 0)
        nav_layout.setSpacing(2)
        for item in (
            ("Workspace", "workspace", "Live camera and control", self.dashboard),
            ("Gestures", "gestures", "Gesture library and mappings", self.gestures),
            ("Two-Hand Mode", "dual", "Hand roles and combined practice", self.dual),
            ("Eye Gaze", "eye", "In testing · Calibration and gaze assistance", self.gaze),
            ("Air Commands", "air", "Motion library and safe testing", self.air),
            ("Command Wheel", "wheel", "Radial actions", self.wheel),
            ("Macro Studio", "studio", "Gesture sequences", self.studio),
            ("Applications", "apps", "Application profiles", self.apps),
            ("Practice", "practice", "Safe gesture training", self.practice),
            ("Settings", "settings", "Preferences and system access", self.settings),
        ):
            self._add_nav_item(nav_layout, *item)
        self.nav_buttons["Macro Studio"].hide()
        state.changed.connect(self._sync_gaze_tab)
        self._sync_gaze_tab()
        self.wheel.header.addWidget(
            ui.button("Macro Studio", self.nav_buttons["Macro Studio"].click, icon_name="studio")
        )
        self.studio.header.addWidget(
            ui.button("Command Wheel", self.nav_buttons["Command Wheel"].click, icon_name="wheel")
        )
        self.nav_buttons["Command Wheel"].setToolTip("Automation — Command Wheel and Macro Studio")
        nav_layout.addStretch(1)
        self.tools_button = QPushButton("Tools")
        self.tools_button.setObjectName("navTool")
        menu = QMenu(self.tools_button)
        self.tools_button.setMenu(menu)
        for title, page in (
            ("Calibration", self.calibration),
            ("Permissions", self.permissions),
            ("Gesture Guide", self.guide),
        ):
            self.stack.addWidget(page)
            menu.addAction(title, lambda p=page, n=title: self._select_page(n, "", p))
        nav_layout.addWidget(self.tools_button)
        outer.addWidget(self.nav_bar)
        outer.addWidget(self.stack, 1)

        self.status_bar = QFrame()
        self.status_bar.setObjectName("appStatus")
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(16, 3, 16, 3)
        self.status_text = label("Camera offline", "statusLabel")
        from PySide6.QtWidgets import QSizePolicy

        self.status_text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        status_layout.addWidget(self.status_text, 1)
        status_layout.addWidget(label("Local processing  ·  Emergency pause: Ctrl+Alt+G", "statusLabel"))
        outer.addWidget(self.status_bar)

        self.dashboard.header.addWidget(ui.button("Wheel", self.nav_buttons["Command Wheel"].click, icon_name="wheel"))
        self.gestures.page_title_label.setText("Gesture Lab")
        self.gestures.header.addWidget(ui.button("Calibrate", self.dashboard.calibrate_quick_btn.click))
        self.dashboard.calibrate_quick_btn.clicked.connect(
            lambda: self._select_page("Calibration", "", self.calibration)
        )
        self.gestures.on_practice = self._open_practice
        self.settings.open_permissions = lambda: self._select_page("Permissions", "", self.permissions)
        self.nav_buttons["Workspace"].setChecked(True)
        self._select_page("Workspace", "Live camera and control", self.dashboard)

        self.mini_view = MiniCameraView(state, controller)
        controller.state_changed.connect(self._on_state)
        controller.stats_ready.connect(self._on_stats)
        controller.failed.connect(self._on_failed)
        state.changed.connect(self._sync_mini_view)
        theme.bind_theme(self, self._on_theme_changed)

        self._refresh_theme_assets()
        self._on_state(controller.status)

        self.destroyed.connect(self.dial.deleteLater)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.sync_tools)
        self.poll.start(40)
        from .annotation_controller import AnnotationController
        from .features import Feedback

        self.feedback = Feedback()
        self.annotation = AnnotationController(self, state, controller)
        from .strings_overlay import StringsController

        self.strings = StringsController(self, state, controller)
        self.last_tool = ""
        self.note_until = 0
        self.flash_until = 0

    def sync_tools(self):
        c = self.controller
        phone = c.phone
        notice = (
            (
                "Phone off · paired"
                if phone.paused and not phone.deadline
                else "Phone live"
                if phone.live()
                else phone.status
            )
            if phone.active
            else ""
        )
        if notice != getattr(self, "phone_notice", ""):
            self.phone_notice = notice
            if not notice:
                self._on_state(c.status)
        if notice:
            self.topbar_camera_badge.set_status(notice[:29], "success" if phone.live() else "info", "camera")
            if not c.is_active:
                self.status_text.setText(notice + " · Tracking stopped · Settings → Connect Phone")
        e = c.engine if c.status == c.RUNNING else None
        if getattr(e, "gaze", None) and not any(
            (
                s.geometry().x(),
                s.geometry().y(),
                round(s.geometry().width() * s.devicePixelRatio()),
                round(s.geometry().height() * s.devicePixelRatio()),
                s.name(),
                s.devicePixelRatio(),
            )
            == e.screen
            for s in self.screen().virtualSiblings()
        ):
            c.stop()
            self.status_text.setText("Display changed · restart and recalibrate gaze")
            self.feedback.hide()
            return
        self.strings.sync()
        if not c.strings_active:
            self.feedback.sync(getattr(e, "controls", None) if not c.practice else None)
        tools = getattr(e, "tools", None)
        hand = self.dashboard.spatial.hand
        sample = getattr(e, "latest", None)
        live = sample and time.monotonic() - sample[0] < 0.6
        points = sample[1] if live else None
        hand.update_scene(getattr(e, "scene", None), points, time.monotonic())
        if c.strings_active or getattr(e, "instrument", False):
            self.feedback.hide()
            self.dial.hide()
            self.topbar_tracking_badge.set_status("Air Strings", "info")
            self.status_text.setText(
                "Air Strings · Mouse control" if not e else "Air Strings · Desktop actions suspended"
            )
            return
        if c.ink.active:
            self.dial.hide()
            self.status_text.setText("Annotation active  ·  " + self.annotation.btn.toolTip())
            return
        if tools and tools.test and not e.mapper.paused:
            m = next((m for m in e.profile.macros if m.id == tools.test), None)
            step = len(tools.sequence.path)
            self.studio.show_target(
                m.trigger[step] if m and step < len(m.trigger) and not tools.locked and not tools.running else None
            )
        else:
            self.studio.show_target(None)
        if not tools or e.mapper.paused or e.inhibit:
            self.dial.hide()
            return
        wheel, selected = e.profile.wheel, tools.selected
        if selected is not None and not 0 <= selected < len(wheel.slots):
            selected = None
        if tools.active and live:
            self.dial.feedback = ""
            self.dial.wheel = wheel
            self.dial.index = selected
            if not self.dial.isVisible():
                self.dial.popup()
            self.dial.update()
        elif self.dial.isVisible():
            if not self.dial.feedback and live and not tools.active:
                self.flash_until = time.monotonic() + 0.55
                self.dial.feedback = tools.note[:32]
                self.dial.update()
            elif not live or time.monotonic() > self.flash_until:
                self.dial.hide()
        runner = e.router.runner
        mode = (
            "Wheel"
            if tools.active
            else "Workflow"
            if runner.busy
            else "Sequence"
            if tools.sequence.path
            else "Macro test"
            if tools.test
            else ""
        )
        if mode:
            self.dashboard._fields["Operating mode"].setText(mode)
            if live and sample[2]:
                r = sample[2]
                self.dashboard._fields["Gesture"].setText(
                    e.profile.gesture_name(r.custom) if r.custom else r.gesture.value
                )
            self.dashboard._fields["Assigned action"].setText(
                wheel.slots[selected].title if tools.active and selected is not None else mode
            )
        note = runner.status if runner.busy else tools.note
        if tools.locked:
            note += "  /  Release to neutral"
        if note != self.last_tool:
            self.note_until = time.monotonic() + 3
            self.last_tool = note
            if note:
                self.dashboard.add_activity(note)
                self.studio.status.setText(note)
        if not mode and not tools.locked and time.monotonic() > self.note_until:
            note = ""
        if (
            getattr(e, "controls", None)
            and (e.profile.features.dual or getattr(e, "gaze", None))
            and not note
            and not mode
        ):
            self.status_text.setText(("Practice  /  " if c.practice else "") + e.controls.status)
            return
        if not note and not mode:
            state = getattr(getattr(e, "controls", None), "cursor_state", "Active control")
            self.status_text.setText(("Practice simulation · " if c.practice else "") + state)
        if note or mode:
            self.status_text.setText(("Simulation  /  " if c.practice else "") + (note or mode)[:78])

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh_theme_assets()

    def _add_nav_item(self, layout: QHBoxLayout, name: str, icon_name: str, subtitle: str, page: QWidget) -> None:
        self.stack.addWidget(page)
        nav = QPushButton(name)
        nav.setObjectName("appNavTab")
        nav.setCheckable(True)
        nav.setCursor(Qt.PointingHandCursor)
        nav.setIconSize(QSize(17, 17))
        nav.setToolTip(f"{name} — {subtitle}")
        nav.clicked.connect(lambda _=False, n=name, s=subtitle, p=page: self._select_page(n, s, p))
        self._nav.addButton(nav)
        layout.addWidget(nav)
        self.nav_buttons[name] = nav
        self._nav_meta.append((nav, name, icon_name, subtitle, page))

    def _sync_gaze_tab(self) -> None:
        enabled = self.state.profile.general.gaze_enabled
        self.nav_buttons["Eye Gaze"].setVisible(enabled)
        if not enabled and self.stack.currentWidget() is self.gaze:
            self.nav_buttons["Workspace"].click()

    def _select_page(self, name: str, subtitle: str, page: QWidget) -> None:
        if page is self.gaze and not self.state.profile.general.gaze_enabled:
            return
        if (
            page in (self.practice, self.calibration)
            and self.controller.is_active
            and (not self.controller.practice or getattr(self.controller.engine, "gaze", None))
        ):
            self.controller.stop()
        self.stack.setCurrentWidget(page)
        for nav, _, _, _, target in self._nav_meta:
            nav.setChecked(target is (self.wheel if page is self.studio else page))
        self._refresh_nav_icons()

    def _open_practice(self, gesture_id: str) -> None:
        self.practice.select_gesture(gesture_id)
        self._select_page("Practice", "Safe gesture training", self.practice)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        compact = self.width() < 1210
        for nav, name, _, _, _ in self._nav_meta:
            nav.setText(
                (
                    ""
                    if self.width() < 980
                    else {
                        "Two-Hand Mode": "Hands",
                        "Eye Gaze": "Gaze",
                        "Air Commands": "Draw",
                        "Command Wheel": "Wheel",
                        "Applications": "Apps",
                    }.get(name, name)
                )
                if compact
                else {"Gestures": "Gesture Lab", "Command Wheel": "Automation"}.get(name, name)
            )
            nav.setAccessibleName(name)
            nav.setMinimumWidth(42 if compact else 0)
        self.tools_button.setText("" if compact else "Tools")
        self.tools_button.setIcon(icons.line_icon("settings", 17, theme.TEXT_SECONDARY))
        self.tools_button.setToolTip("Calibration, Permissions, Gesture Guide")

    def toggle_theme(self) -> None:
        next_mode = "dark" if theme.CURRENT_MODE == "light" else "light"
        self.state.profile.general.theme = next_mode
        theme.apply_theme(next_mode)
        self.state.save()

    def _refresh_nav_icons(self) -> None:
        for nav, _name, icon_name, _subtitle, _page in self._nav_meta:
            checked = nav.isChecked()
            color = theme.ACCENT_TEXT if checked else theme.TEXT_SECONDARY
            nav.setIcon(icons.line_icon(icon_name, 18, color))

    def _refresh_theme_assets(self) -> None:
        is_dark = theme.CURRENT_MODE == "dark"
        logo_file = ROOT / "assets" / ("logo_dark.png" if is_dark else "logo_light.png")
        if logo_file.exists():
            self._brand_logo.setPixmap(
                QPixmap(str(logo_file)).scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        self.theme_toggle_btn.setText("Light" if is_dark else "Dark")
        self.theme_toggle_btn.setIcon(icons.line_icon("sun" if is_dark else "moon", 15, theme.TEXT_SECONDARY))
        self._refresh_nav_icons()
        self._on_state(self.controller.status)

    def _sync_mini_view(self) -> None:
        general = self.state.profile.general
        out_of_sight = not self.isVisible() or self.isMinimized()
        running = self.controller.is_active and not self.controller.silent
        wanted = (
            out_of_sight
            and running
            and general.show_preview
            and general.pin_camera
            and not self.controller.strings_active
        )
        self.controller.set_compact_preview(wanted)
        if wanted:
            self.mini_view.pin()
        else:
            self.mini_view.unpin()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            self._sync_mini_view()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_mini_view()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sync_mini_view()

    def _on_state(self, status: str) -> None:
        c = EngineController
        if status == c.RUNNING and self.controller.practice:
            text = "Practice Mode: safe simulation"
            self.topbar_camera_badge.set_status("Camera: Live", "success", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Practice", "info", "practice")
        elif status == c.RUNNING:
            text = "Active Control: camera live"
            self.topbar_camera_badge.set_status("Camera: Live", "success", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Active", "accent", "check")
        elif status == c.STARTING:
            text = "Starting camera..."
            self.topbar_camera_badge.set_status("Camera: Starting", "info", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Starting", "info")
        elif status == c.STOPPING:
            text = "Stopping..."
            self.topbar_camera_badge.set_status("Camera: Stopping", "neutral", "camera_off")
            self.topbar_tracking_badge.set_status("Tracking: Stopping", "neutral")
        else:
            text = "Idle · camera offline"
            self.topbar_camera_badge.set_status("Camera: Offline", "neutral", "camera_off")
            self.topbar_tracking_badge.set_status("Tracking: Off", "neutral")

        self.status_text.setText(text)
        self._sync_tray()
        self._sync_mini_view()

    def _on_stats(self, stats) -> None:
        if self.controller.status != EngineController.RUNNING:
            return
        if stats.status.mode.value == "PAUSED":
            self.topbar_tracking_badge.set_status("Tracking: Paused", "warning", "pause")
            self.status_text.setText("Paused · gestures ignored")
        elif self.controller.ink.active:
            self.topbar_tracking_badge.set_status("Annotation", "info", "check")
        elif self.controller.practice:
            self.topbar_tracking_badge.set_status("Tracking: Practice", "info", "practice")
        else:
            self.topbar_tracking_badge.set_status("Tracking: Active", "accent", "check")

    def _on_failed(self, error: str) -> None:
        self.dashboard.add_activity(f"Error: {error}")
        if self.isVisible():
            ui.show_error(self, f"{APP_NAME} stopped", error)
        elif self.tray is not None:
            self.tray.showMessage(f"{APP_NAME} stopped", error, QSystemTrayIcon.Warning)

    def setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QIcon(str(ICON_PATH)), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        menu.addAction(f"Open {APP_NAME}", self.show_window)
        self.tray_start = QAction("Start Tracking", self)
        self.tray_start.triggered.connect(self.dashboard._toggle_engine)
        menu.addAction(self.tray_start)
        self.tray_pause = QAction("Pause or Resume", self)
        self.tray_pause.triggered.connect(self.controller.toggle_pause)
        menu.addAction(self.tray_pause)
        menu.addAction("Toggle Air Strings", self.strings.toggle)
        menu.addSeparator()
        menu.addAction(f"Quit {APP_NAME}", self.quit_app)
        self.tray.setContextMenu(menu)
        self._tray_menu = menu
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()
        self._sync_tray()

    def _sync_tray(self) -> None:
        if self.tray is None:
            return
        active = self.controller.is_active
        self.tray_start.setText("Stop Tracking" if active else "Start Tracking")
        self.tray_pause.setEnabled(self.controller.status == EngineController.RUNNING)
        state = "tracking active" if active else "idle"
        self.tray.setToolTip(f"{APP_NAME}: {state}")

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_window()

    def show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        keep_running = self.state.profile.general.close_to_tray and self.tray is not None
        if keep_running and not self.really_quit:
            event.ignore()
            self.hide()
            if not self._tray_tip_shown:
                self._tray_tip_shown = True
                status = "running in the background" if self.controller.is_active else "minimized to the tray"
                self.tray.showMessage(
                    APP_NAME,
                    f"{APP_NAME} is {status}. Right-click the tray icon to stop tracking or quit.",
                    QSystemTrayIcon.Information,
                )
            return
        self.strings.close()
        self.feedback.close()
        self.annotation.shutdown()
        self.mini_view.unpin()
        self.poll.stop()
        self.dial.hide()
        self.controller.shutdown()
        if self.tray is not None:
            self.tray.hide()
        event.accept()
        QApplication.quit()

    def quit_app(self) -> None:
        self.really_quit = True
        self.close()


def _setup_logging() -> _ActivityHandler:
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    file_handler = logging.handlers.RotatingFileHandler(_LOG_PATH, maxBytes=500_000, backupCount=1, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(file_handler)
    activity = _ActivityHandler()
    log.addHandler(activity)
    log.propagate = False
    return activity


def _claim_single_instance(app: QApplication) -> QLocalServer | None:
    socket = QLocalSocket()
    socket.connectToServer(_INSTANCE_NAME)
    if socket.waitForConnected(300):
        socket.write(b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return None
    QLocalServer.removeServer(_INSTANCE_NAME)
    server = QLocalServer(app)
    server.listen(_INSTANCE_NAME)
    return server


def _create_splash(mode: str) -> QSplashScreen:
    pal = theme.PALETTES.get(mode, theme.LIGHT_PALETTE)
    pm = QPixmap(420, 220)
    pm.fill(QColor(pal.surface))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(pal.border))
    p.drawRect(0, 0, 419, 219)
    p.fillRect(0, 0, 420, 4, QColor(theme.CYBER_LIME))

    logo_file = ROOT / "assets" / ("logo_dark.png" if mode == "dark" else "logo_light.png")
    if logo_file.exists():
        logo = QPixmap(str(logo_file)).scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap(32, 56, logo)

    p.setPen(QColor(pal.text))
    p.setFont(QFont("Inter", 20, QFont.Bold))
    p.drawText(114, 82, APP_NAME)
    p.setPen(QColor(pal.accent_text))
    p.setFont(QFont("Inter", 11, QFont.Medium))
    p.drawText(114, 106, APP_TAGLINE)
    p.setPen(QColor(pal.muted))
    p.setFont(QFont("Inter", 10))
    p.drawText(32, 184, f"Initializing workspace... v{__version__}")
    p.end()
    return QSplashScreen(pm)


def run_app(argv: list[str]) -> int:
    os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SMKGestura.App")

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    server = _claim_single_instance(app)
    if server is None:
        return 0

    activity = _setup_logging()
    state = AppState()
    theme.apply_theme(state.profile.general.theme, app=app)

    splash = None
    if "--minimized" not in argv:
        splash = _create_splash(state.profile.general.theme)
        splash.show()
        app.processEvents()

    controller = EngineController(state)
    window = MainWindow(state, controller)
    activity.signals.message.connect(window.dashboard.add_activity)
    window.annotation.listen()
    window.setup_tray()
    server.newConnection.connect(window.show_window)

    def report_crash(kind, value, traceback) -> None:
        log.error("Unexpected error", exc_info=(kind, value, traceback))
        ui.show_error(window, "Unexpected Error", f"{value}\n\nDetails are in {_LOG_PATH}")

    sys.excepthook = report_crash

    if "--minimized" not in argv:
        window.show()
        if splash is not None:
            splash.finish(window)
    if state.load_warning:
        window.dashboard.add_activity(state.load_warning)
        if window.isVisible():
            ui.notify(window, "Settings", state.load_warning)
    if state.profile.general.start_engine_on_launch:
        controller.start(practice=state.profile.general.practice_mode)
    return app.exec()
