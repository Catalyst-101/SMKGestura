"""SMKGestura main application shell, collapsible sidebar, top bar, system tray, and startup."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QSize,
    Qt,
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
    AboutPage,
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

log = logging.getLogger("gesture_control")

_INSTANCE_NAME = "SMKGestura-instance"
_LOG_PATH = ROOT / "user_data" / "app.log"
_ACTIVITY_SKIP_PREFIX = "[dry-run]"
_SIDEBAR_EXPANDED_W = 248
_SIDEBAR_COLLAPSED_W = 66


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
        self._sidebar_collapsed = False
        self._nav_meta: list[tuple[QPushButton, str, str, str, QWidget]] = []
        self._section_headers: list[QLabel] = []

        # Apply persisted theme only when needed (avoids redundant QSS re-polishing)
        target_theme = "dark" if state.profile.general.theme == "dark" else "light"
        app_inst = QApplication.instance()
        if theme.CURRENT_MODE != target_theme or (app_inst is not None and not app_inst.styleSheet()):
            theme.apply_theme(target_theme, app=app_inst)

        self.setWindowTitle(f"{APP_NAME} — {APP_TAGLINE}")
        self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1240, 820)
        self.setMinimumSize(940, 620)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Collapsible Left Sidebar
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(_SIDEBAR_EXPANDED_W)
        self.sidebar.setMaximumWidth(_SIDEBAR_EXPANDED_W)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(10, 14, 10, 12)
        side.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        self._brand_logo = QLabel()
        self._brand_logo.setFixedSize(32, 32)
        self._brand_logo.setAlignment(Qt.AlignCenter)
        brand_row.addWidget(self._brand_logo)

        self._brand_text = QWidget()
        bt = QVBoxLayout(self._brand_text)
        bt.setContentsMargins(0, 0, 0, 0)
        bt.setSpacing(0)
        bt.addWidget(label(APP_NAME, "brandTitle"))
        bt.addWidget(label(APP_TAGLINE, "brandTagline"))
        brand_row.addWidget(self._brand_text, 1)

        self.collapse_button = QPushButton()
        self.collapse_button.setObjectName("sidebarCollapseBtn")
        self.collapse_button.setFixedSize(26, 26)
        self.collapse_button.setCursor(Qt.PointingHandCursor)
        self.collapse_button.setToolTip("Collapse sidebar")
        self.collapse_button.clicked.connect(self.toggle_sidebar)
        brand_row.addWidget(self.collapse_button)
        side.addLayout(brand_row)
        side.addSpacing(10)

        # Pages
        self.stack = QStackedWidget()
        self.dashboard = DashboardPage(state, controller)
        self.gestures = GesturesPage(state, controller)
        self.apps = AppsPage(state, controller)
        self.practice = PracticePage(state, controller)
        self.calibration = CalibrationPage(state, controller)
        self.permissions = PermissionsPage(state, controller)
        self.guide = GestureGuidePage(state)
        self.settings = SettingsPage(state, controller)
        self.about = AboutPage()

        self._nav = QButtonGroup(self)
        self.nav_buttons: dict[str, QPushButton] = {}

        workspace_items = (
            ("Dashboard", "dashboard", "Live control center & camera feed", self.dashboard),
            ("Gestures", "gestures", "Built-in & custom gesture library", self.gestures),
            ("Applications", "apps", "Per-app profiles & gesture overrides", self.apps),
            ("Practice", "practice", "Safe rehearsal & aiming sandbox", self.practice),
        )
        config_items = (
            ("Calibration", "calibration", "Fit pinch & volume thresholds", self.calibration),
            ("Permissions", "permissions", "System & input access controls", self.permissions),
        )
        bottom_items = (
            ("Gesture Guide", "guide", "Visual reference & tips", self.guide),
            ("Settings", "settings", "Appearance, camera & startup", self.settings),
            ("About", "about", "Version, privacy & licenses", self.about),
        )

        self._add_nav_section(side, "WORKSPACE", workspace_items)
        side.addSpacing(6)
        self._add_nav_section(side, "CONFIGURATION", config_items)
        side.addStretch(1)
        self._add_nav_section(side, "SUPPORT & SYSTEM", bottom_items)
        side.addSpacing(8)

        # Sidebar footer status box
        self._sidebar_footer = QFrame()
        self._sidebar_footer.setObjectName("sidebarFooter")
        sf_layout = QHBoxLayout(self._sidebar_footer)
        sf_layout.setContentsMargins(10, 8, 10, 8)
        sf_layout.setSpacing(8)
        self._footer_icon = QLabel()
        sf_layout.addWidget(self._footer_icon)
        self.sidebar_status = label("", "sidebarStatus", wrap=True)
        sf_layout.addWidget(self.sidebar_status, 1)
        side.addWidget(self._sidebar_footer)

        # Legacy button aliases so existing callers/tests work seamlessly
        self.nav_buttons["Home"] = self.nav_buttons["Dashboard"]
        self.nav_buttons["Apps"] = self.nav_buttons["Applications"]

        # Right area: Compact Top Bar + Main Content Stack
        right_shell = QWidget()
        right_layout = QVBoxLayout(right_shell)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.top_bar = QFrame()
        self.top_bar.setObjectName("topBar")
        self.top_bar.setFixedHeight(54)
        top_layout = QHBoxLayout(self.top_bar)
        top_layout.setContentsMargins(24, 8, 24, 8)
        top_layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        self.topbar_title = label("Dashboard", "topBarTitle")
        self.topbar_subtitle = label("Live control center & camera feed", "topBarSubtitle")
        title_col.addWidget(self.topbar_title)
        title_col.addWidget(self.topbar_subtitle)
        top_layout.addLayout(title_col, 1)

        self.topbar_camera_badge = StatusBadge("Camera: Offline", "neutral", "camera_off")
        top_layout.addWidget(self.topbar_camera_badge)
        self.topbar_tracking_badge = StatusBadge("Tracking: Off", "neutral")
        top_layout.addWidget(self.topbar_tracking_badge)

        self.topbar_action_btn = QPushButton("Start")
        self.topbar_action_btn.setCursor(Qt.PointingHandCursor)
        self.topbar_action_btn.setObjectName("primary")
        self.topbar_action_btn.clicked.connect(self.dashboard._toggle_engine)
        top_layout.addWidget(self.topbar_action_btn)

        self.theme_toggle_btn = QPushButton()
        self.theme_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.theme_toggle_btn.setToolTip("Switch between Light Mode and Dark Mode")
        self.theme_toggle_btn.clicked.connect(self.toggle_theme)
        top_layout.addWidget(self.theme_toggle_btn)

        right_layout.addWidget(self.top_bar)
        right_layout.addWidget(self.stack, 1)

        outer.addWidget(self.sidebar)
        outer.addWidget(right_shell, 1)

        # Cross-page wiring
        self.dashboard.guide_button.clicked.connect(self.nav_buttons["Gestures"].click)
        self.dashboard.calibrate_quick_btn.clicked.connect(self.nav_buttons["Calibration"].click)
        self.dashboard.apps_quick_btn.clicked.connect(self.nav_buttons["Applications"].click)
        self.dashboard.guide_quick_btn.clicked.connect(self.nav_buttons["Gesture Guide"].click)
        self.settings.on_show_welcome = self._show_welcome
        self.settings.on_open_about = self.nav_buttons["About"].click

        self.nav_buttons["Dashboard"].setChecked(True)
        self._select_page("Dashboard", "Live control center & camera feed", self.dashboard)

        self.mini_view = MiniCameraView(state, controller)
        controller.state_changed.connect(self._on_state)
        controller.stats_ready.connect(self._on_stats)
        controller.failed.connect(self._on_failed)
        state.changed.connect(self._sync_mini_view)
        theme.bind_theme(self, self._on_theme_changed)

        self._refresh_theme_assets()
        self._on_state(controller.status)

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh_theme_assets()

    def _add_nav_section(self, layout: QVBoxLayout, heading: str, items: tuple[tuple[str, str, str, QWidget], ...]) -> None:
        hdr = label(heading, "navSection")
        self._section_headers.append(hdr)
        layout.addWidget(hdr)
        for name, icon_name, subtitle, page in items:
            self.stack.addWidget(page)
            nav = QPushButton(f"  {name}")
            nav.setObjectName("navButton")
            nav.setCheckable(True)
            nav.setCursor(Qt.PointingHandCursor)
            nav.setIconSize(QSize(18, 18))
            nav.setToolTip(f"{name} — {subtitle}")
            nav.clicked.connect(lambda _=False, n=name, s=subtitle, p=page: self._select_page(n, s, p))
            self._nav.addButton(nav)
            layout.addWidget(nav)
            self.nav_buttons[name] = nav
            self._nav_meta.append((nav, name, icon_name, subtitle, page))

    def _select_page(self, name: str, subtitle: str, page: QWidget) -> None:
        self.stack.setCurrentWidget(page)
        self.topbar_title.setText(name)
        self.topbar_subtitle.setText(subtitle)
        self._sync_topbar_action()
        self._refresh_nav_icons()

    def toggle_sidebar(self) -> None:
        self._sidebar_collapsed = not self._sidebar_collapsed
        target = _SIDEBAR_COLLAPSED_W if self._sidebar_collapsed else _SIDEBAR_EXPANDED_W

        self._brand_text.setVisible(not self._sidebar_collapsed)
        for hdr in self._section_headers:
            hdr.setVisible(not self._sidebar_collapsed)
        self.sidebar_status.setVisible(not self._sidebar_collapsed)

        for nav, name, _icon_name, subtitle, _page in self._nav_meta:
            nav.setText("" if self._sidebar_collapsed else f"  {name}")
            nav.setToolTip(f"{name} — {subtitle}")

        self.collapse_button.setToolTip("Expand sidebar" if self._sidebar_collapsed else "Collapse sidebar")
        self.collapse_button.setIcon(
            icons.line_icon("chevron_right" if self._sidebar_collapsed else "chevron_left", 14, theme.TEXT_SECONDARY)
        )

        # Smooth transition animation (kept brief so layout responds immediately)
        anim_min = QPropertyAnimation(self.sidebar, b"minimumWidth")
        anim_max = QPropertyAnimation(self.sidebar, b"maximumWidth")
        for anim in (anim_min, anim_max):
            anim.setDuration(150)
            anim.setStartValue(self.sidebar.width())
            anim.setEndValue(target)
            anim.setEasingCurve(QEasingCurve.OutCubic)
        group = QParallelAnimationGroup(self)
        group.addAnimation(anim_min)
        group.addAnimation(anim_max)
        self._sidebar_anim = group
        group.start()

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
        self.collapse_button.setIcon(
            icons.line_icon("chevron_right" if self._sidebar_collapsed else "chevron_left", 14, theme.TEXT_SECONDARY)
        )
        self.theme_toggle_btn.setText("Light" if is_dark else "Dark")
        self.theme_toggle_btn.setIcon(
            icons.line_icon("sun" if is_dark else "moon", 15, theme.TEXT_SECONDARY)
        )
        self._refresh_nav_icons()
        self._on_state(self.controller.status)

    def _sync_topbar_action(self) -> None:
        current = self.stack.currentWidget()
        on_dash = current is self.dashboard
        self.topbar_action_btn.setVisible(not on_dash)
        if not on_dash:
            active = self.controller.is_active
            self.topbar_action_btn.setText("Stop Tracking" if active else "Start Tracking")
            self.topbar_action_btn.setObjectName("danger" if active else "primary")
            self.topbar_action_btn.style().polish(self.topbar_action_btn)

    def _sync_mini_view(self) -> None:
        general = self.state.profile.general
        out_of_sight = not self.isVisible() or self.isMinimized()
        running = self.controller.is_active and not self.controller.silent
        wanted = out_of_sight and running and general.show_preview and general.pin_camera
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

    def _show_welcome(self) -> None:
        self.dashboard.welcome.show()
        self.nav_buttons["Dashboard"].click()

    def _on_state(self, status: str) -> None:
        c = EngineController
        if status == c.RUNNING and self.controller.practice:
            text = "Practice Mode: safe simulation"
            self.topbar_camera_badge.set_status("Camera: Live", "success", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Practice", "info", "practice")
            self._footer_icon.setPixmap(icons.icon_pixmap("practice", 14, theme.INFO_TEXT))
        elif status == c.RUNNING:
            text = "Active Control: camera live"
            self.topbar_camera_badge.set_status("Camera: Live", "success", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Active", "accent", "check")
            self._footer_icon.setPixmap(icons.icon_pixmap("check", 14, theme.ACCENT_TEXT))
        elif status == c.STARTING:
            text = "Starting camera..."
            self.topbar_camera_badge.set_status("Camera: Starting", "info", "camera")
            self.topbar_tracking_badge.set_status("Tracking: Starting", "info")
            self._footer_icon.setPixmap(icons.icon_pixmap("camera", 14, theme.INFO_TEXT))
        elif status == c.STOPPING:
            text = "Stopping..."
            self.topbar_camera_badge.set_status("Camera: Stopping", "neutral", "camera_off")
            self.topbar_tracking_badge.set_status("Tracking: Stopping", "neutral")
            self._footer_icon.setPixmap(icons.icon_pixmap("camera_off", 14, theme.MUTED))
        else:
            text = "Idle · camera offline"
            self.topbar_camera_badge.set_status("Camera: Offline", "neutral", "camera_off")
            self.topbar_tracking_badge.set_status("Tracking: Off", "neutral")
            self._footer_icon.setPixmap(icons.icon_pixmap("camera_off", 14, theme.MUTED))

        self.sidebar_status.setText(text)
        self._sidebar_footer.setToolTip(text)
        self._sync_topbar_action()
        self._sync_tray()
        self._sync_mini_view()

    def _on_stats(self, stats) -> None:
        if self.controller.status != EngineController.RUNNING:
            return
        if stats.status.mode.value == "PAUSED":
            self.topbar_tracking_badge.set_status("Tracking: Paused", "warning", "pause")
            self.sidebar_status.setText("Paused · gestures ignored")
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
        self.mini_view.unpin()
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
    file_handler = logging.handlers.RotatingFileHandler(
        _LOG_PATH, maxBytes=500_000, backupCount=1, encoding="utf-8"
    )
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
