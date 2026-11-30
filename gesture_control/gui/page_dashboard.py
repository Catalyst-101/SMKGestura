"""SMKGestura Dashboard: live camera control center, engine telemetry, and quick access."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import ROOT
from gesture_control import APP_DESCRIPTION, APP_NAME, APP_TAGLINE, app_watch
from gesture_control.gui import icons, theme
from gesture_control.gui.page_apps import connected_summary
from gesture_control.gui.page_gestures import gesture_display_name
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    Page,
    StatusBadge,
    Toggle,
    bgr_to_pixmap,
    button,
    card,
    label,
)
from gesture_control.profile import SCOPE_ALL, SCOPE_CONNECTED


class DashboardPage(Page):
    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__("Dashboard", "Touchless virtual workspace and live camera tracking.")
        self.state = state
        self.controller = controller
        self.running_names: set[str] = set()
        self.watcher = app_watch.ForegroundWatcher()
        self._expanded_preview = False

        # Top control strip in page header
        controls = QHBoxLayout()
        controls.setSpacing(10)

        practice_box = QFrame()
        practice_box.setObjectName("cardSecondary")
        practice_row = QHBoxLayout(practice_box)
        practice_row.setContentsMargins(10, 5, 12, 5)
        practice_row.setSpacing(8)
        self.practice_toggle = Toggle(
            state.profile.general.practice_mode,
            "Practice mode recognizes gestures safely without executing real desktop actions.",
        )
        self.practice_toggle.toggled.connect(self._set_practice)
        practice_row.addWidget(self.practice_toggle)
        practice_row.addWidget(label("Practice mode"))
        controls.addWidget(practice_box)

        self.pause_button = button("Pause", controller.toggle_pause, icon_name="pause")
        controls.addWidget(self.pause_button)
        self.start_button = button("Start", self._toggle_engine, "startButton", icon_name="play")
        self.start_button.setMinimumWidth(124)
        controls.addWidget(self.start_button)
        self.header.addLayout(controls)

        # Compact welcome section (dismissible, restorable from Settings)
        self.welcome = self._build_welcome()
        self.body.addWidget(self.welcome)
        self.welcome.setVisible(state.profile.general.show_welcome)

        # Explicit mode clarity strip
        self.mode_bar = QFrame()
        self.mode_bar.setObjectName("cardSecondary")
        mode_layout = QHBoxLayout(self.mode_bar)
        mode_layout.setContentsMargins(12, 7, 12, 7)
        mode_layout.setSpacing(10)
        self.mode_badge = StatusBadge("Active Desktop Control", "accent", "check")
        mode_layout.addWidget(self.mode_badge)
        self.mode_note = label("", "muted", wrap=True)
        mode_layout.addWidget(self.mode_note, 1)
        mode_layout.addWidget(label("Emergency pause: Ctrl+Alt+G", "statusLabel"))
        self.body.addWidget(self.mode_bar)

        # 4 concise summary tiles
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.status_tile = self._tile(tiles, "ENGINE STATUS")
        self.gesture_tile = self._tile(tiles, "RECOGNIZED GESTURE")
        self.apps_tile = self._tile(tiles, "APP SCOPE")
        self.actions_tile = self._tile(tiles, "TRIGGERED ACTIONS")
        self.actions_tile[0].setText("0")
        self.actions_tile[1].setText("Session total")
        self.body.addLayout(tiles)

        # Main workspace split: Live Camera Preview (primary) + Context & Activity rail
        main = QHBoxLayout()
        main.setSpacing(12)

        self.preview_card = card()
        preview_layout = QVBoxLayout(self.preview_card)
        preview_layout.setContentsMargins(14, 12, 14, 14)
        preview_layout.setSpacing(10)

        preview_hdr = QHBoxLayout()
        preview_hdr.setSpacing(8)
        preview_hdr.addWidget(label("Live Camera Feed", "componentTitle"))
        self.cam_badge = StatusBadge("Camera Offline", "neutral", "camera_off")
        preview_hdr.addWidget(self.cam_badge)
        self.hand_badge = StatusBadge("No Hand", "neutral")
        preview_hdr.addWidget(self.hand_badge)
        preview_hdr.addStretch(1)
        self.fps_badge = StatusBadge("-- FPS", "neutral")
        preview_hdr.addWidget(self.fps_badge)
        self.expand_button = button("Expand", self._toggle_expand, icon_name="expand")
        self.expand_button.setToolTip("Expand or restore the camera preview")
        preview_hdr.addWidget(self.expand_button)
        preview_layout.addLayout(preview_hdr)

        self.preview = label("Camera Offline\nPress Start to initialize webcam hand tracking.", "preview", wrap=True)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(360, 220)
        self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        preview_layout.addWidget(self.preview, 1)
        main.addWidget(self.preview_card, 3)

        # Right side rail: foreground context, recent activity, quick access
        self.side_rail = QWidget()
        rail_layout = QVBoxLayout(self.side_rail)
        rail_layout.setContentsMargins(0, 0, 0, 0)
        rail_layout.setSpacing(12)

        context_card = card()
        context_layout = QVBoxLayout(context_card)
        context_layout.setContentsMargins(14, 12, 14, 12)
        context_layout.setSpacing(4)
        context_layout.addWidget(label("Active Application Context", "componentTitle"))
        self.front_app = label("Checking active window...", "muted", wrap=True)
        context_layout.addWidget(self.front_app)
        rail_layout.addWidget(context_card)

        activity_card = card()
        activity_layout = QVBoxLayout(activity_card)
        activity_layout.setContentsMargins(14, 12, 14, 12)
        activity_layout.setSpacing(8)
        act_hdr = QHBoxLayout()
        act_hdr.addWidget(label("Recent Activity", "componentTitle"))
        act_hdr.addStretch(1)
        act_hdr.addWidget(button("Clear", lambda: self.activity_list.clear()))
        activity_layout.addLayout(act_hdr)
        self.activity_list = QListWidget()
        self.activity_list.setFocusPolicy(Qt.NoFocus)
        self.activity_list.setWordWrap(True)
        activity_layout.addWidget(self.activity_list, 1)
        rail_layout.addWidget(activity_card, 1)

        quick_card = card()
        quick_layout = QVBoxLayout(quick_card)
        quick_layout.setContentsMargins(14, 12, 14, 12)
        quick_layout.setSpacing(8)
        quick_layout.addWidget(label("Quick Access", "componentTitle"))
        quick_grid = QGridLayout()
        quick_grid.setSpacing(8)
        self.guide_button = button("Gestures", None, "quickTile", icon_name="gestures")
        self.calibrate_quick_btn = button("Calibrate", None, "quickTile", icon_name="calibration")
        self.apps_quick_btn = button("Apps", None, "quickTile", icon_name="apps")
        self.guide_quick_btn = button("Guide", None, "quickTile", icon_name="guide")
        quick_grid.addWidget(self.guide_button, 0, 0)
        quick_grid.addWidget(self.calibrate_quick_btn, 0, 1)
        quick_grid.addWidget(self.apps_quick_btn, 1, 0)
        quick_grid.addWidget(self.guide_quick_btn, 1, 1)
        quick_layout.addLayout(quick_grid)
        rail_layout.addWidget(quick_card)

        main.addWidget(self.side_rail, 2)
        self.body.addLayout(main, 1)

        controller.state_changed.connect(self._on_state)
        controller.frame_ready.connect(self._on_frame)
        controller.stats_ready.connect(self._on_stats)
        state.changed.connect(self.refresh_apps)
        state.changed.connect(self._sync_mode_banner)
        theme.bind_theme(self, self._on_theme_changed)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll_front_app)
        self._timer.start(1000)
        self._poll_counter = 0
        self._sync_mode_banner()
        self._on_state(controller.status)
        self.refresh_running()

    def _build_welcome(self) -> QWidget:
        box = QFrame()
        box.setObjectName("welcomeCard")
        layout = QHBoxLayout(box)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        self._welcome_logo = QLabel()
        self._welcome_logo.setFixedSize(44, 44)
        self._welcome_logo.setAlignment(Qt.AlignCenter)
        self._refresh_welcome_logo()
        layout.addWidget(self._welcome_logo, alignment=Qt.AlignTop)

        text = QVBoxLayout()
        text.setSpacing(4)
        text.addWidget(label(f"{APP_NAME} — {APP_TAGLINE}", "componentTitle"))
        text.addWidget(label(APP_DESCRIPTION, "muted", wrap=True))
        steps = (
            "1. Toggle Practice mode to test gestures safely without modifying your desktop.",
            "2. Press Start and position your palm 30–80 cm from the camera.",
            "3. Open Gestures or Gesture Guide to customize mappings and view animated demos.",
        )
        text.addWidget(label("\n".join(steps), "muted", wrap=True))
        layout.addLayout(text, 1)
        layout.addWidget(button("Got it", self.dismiss_welcome), alignment=Qt.AlignVCenter)
        return box

    def _refresh_welcome_logo(self) -> None:
        logo_file = ROOT / "assets" / ("logo_dark.png" if theme.CURRENT_MODE == "dark" else "logo_light.png")
        if logo_file.exists():
            pm = QPixmap(str(logo_file)).scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._welcome_logo.setPixmap(pm)

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh_icons()

    def _refresh_icons(self) -> None:
        self._refresh_welcome_logo()
        for btn, ic in (
            (self.guide_button, "gestures"),
            (self.calibrate_quick_btn, "calibration"),
            (self.apps_quick_btn, "apps"),
            (self.guide_quick_btn, "guide"),
        ):
            btn.setIcon(icons.line_icon(ic, 15, theme.TEXT_SECONDARY))

    def dismiss_welcome(self) -> None:
        self.welcome.hide()
        self.state.profile.general.show_welcome = False
        self.state.save()

    def _tile(self, parent_layout: QHBoxLayout, caption: str):
        tile = card()
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)
        value = label("-", "tileValue")
        value.setTextInteractionFlags(Qt.NoTextInteraction)
        sub = label("", "tileLabel")
        layout.addWidget(label(caption, "tileLabel"))
        layout.addWidget(value)
        layout.addWidget(sub)
        parent_layout.addWidget(tile, 1)
        return value, sub

    def _toggle_expand(self) -> None:
        self._expanded_preview = not self._expanded_preview
        self.side_rail.setVisible(not self._expanded_preview)
        self.expand_button.setText("Restore" if self._expanded_preview else "Expand")

    def _sync_mode_banner(self) -> None:
        practice = self.state.profile.general.practice_mode
        if self.practice_toggle.isChecked() != practice:
            self.practice_toggle.blockSignals(True)
            self.practice_toggle.setChecked(practice)
            self.practice_toggle.blockSignals(False)
        if practice:
            self.mode_badge.set_status("Practice Mode (Safe)", "info", "practice")
            self.mode_note.setText("Gestures are recognized and logged, but OS mouse, keyboard, and app actions are blocked.")
        else:
            self.mode_badge.set_status("Active Desktop Control", "accent", "check")
            self.mode_note.setText("Recognized gestures control your cursor, media, volume, shortcuts, and apps.")

    def _set_practice(self, enabled: bool) -> None:
        self.state.profile.general.practice_mode = enabled
        self.state.save()
        if self.controller.is_active and not self.controller.silent:
            self.add_activity("Practice mode setting will apply the next time tracking starts.")

    def _toggle_engine(self) -> None:
        if self.controller.is_active:
            self.controller.stop()
        else:
            self.controller.start(practice=self.state.profile.general.practice_mode)

    def _on_state(self, status: str) -> None:
        c = EngineController
        silent = self.controller.silent
        text = {c.STOPPED: "Start", c.STARTING: "Starting...", c.RUNNING: "Stop", c.STOPPING: "Stopping..."}[status]
        self.start_button.setText(text)
        self.start_button.setEnabled(status in (c.STOPPED, c.RUNNING) and not (silent and status == c.RUNNING))
        self.start_button.setProperty("running", status == c.RUNNING)
        self.start_button.style().polish(self.start_button)
        self.start_button.setIcon(
            icons.line_icon("stop" if status == c.RUNNING else "play", 15, "#FFFFFF" if status == c.RUNNING else theme.BUTTON_TEXT)
        )
        self.pause_button.setEnabled(status == c.RUNNING and not silent)
        self.practice_toggle.setEnabled(status == c.STOPPED)

        value, sub = self.status_tile
        if status == c.STOPPED:
            value.setText("Off")
            sub.setText("Camera is off")
            self.gesture_tile[0].setText("-")
            self.gesture_tile[1].setText("Idle")
            self.cam_badge.set_status("Camera Offline", "neutral", "camera_off")
            self.hand_badge.set_status("No Hand", "neutral")
            self.fps_badge.set_status("-- FPS", "neutral")
            self.preview.clear()
            self.preview.setText("Camera Offline\nPress Start to initialize webcam hand tracking.")
            self.pause_button.setText("Pause")
        elif status == c.STARTING:
            value.setText("Starting")
            sub.setText("Initializing camera...")
            self.cam_badge.set_status("Connecting...", "info", "camera")
            self.preview.setText("Initializing camera stream and hand detector...")
        elif status == c.RUNNING:
            value.setText("Practice" if self.controller.practice else "Active")
            sub.setText("Tracking live" if not self.controller.practice else "Safe simulation")
            self.cam_badge.set_status("Camera Live", "success", "camera")

    def _on_frame(self, image) -> None:
        if not self.preview.isVisible() or self.window().isMinimized():
            return
        self.preview.setPixmap(
            bgr_to_pixmap(image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def _on_stats(self, stats) -> None:
        status = stats.status
        paused = status.mode.value == "PAUSED"
        self.pause_button.setText("Resume" if paused else "Pause")
        self.pause_button.setIcon(icons.line_icon("play" if paused else "pause", 15, theme.TEXT_SECONDARY))

        value, sub = self.status_tile
        if paused:
            value.setText("Paused")
            self.cam_badge.set_status("Paused", "warning", "pause")
        else:
            value.setText("Practice" if self.controller.practice else "Active")
            self.cam_badge.set_status("Camera Live", "success", "camera")
        fps_text = f"{stats.fps:.0f} FPS" if stats.fps else "-- FPS"
        sub.setText(f"{stats.fps:.0f} frames/s" if stats.fps else "Measuring FPS...")
        self.fps_badge.set_status(fps_text, "neutral")

        if stats.tracking:
            self.hand_badge.set_status("Hand Detected", "accent", "check")
        else:
            self.hand_badge.set_status("No Hand", "warning")

        name = gesture_display_name(self.state.profile, status.gesture)
        self.gesture_tile[0].setText(name or ("Hand seen" if stats.tracking else "-"))
        mode = {"VOLUME": "Adjusting volume", "POINTER": "Controlling cursor", "PAUSED": "Paused"}.get(
            status.mode.value, "Ready" if stats.tracking else "Waiting for hand"
        )
        self.gesture_tile[1].setText(mode)
        self.actions_tile[0].setText(str(status.fired_count))

    def add_activity(self, text: str) -> None:
        self.activity_list.insertItem(0, f"{datetime.now():%H:%M:%S}  {text}")
        while self.activity_list.count() > 200:
            self.activity_list.takeItem(self.activity_list.count() - 1)

    def refresh_running(self) -> None:
        try:
            self.running_names = app_watch.running_process_names()
        except Exception:
            self.running_names = set()
        self.refresh_apps()

    def refresh_apps(self) -> None:
        connected, running = connected_summary(self.state.profile, self.running_names)
        self.apps_tile[0].setText(str(connected))
        if self.state.profile.scope == SCOPE_ALL:
            self.apps_tile[1].setText("Active in all apps")
        else:
            self.apps_tile[1].setText(f"{running} running · restricted scope")

    def _poll_front_app(self) -> None:
        current = self.watcher.current()
        if self.watcher.is_own_window():
            self.front_app.setText(f"{APP_NAME} (this window) · gestures active")
        elif current is None:
            self.front_app.setText("Desktop / System · gestures active")
        else:
            app = self.state.profile.find_app(current[1])
            blocked = (app is not None and not app.enabled) or (
                app is None and self.state.profile.scope == SCOPE_CONNECTED
            )
            name = app.name if app else app_watch.friendly_name(current[1])
            state_str = "gestures disabled" if blocked else "gestures active"
            self.front_app.setText(f"{name} ({current[1]}) · {state_str}")
        self._poll_counter += 1
        if self._poll_counter % 5 == 0:
            self.refresh_running()
