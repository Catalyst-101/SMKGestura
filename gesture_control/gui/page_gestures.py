"""Gestures management page, demo dialog, and gesture display helpers."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from gesture_control.custom_gestures import READY_POSES
from gesture_control.gui import icons, theme
from gesture_control.gui import widgets as ui
from gesture_control.gui.editors import GestureEditor, missing_permissions
from gesture_control.gui.illustrations import (
    GENERAL_TIPS,
    GUIDE_STEPS,
    GestureDemo,
    GestureStill,
    OutlineStill,
    PoseStill,
    custom_picture,
)
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    Banner,
    EmptyState,
    Page,
    StatusBadge,
    Toggle,
    button,
    card,
    clear_layout,
    label,
)
from gesture_control.gui.wizard import HOW_TO_ADD, GestureWizard
from gesture_control.profile import BUILTINS, PERMISSIONS, POSE_BUILTINS, Profile
from gesture_control.recognizer import Gesture
from gesture_control.steps import describe_steps

_BUILTIN_LABELS = {
    Gesture.OPEN_PALM: "Open palm",
    Gesture.FIST: "Fist",
    Gesture.PEACE: "Peace sign",
    Gesture.POINTER: "Pointer",
    Gesture.PINCH: "Pinch",
}
_MODE_SUMMARIES = {
    "volume_mode": "Changes the volume",
    "pointer_mode": "Moves the mouse and clicks",
    "click": "Left click where the cursor is",
    "double_click": "Double click where the cursor is",
}
_MOUSE_GESTURES = ("pointer_mode", "click", "double_click")
_LAPTOP_GESTURES = (*_MOUSE_GESTURES, *POSE_BUILTINS)

_CATEGORIES = (
    ("all", "All"),
    ("cursor", "Cursor"),
    ("media", "Media"),
    ("custom", "Custom"),
    ("library", "Library"),
)


def gesture_display_name(profile: Profile, gesture) -> str | None:
    """The name to show for what the engine has settled on. None when there's no gesture."""
    name = _BUILTIN_LABELS.get(gesture)
    if name is None and gesture != Gesture.NONE:
        name = profile.gesture_name(gesture)
    return name


def gesture_summary(state: AppState, gesture_id: str) -> str:
    binding = state.profile.bindings[gesture_id]
    if not binding.enabled:
        return "Turned off"
    if gesture_id in _MODE_SUMMARIES:
        return _MODE_SUMMARIES[gesture_id]
    owner = state.profile.gesture_using_pose(POSE_BUILTINS[gesture_id]) if gesture_id in POSE_BUILTINS else None
    if owner is not None:
        return f'Your "{owner.name}" gesture uses this pose instead'
    return describe_steps(binding.steps)


def _numbered(steps: list[str]) -> QWidget:
    return label("\n".join(f"{number}.  {step}" for number, step in enumerate(steps, start=1)), "muted", wrap=True)


class DemoDialog(QDialog):
    """A large demonstration of one gesture."""

    def __init__(self, parent, state: AppState, gesture_id: str) -> None:
        super().__init__(parent)
        info = BUILTINS[gesture_id]
        self.setWindowTitle(f"{info.name} — Gesture Demo")
        self.setMinimumWidth(680)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(20)
        self.demo = GestureDemo(gesture_id, side=320)
        outer.addWidget(self.demo, 3)
        side = QVBoxLayout()
        side.setSpacing(10)
        side.addWidget(label(info.name, "title"))
        side.addWidget(label(gesture_summary(state, gesture_id), "accentText", wrap=True))
        side.addWidget(_numbered(GUIDE_STEPS[gesture_id]))
        side.addWidget(label(GENERAL_TIPS, "muted", wrap=True))
        side.addStretch(1)
        side.addWidget(button("Close", self.accept, "primary"), alignment=Qt.AlignRight)
        outer.addLayout(side, 2)


