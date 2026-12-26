"""Live workspace for camera tracking and desktop control."""

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QListWidget, QSizePolicy, QVBoxLayout

from gesture_control import APP_NAME, app_watch
from gesture_control.gui.page_gestures import gesture_display_name, gesture_summary
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import Page, Toggle, bgr_to_pixmap, button, label
from gesture_control.recognizer import Gesture
from gesture_control.steps import describe_steps


class DashboardPage(Page):
    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__("Workspace", "Live camera and gesture control")
        self.state, self.controller = state, controller
        self.watcher = app_watch.ForegroundWatcher()
        self._expanded_preview = False
        self.running_names: set[str] = set()

        toolbar = QFrame()
        toolbar.setObjectName("workspaceToolbar")
        controls = QHBoxLayout(toolbar)
        controls.setContentsMargins(12, 6, 12, 6)
        self.start_button = button("Start tracking", self._toggle_engine, "primary", "play")
        self.pause_button = button("Pause", controller.toggle_pause, icon_name="pause")
        controls.addWidget(self.start_button)
        controls.addWidget(self.pause_button)
        controls.addSpacing(10)
        self.practice_toggle = Toggle(
            state.profile.general.practice_mode, "Practice safely without executing desktop actions"
        )
        self.practice_toggle.toggled.connect(self._set_practice)
        controls.addWidget(self.practice_toggle)
        controls.addWidget(label("Practice mode"))
        controls.addStretch(1)
        self.calibrate_quick_btn = button("Calibrate", icon_name="calibration")
        controls.addWidget(self.calibrate_quick_btn)
        self.body.addWidget(toolbar)

        main = QHBoxLayout()
        main.setSpacing(0)
        self.preview_panel = QFrame()
        self.preview_panel.setObjectName("viewportPanel")
        view = QVBoxLayout(self.preview_panel)
        view.setContentsMargins(0, 0, 0, 0)
        view.setSpacing(0)
        view_head = QFrame()
        view_head.setObjectName("viewportHeader")
        vh = QHBoxLayout(view_head)
        vh.setContentsMargins(12, 5, 10, 5)
        self.views = QComboBox()
        self.views.addItems(["Camera", "3D hand", "Split view"])
        self.views.setAccessibleName("Workspace view")
        vh.addWidget(self.views)
        vh.addStretch(1)
        self.cam_state = label("Offline", "statusLabel")
        vh.addWidget(self.cam_state)
        self.expand_button = button("Expand", self._toggle_expand, icon_name="expand")
        vh.addWidget(self.expand_button)
        view.addWidget(view_head)
        self.preview = label("Camera offline\nStart tracking to initialize the webcam.", "preview", wrap=True)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(320, 220)
        self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        from .spatial import Inspector

        self.spatial = Inspector()
        self.spatial.hide()
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview.setMinimumWidth(160)
        panes = QHBoxLayout()
        panes.addWidget(self.preview, 1)
        panes.addWidget(self.spatial, 1)
        view.addLayout(panes, 1)
        self.views.currentIndexChanged.connect(self.switch_view)
        main.addWidget(self.preview_panel, 4)

        self.side_rail = QFrame()
        self.side_rail.setObjectName("inspector")
        rail = QVBoxLayout(self.side_rail)
        rail.setContentsMargins(16, 10, 16, 10)
        rail.setSpacing(0)
        rail.addWidget(label("INSPECTOR", "viewportCaption"))
        self._fields = {}
        for title in (
            "Tracking",
            "Hand",
            "Gesture",
            "Assigned action",
            "Operating mode",
            "Frame rate",
            "Foreground app",
        ):
            row = QFrame()
            row.setObjectName("inspectorRow")
            col = QVBoxLayout(row)
            col.setContentsMargins(0, 8, 0, 8)
            col.setSpacing(2)
            col.addWidget(label(title.upper(), "inspectorKey"))
            value = label("—", "inspectorValue", wrap=True)
            col.addWidget(value)
            self._fields[title] = value
            rail.addWidget(row)
        rail.addWidget(label("RECENT ACTIVITY", "viewportCaption"))
        self.activity_list = QListWidget()
        rail.addWidget(self.activity_list, 1)
        main.addWidget(self.side_rail, 2)
        self.body.addLayout(main, 1)

        timer = QTimer(self)
        timer.timeout.connect(self._poll_front_app)
        timer.start(1000)
        controller.state_changed.connect(self._on_state)
        controller.frame_ready.connect(self._on_frame)
        controller.stats_ready.connect(self._on_stats)
        state.changed.connect(self._sync_mode)
        self._on_state(controller.status)

    def switch_view(self, index):
        self.preview.setVisible(index != 1)
        self.spatial.setVisible(index != 0)
        # Split view needs the inspector's space on a narrow window.
        if index == 2 and self.width() < 1000 and not self._expanded_preview:
            self._toggle_expand()

    def _toggle_expand(self) -> None:
        self._expanded_preview = not self._expanded_preview
        self.side_rail.setVisible(not self._expanded_preview)
        self.expand_button.setText("Restore" if self._expanded_preview else "Expand")

    def _sync_mode(self) -> None:
        practice = self.state.profile.general.practice_mode
        # Block signals so that showing the saved value does not save it again.
        self.practice_toggle.blockSignals(True)
        self.practice_toggle.setChecked(practice)
        self.practice_toggle.blockSignals(False)
        if not self.controller.is_active:
            self._fields["Operating mode"].setText("Practice simulation" if practice else "Desktop control")

    def _set_practice(self, enabled: bool) -> None:
        self.state.profile.general.practice_mode = enabled
        self.state.save()

    def _toggle_engine(self) -> None:
        if self.controller.is_active:
            self.controller.stop()
        else:
            self.controller.start(practice=self.state.profile.general.practice_mode)

    def _on_state(self, status: str) -> None:
        c = EngineController
        self.start_button.setText(
            {c.STOPPED: "Start tracking", c.STARTING: "Starting…", c.RUNNING: "Stop tracking", c.STOPPING: "Stopping…"}[
                status
            ]
        )
        self.start_button.setEnabled(status in (c.STOPPED, c.RUNNING) and not self.controller.silent)
        self.pause_button.setEnabled(status == c.RUNNING and not self.controller.silent)
        self.practice_toggle.setEnabled(status == c.STOPPED)
        if status == c.STOPPED:
            self.preview.clear()
            self.preview.setText("Camera offline\nStart tracking to initialize the webcam.")
            self.cam_state.setText("Offline")
            for key in ("Tracking", "Hand", "Gesture", "Assigned action", "Frame rate"):
                self._fields[key].setText("—")
        elif status == c.STARTING:
            self.preview.setText("Connecting to camera…")
            self.cam_state.setText("Connecting")
        elif status == c.RUNNING:
            self.cam_state.setText("Live")
        else:
            self.cam_state.setText("Stopping")
        self._sync_mode()

    def _on_frame(self, image) -> None:
        # Skip the scaling work when nobody can see the picture.
        if self.preview.isVisible() and not self.window().isMinimized():
            self.preview.setPixmap(
                bgr_to_pixmap(image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def _on_stats(self, stats) -> None:
        mode = stats.status.mode.value
        self.pause_button.setText("Resume" if mode == "PAUSED" else "Pause")
        self._fields["Tracking"].setText(
            "Paused" if mode == "PAUSED" else "Hand tracked" if stats.tracking else "Searching"
        )
        self._fields["Hand"].setText("Detected" if stats.tracking else "Not detected")
        gesture = gesture_display_name(self.state.profile, stats.status.gesture)
        self._fields["Gesture"].setText(gesture or "—")
        key = {
            Gesture.FIST: "fist",
            Gesture.POINTER: "pointer_mode",
            Gesture.PINCH: "volume_mode",
        }.get(stats.status.gesture)
        if key:
            action = gesture_summary(self.state, key)
        elif stats.status.gesture == Gesture.PEACE:
            action = "Peace / tilted peace: see Gestures"
        elif stats.status.gesture == Gesture.OPEN_PALM:
            action = "Swipe left or right: see Gestures"
        else:
            custom = self.state.profile.find_custom(str(stats.status.gesture))
            action = describe_steps(custom.steps) if custom else "—"
        self._fields["Assigned action"].setText(action)
        self._fields["Operating mode"].setText("Practice simulation" if self.controller.practice else mode.title())
        if self.controller.ink.active:
            self._fields["Operating mode"].setText("Desktop annotation")
            self._fields["Assigned action"].setText("Annotation toolbar")
        self._fields["Frame rate"].setText(f"{stats.fps:.0f} fps" if stats.fps else "Measuring…")

    def add_activity(self, message: str) -> None:
        self.activity_list.insertItem(0, f"{datetime.now():%H:%M:%S}  {message}")
        # Newest entries are at the top, so trim the oldest from the bottom.
        while self.activity_list.count() > 100:
            self.activity_list.takeItem(self.activity_list.count() - 1)

    def refresh_running(self) -> None:
        try:
            self.running_names = app_watch.running_process_names()
        except Exception:
            self.running_names = set()

    def _poll_front_app(self) -> None:
        current = self.watcher.current()
        self._fields["Foreground app"].setText(
            APP_NAME if self.watcher.is_own_window() else app_watch.friendly_name(current[1]) if current else "Desktop"
        )
