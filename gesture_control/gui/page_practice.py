"""Interactive Practice Mode page: safe gesture rehearsal and target aiming drill."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from gesture_control.custom_gestures import READY_POSES
from gesture_control.gui import icons, theme
from gesture_control.gui.illustrations import GUIDE_STEPS, GestureDemo, custom_picture
from gesture_control.gui.page_gestures import gesture_display_name, gesture_summary
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    Banner,
    Page,
    StatusBadge,
    bgr_to_pixmap,
    button,
    card,
    clear_layout,
    label,
)
from gesture_control.profile import BUILTINS
from gesture_control.recognizer import Gesture

_EXPECTED_GESTURE_MATCH = {
    "pointer_mode": Gesture.POINTER,
    "click": Gesture.PINCH,
    "double_click": Gesture.PEACE,
    "fist": Gesture.FIST,
    "peace": Gesture.PEACE,
    "peace_left": Gesture.PEACE,
    "swipe_right": Gesture.OPEN_PALM,
    "swipe_left": Gesture.OPEN_PALM,
    "volume_mode": Gesture.PINCH,
}


class PointerTargetCanvas(QWidget):
    """Lightweight sandbox exercise: aim virtual pointer and pinch to hit targets."""

    _TARGETS = ((0.22, 0.35), (0.50, 0.65), (0.78, 0.35))

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._cursor: tuple[float, float] | None = None
        self._pinching = False
        self._active_idx = 0
        self.hits = 0

    def update_pointer(self, pos: tuple[float, float] | None, pinching: bool) -> None:
        self._cursor = pos
        if pos is not None and pinching and not self._pinching:
            tx, ty = self._TARGETS[self._active_idx]
            if ((pos[0] - tx) ** 2 + (pos[1] - ty) ** 2) ** 0.5 <= 0.14:
                self.hits += 1
                self._active_idx = (self._active_idx + 1) % len(self._TARGETS)
        self._pinching = pinching
        self.update()

    def reset(self) -> None:
        self.hits = 0
        self._active_idx = 0
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.SURFACE_2))
        p.drawRoundedRect(rect, 8, 8)

        w, h = self.width(), self.height()
        for idx, (tx, ty) in enumerate(self._TARGETS):
            cx, cy = tx * w, ty * h
            active = idx == self._active_idx
            if active:
                p.setPen(QPen(QColor(theme.ACCENT_TEXT if theme.CURRENT_MODE == "light" else theme.ACCENT), 2))
                p.setBrush(QColor(theme.ACCENT))
                p.drawEllipse(QPointF(cx, cy), 14, 14)
                p.setPen(QColor(theme.BUTTON_TEXT))
                p.drawText(QRectF(cx - 14, cy - 14, 28, 28), Qt.AlignCenter, str(idx + 1))
            else:
                p.setPen(QPen(QColor(theme.BORDER), 1.5))
                p.setBrush(QColor(theme.CARD))
                p.drawEllipse(QPointF(cx, cy), 11, 11)

        if self._cursor is not None:
            px, py = self._cursor[0] * w, self._cursor[1] * h
            p.setPen(QPen(QColor(theme.BRAND_CHARCOAL), 1.5))
            p.setBrush(QColor(theme.RED if self._pinching else theme.INFO))
            p.drawEllipse(QPointF(px, py), 7, 7)


class PracticePage(Page):
    """Dedicated safe Practice Mode for learning gestures and verifying recognition."""

    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__(
            "Practice Mode",
            "Learn and test gestures with live camera feedback. Real desktop actions are strictly disabled here.",
        )
        self.state = state
        self.controller = controller
        self._selected_id = "pointer_mode"
        self._success_count = 0
        self._last_matched_at_count = False

        self.start_practice_btn = button("Start Practice Camera", self._toggle_practice_camera, "primary", icon_name="play")
        self.header.addWidget(self.start_practice_btn, alignment=Qt.AlignTop)

        self.safety_banner = Banner(
            "Safe Simulation Guarantee: Practice Mode routes all actions to a dry-run controller so mouse clicks, shortcuts, and app launches cannot fire.",
            "info",
        )
        self.safety_banner.dismiss_btn.hide()
        self.body.addWidget(self.safety_banner)

        main = QHBoxLayout()
        main.setSpacing(12)

        # Left column: gesture list + demonstration
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        list_card = card()
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(14, 12, 14, 12)
        list_layout.setSpacing(6)
        list_layout.addWidget(label("Select a Gesture to Practice", "componentTitle"))
        self.gesture_list = QListWidget()
        self.gesture_list.setMinimumHeight(210)
        self.gesture_list.currentRowChanged.connect(self._on_selected_row)
        list_layout.addWidget(self.gesture_list)
        left_layout.addWidget(list_card)

        self.detail_card = card()
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setContentsMargins(14, 12, 14, 12)
        detail_layout.setSpacing(8)
        self.detail_title = label("", "componentTitle")
        self.detail_action = label("", "accentText", wrap=True)
        detail_layout.addWidget(self.detail_title)
        detail_layout.addWidget(self.detail_action)
        self.demo_holder = QHBoxLayout()
        detail_layout.addLayout(self.demo_holder)
        self.instructions_label = label("", "muted", wrap=True)
        detail_layout.addWidget(self.instructions_label)
        left_layout.addWidget(self.detail_card, 1)
        main.addWidget(left, 2)

        # Right column: live camera + feedback + target drill
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        cam_card = card()
        cam_layout = QVBoxLayout(cam_card)
        cam_layout.setContentsMargins(14, 12, 14, 12)
        cam_layout.setSpacing(8)

        cam_hdr = QHBoxLayout()
        cam_hdr.addWidget(label("Live Practice Feed", "componentTitle"))
        cam_hdr.addStretch(1)
        self.status_badge = StatusBadge("Camera Off", "neutral", "camera_off")
        cam_hdr.addWidget(self.status_badge)
        cam_layout.addLayout(cam_hdr)

        self.preview = label("Start Practice Camera to rehearse gestures live.", "preview", wrap=True)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(320, 220)
        self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        cam_layout.addWidget(self.preview, 1)

        feedback_box = QFrame()
        feedback_box.setObjectName("cardSecondary")
        fb_layout = QVBoxLayout(feedback_box)
        fb_layout.setContentsMargins(12, 10, 12, 10)
        fb_layout.setSpacing(4)
        fb_top = QHBoxLayout()
        self.recognized_label = label("Recognized: -", "rowTitle")
        fb_top.addWidget(self.recognized_label, 1)
        self.match_badge = StatusBadge("Waiting", "neutral")
        fb_top.addWidget(self.match_badge)
        fb_layout.addLayout(fb_top)
        self.hint_label = label("Hold the selected pose steady in front of the camera.", "muted", wrap=True)
        fb_layout.addWidget(self.hint_label)
        self.streak_label = label("Successful recognitions: 0", "statusLabel")
        fb_layout.addWidget(self.streak_label)
        cam_layout.addWidget(feedback_box)
        right_layout.addWidget(cam_card, 1)

        drill_card = card()
        drill_layout = QVBoxLayout(drill_card)
        drill_layout.setContentsMargins(14, 10, 14, 12)
        drill_layout.setSpacing(6)
        drill_hdr = QHBoxLayout()
        drill_hdr.addWidget(label("Interactive Aim & Pinch Sandbox", "componentTitle"))
        drill_hdr.addStretch(1)
        self.drill_score = label("Targets hit: 0", "statusLabel")
        drill_hdr.addWidget(self.drill_score)
        drill_hdr.addWidget(button("Reset", self._reset_drill))
        drill_layout.addLayout(drill_hdr)
        drill_layout.addWidget(label("Point your index finger to aim the blue dot, then pinch to select the Cyber Lime target.", "muted", wrap=True))
        self.target_canvas = PointerTargetCanvas()
        drill_layout.addWidget(self.target_canvas)
        right_layout.addWidget(drill_card)

        main.addWidget(right, 3)
        self.body.addLayout(main, 1)

        state.changed.connect(self._populate_list)
        controller.state_changed.connect(self._on_engine_state)
        controller.frame_ready.connect(self._on_frame)
        controller.stats_ready.connect(self._on_stats)
        self._populate_list()
        self._on_engine_state(controller.status)

    def _reset_drill(self) -> None:
        self.target_canvas.reset()
        self.drill_score.setText("Targets hit: 0")

    def _populate_list(self) -> None:
        current = self._selected_id
        self.gesture_list.blockSignals(True)
        self.gesture_list.clear()
        items: list[tuple[str, str]] = [(gid, info.name) for gid, info in BUILTINS.items()]
        items.extend((g.id, f"{g.name} (Custom)") for g in self.state.profile.custom)
        target_row = 0
        for idx, (gid, title) in enumerate(items):
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole, gid)
            self.gesture_list.addItem(item)
            if gid == current:
                target_row = idx
        self.gesture_list.setCurrentRow(target_row)
        self.gesture_list.blockSignals(False)
        self._show_selected_details()

    def _on_selected_row(self, row: int) -> None:
        item = self.gesture_list.item(row)
        if item is None:
            return
        self._selected_id = item.data(Qt.UserRole)
        self._last_matched_at_count = False
        self._show_selected_details()

    def select_gesture(self, gesture_id: str) -> None:
        self._populate_list()
        for row in range(self.gesture_list.count()):
            item = self.gesture_list.item(row)
            if item.data(Qt.UserRole) == gesture_id:
                self.gesture_list.setCurrentRow(row)
                return

    def _show_selected_details(self) -> None:
        gid = self._selected_id
        clear_layout(self.demo_holder)
        if gid in BUILTINS:
            info = BUILTINS[gid]
            self.detail_title.setText(info.name)
            self.detail_action.setText(f"Expected action: {gesture_summary(self.state, gid)}")
            self.demo_holder.addWidget(GestureDemo(gid, side=170))
            steps = GUIDE_STEPS.get(gid, [])
            self.instructions_label.setText("\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)))
        else:
            custom = self.state.profile.find_custom(gid)
            if custom is None:
                return
            self.detail_title.setText(custom.name)
            self.detail_action.setText(f"Expected action: {gesture_summary_custom(custom)}")
            self.demo_holder.addWidget(custom_picture(custom, side=120))
            pose = READY_POSES.get(custom.pose_id)
            self.instructions_label.setText(pose.how if pose else "Hold your recorded hand shape steady in front of the camera.")

    def _toggle_practice_camera(self) -> None:
        if self.controller.is_active:
            self.controller.stop()
        elif self.state.profile.gaze.get("mode", "Hand Mode") != "Hand Mode":
            self.controller.start(practice=True, purpose="hand_practice")
        else:
            self.controller.start(practice=True)

    def _on_engine_state(self, status: str) -> None:
        c = EngineController
        if status == c.RUNNING:
            if not self.controller.practice:
                self.safety_banner.set_banner(
                    "Active Desktop Control is currently running. Stop tracking and restart from Practice Mode before rehearsing gestures.",
                    "warning",
                )
                self.status_badge.set_status("Active Control Running", "warning", "warning")
            else:
                self.safety_banner.set_banner(
                    "Practice Mode Active — desktop actions are disabled while you test gestures.",
                    "success",
                )
                self.status_badge.set_status("Practice Live", "accent", "camera")
            self.start_practice_btn.setText("Stop Camera")
            self.start_practice_btn.setIcon(icons.line_icon("stop", 15, theme.BUTTON_TEXT))
        elif status == c.STARTING:
            self.status_badge.set_status("Starting...", "info", "camera")
            self.start_practice_btn.setEnabled(False)
            self.preview.setText("Initializing practice camera...")
        else:
            self.start_practice_btn.setEnabled(True)
            self.start_practice_btn.setText("Start Practice Camera")
            self.start_practice_btn.setIcon(icons.line_icon("play", 15, theme.BUTTON_TEXT))
            self.status_badge.set_status("Camera Off", "neutral", "camera_off")
            self.match_badge.set_status("Waiting", "neutral")
            self.preview.clear()
            self.preview.setText("Start Practice Camera to rehearse gestures live.")

    def _on_frame(self, image) -> None:
        if not self.preview.isVisible() or self.window().isMinimized():
            return
        self.preview.setPixmap(
            bgr_to_pixmap(image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def _on_stats(self, stats) -> None:
        if not self.isVisible():
            return
        status = stats.status
        self.target_canvas.update_pointer(stats.screen_position, status.mouse_down)
        self.drill_score.setText(f"Targets hit: {self.target_canvas.hits}")

        recognized = gesture_display_name(self.state.profile, status.gesture)
        self.recognized_label.setText(f"Recognized: {recognized or ('Hand detected' if stats.tracking else 'No hand')}")

        expected = _EXPECTED_GESTURE_MATCH.get(self._selected_id, self._selected_id)
        matched = status.gesture == expected or status.gesture == self._selected_id
        if matched:
            if not self._last_matched_at_count:
                self._success_count += 1
                self._last_matched_at_count = True
            self.match_badge.set_status("Recognized", "success", "check")
            self.hint_label.setText(f"Great! '{self.detail_title.text()}' was recognized cleanly.")
            self.streak_label.setText(f"Successful recognitions: {self._success_count}")
        else:
            self._last_matched_at_count = False
            if not stats.tracking:
                self.match_badge.set_status("No Hand", "warning")
                self.hint_label.setText("Place your whole hand inside the camera frame in even lighting.")
            elif recognized:
                self.match_badge.set_status("Different Pose", "neutral")
                self.hint_label.setText(f"Detected '{recognized}'. Compare your hand shape with the demo on the left and hold briefly.")
            else:
                self.match_badge.set_status("Tracking", "info")
                self.hint_label.setText("Hold the target pose steady for ~0.3 seconds.")


def gesture_summary_custom(custom) -> str:
    from gesture_control.steps import describe_steps

    return "Disabled" if not custom.enabled else describe_steps(custom.steps)