class GesturesPage(Page):
    """Gesture library: search, filter, built-in gestures, custom gestures, and ready poses."""

    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__(
            "Gestures",
            "Enable, inspect, and customize built-in and user-created hand gestures.",
        )
        self.state = state
        self.controller = controller
        self._category = "all"
        self._query = ""
        self._last_deleted = None  # (CustomGesture, dict[app_exe, list[Step]])

        self.header.addWidget(
            button("Add gesture", lambda: self.add(), "primary", icon_name="plus"),
            alignment=Qt.AlignTop,
        )

        self.undo_banner = Banner("", "info", action_text="Undo", on_action=self._undo_delete)
        self.undo_banner.hide()
        self.body.addWidget(self.undo_banner)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search gestures, poses, or actions...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search)
        toolbar.addWidget(self.search_input, 1)

        self._cat_group = QButtonGroup(self)
        self.category_buttons: dict[str, QPushButton] = {}
        for key, text in _CATEGORIES:
            pill = QPushButton(text)
            pill.setObjectName("filterPill")
            pill.setCheckable(True)
            pill.setCursor(Qt.PointingHandCursor)
            pill.clicked.connect(lambda _=False, k=key: self._set_category(k))
            self._cat_group.addButton(pill)
            toolbar.addWidget(pill)
            self.category_buttons[key] = pill
        self.category_buttons["all"].setChecked(True)
        self.body.addLayout(toolbar)

        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        self.body.addLayout(self.rows)
        self.body.addStretch(1)
        state.changed.connect(self.refresh)
        self.refresh()

    def _on_search(self, text: str) -> None:
        self._query = text.strip().lower()
        self.refresh()

    def _set_category(self, category: str) -> None:
        self._category = category
        self.refresh()

    def _matches(self, name: str, how: str, summary: str) -> bool:
        if not self._query:
            return True
        hay = f"{name} {how} {summary}".lower()
        return self._query in hay

    def refresh(self) -> None:
        clear_layout(self.rows)
        profile = self.state.profile
        shown_any = False

        if self._category in ("all", "cursor"):
            cursor_keys = [
                k for k in _LAPTOP_GESTURES
                if self._matches(BUILTINS[k].name, BUILTINS[k].how, gesture_summary(self.state, k))
            ]
            if cursor_keys:
                shown_any = True
                self.rows.addWidget(label("Cursor & Touchless Control", "section"))
                self.rows.addWidget(
                    label(
                        "Point to move the cursor, pinch to click or drag, and raise your middle finger to double-click.",
                        "muted",
                        wrap=True,
                    )
                )
                for key in cursor_keys:
                    self.rows.addWidget(self._builtin_row(key, BUILTINS[key]))

        if self._category in ("all", "media"):
            media_keys = [
                k for k in BUILTINS
                if k not in _LAPTOP_GESTURES
                and self._matches(BUILTINS[k].name, BUILTINS[k].how, gesture_summary(self.state, k))
            ]
            if media_keys:
                shown_any = True
                self.rows.addSpacing(8)
                self.rows.addWidget(label("Media, Volume & Virtual Desktops", "section"))
                for key in media_keys:
                    self.rows.addWidget(self._builtin_row(key, BUILTINS[key]))

        if self._category in ("all", "custom"):
            custom_matches = [
                g for g in profile.custom
                if self._matches(
                    g.name,
                    READY_POSES[g.pose_id].how if g.pose_id in READY_POSES else "Custom recorded pose",
                    describe_steps(g.steps),
                )
            ]
            if self._category == "custom" or custom_matches or not self._query:
                shown_any = True
                self.rows.addSpacing(8)
                self.rows.addWidget(label("Your Custom Gestures", "section"))
                if not profile.custom:
                    self.rows.addWidget(
                        EmptyState(
                            "No custom gestures yet",
                            "Create your own gesture from a ready-made pose or record any hand shape with your camera.",
                            icon_name="gestures",
                            action_text="Add custom gesture",
                            on_action=lambda: self.add(),
                        )
                    )
                elif not custom_matches:
                    self.rows.addWidget(label("No custom gestures match your search.", "muted"))
                else:
                    for gesture in custom_matches:
                        self.rows.addWidget(self._custom_row(gesture))

        if self._category in ("all", "library"):
            available = [
                key for key in READY_POSES
                if profile.pose_taken_by(key) is None
                and self._matches(READY_POSES[key].name, READY_POSES[key].how, "ready pose")
            ]
            show_own = self._matches("Any other hand shape", "Record your own by showing it to the camera", "custom")
            if available or show_own or not self._query:
                shown_any = True
                self.rows.addSpacing(8)
                self.rows.addWidget(label("Available Pose Library", "section"))
                self.rows.addWidget(
                    label("Pick a ready-made pose for instant setup, or record your own hand shape.", "muted")
                )
                grid = QGridLayout()
                grid.setSpacing(8)
                for position, key in enumerate(available):
                    grid.addWidget(self._library_card(key), *divmod(position, 2))
                if show_own:
                    grid.addWidget(self._own_pose_card(), *divmod(len(available), 2))
                self.rows.addLayout(grid)

        if not shown_any:
            self.rows.addWidget(
                EmptyState(
                    "No matching gestures",
                    f'No gestures matched "{self.search_input.text().strip()}". Clear the search or switch categories.',
                    icon_name="search",
                    action_text="Clear search",
                    on_action=lambda: self.search_input.clear(),
                )
            )

        if self._category == "all" and not self._query:
            self.rows.addSpacing(8)
            self.rows.addWidget(self._how_to_card())

    def _how_to_card(self) -> QWidget:
        box = card(secondary=True)
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)
        layout.addWidget(label("How to add your own gesture", "componentTitle"))
        for number, (title, detail) in enumerate(HOW_TO_ADD, start=1):
            layout.addWidget(label(f"{number}.  {title}. {detail}", "muted", wrap=True))
        layout.addSpacing(4)
        layout.addWidget(label("Accuracy & Ergonomics Tips", "componentTitle"))
        tips = (
            "Choose hand shapes that look clearly distinct from existing active gestures.",
            "If a gesture fires accidentally, increase hold duration under More options.",
            "Ensure balanced front lighting and keep your entire hand within the frame.",
        )
        for tip in tips:
            layout.addWidget(label(f"-  {tip}", "muted", wrap=True))
        return box

    def _library_card(self, pose_id: str) -> QWidget:
        pose = READY_POSES[pose_id]
        box = card()
        layout = QHBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)
        layout.addWidget(PoseStill(pose_id, side=60, on_click=lambda: self.add(pose_id)))
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label(pose.name, "rowTitle"))
        text.addWidget(label(pose.how, "muted", wrap=True))
        layout.addLayout(text, 1)
        layout.addWidget(button("Add", lambda: self.add(pose_id)))
        return box

    def _own_pose_card(self) -> QWidget:
        box = card()
        layout = QHBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)
        layout.addWidget(OutlineStill([], side=60))
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label("Any other hand shape", "rowTitle"))
        text.addWidget(label("Record your own by showing it to the camera for 3 seconds", "muted", wrap=True))
        layout.addLayout(text, 1)
        layout.addWidget(button("Record", lambda: self.add(), icon_name="camera"))
        return box

    def _row_frame(self) -> tuple[QWidget, QHBoxLayout]:
        row = card()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)
        return row, layout

    def _add_text(
        self,
        layout: QHBoxLayout,
        name: str,
        badge_text: str,
        badge_tone: str,
        how: str,
        summary: str,
        missing: list[str],
        enabled: bool,
    ) -> None:
        text = QVBoxLayout()
        text.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(label(name, "rowTitle"))
        top.addWidget(StatusBadge(badge_text, badge_tone))
        if not enabled:
            top.addWidget(StatusBadge("Disabled", "neutral"))
        top.addStretch(1)
        text.addLayout(top)
        text.addWidget(label(how, "muted", wrap=True))
        layout.addLayout(text, 2)

        result = QVBoxLayout()
        result.setSpacing(2)
        result.addWidget(label(summary, "accentText" if enabled else "muted", wrap=True))
        if missing:
            result.addWidget(label("Requires permission: " + ", ".join(missing), "warning", wrap=True))
        layout.addLayout(result, 2)

    def _builtin_row(self, key: str, info) -> QWidget:
        binding = self.state.profile.bindings[key]
        row, layout = self._row_frame()
        row.setProperty("gesture_id", key)
        toggle = Toggle(binding.enabled, "Enable or disable this gesture")
        toggle.toggled.connect(lambda on: self._set_enabled(binding, on))
        layout.addWidget(toggle)
        picture = GestureStill(key, on_click=lambda: self.show_demo(key))
        picture.setToolTip("Watch animated demonstration")
        layout.addWidget(picture)
        self._add_text(
            layout,
            info.name,
            "Built-in",
            "neutral",
            info.how,
            gesture_summary(self.state, key),
            self._missing(key, binding),
            binding.enabled,
        )
        layout.addWidget(button("Watch how", lambda: self.show_demo(key), icon_name="play"))
        change = button("Change", lambda: self.edit(key))
        layout.addWidget(change)
        if info.kind == "pointer":
            policy = change.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            change.setSizePolicy(policy)
            change.hide()
        return row

    def _custom_row(self, gesture) -> QWidget:
        row, layout = self._row_frame()
        row.setProperty("gesture_id", gesture.id)
        toggle = Toggle(gesture.enabled, "Enable or disable this custom gesture")
        toggle.toggled.connect(lambda on: self._set_enabled(gesture, on))
        layout.addWidget(toggle)
        layout.addWidget(custom_picture(gesture))
        pose = READY_POSES.get(gesture.pose_id)
        how = pose.how if pose else "Custom recorded pose"
        summary = "Turned off" if not gesture.enabled else describe_steps(gesture.steps)
        self._add_text(
            layout,
            gesture.name,
            "Custom",
            "accent",
            how,
            summary,
            self._missing(gesture.id, gesture),
            gesture.enabled,
        )
        layout.addWidget(button("Change", lambda: self.edit(gesture.id)))
        layout.addWidget(button("Delete", lambda: self.delete(gesture.id), "danger", icon_name="trash"))
        return row

    def _missing(self, gesture_id: str, binding) -> list[str]:
        permissions = missing_permissions(self.state, binding.steps)
        mode_needs = "volume" if gesture_id == "volume_mode" else "mouse" if gesture_id in _MOUSE_GESTURES else None
        if mode_needs and not self.state.profile.permissions.get(mode_needs):
            permissions.append(mode_needs)
        return [PERMISSIONS[p].name for p in permissions]

    def _set_enabled(self, binding, on: bool) -> None:
        binding.enabled = on
        self.state.save()

    def add(self, pose_id: str | None = None) -> None:
        ui.run_dialog(GestureWizard(self, self.state, self.controller, pose_id=pose_id))

    def edit(self, gesture_id: str) -> None:
        if gesture_id in BUILTINS:
            ui.run_dialog(GestureEditor(self, self.state, self.controller, gesture_id))
        else:
            ui.run_dialog(GestureWizard(self, self.state, self.controller, gesture_id=gesture_id))

    def show_demo(self, gesture_id: str) -> None:
        ui.run_dialog(DemoDialog(self, self.state, gesture_id))

    def delete(self, gesture_id: str) -> None:
        gesture = self.state.profile.find_custom(gesture_id)
        name = self.state.profile.gesture_name(gesture_id)
        if not ui.confirm(self, "Delete custom gesture", f'Delete "{name}"?'):
            return
        profile = self.state.profile
        saved_overrides = {}
        for app in profile.apps:
            if gesture_id in app.overrides:
                saved_overrides[app.exe] = app.overrides.pop(gesture_id)
        if gesture is not None:
            self._last_deleted = (gesture, saved_overrides)
        profile.custom = [g for g in profile.custom if g.id != gesture_id]
        self.state.save()
        if gesture is not None:
            self.undo_banner.set_banner(f'Deleted custom gesture "{name}".', "info")

    def _undo_delete(self) -> None:
        if self._last_deleted is None:
            return
        gesture, saved_overrides = self._last_deleted
        self._last_deleted = None
        profile = self.state.profile
        if profile.find_custom(gesture.id) is None:
            profile.custom.append(gesture)
        for app in profile.apps:
            if app.exe in saved_overrides:
                app.overrides[gesture.id] = saved_overrides[app.exe]
        self.undo_banner.hide()
        self.state.save()
