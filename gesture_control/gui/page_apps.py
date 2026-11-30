"""Application-specific gesture mappings and profiles page."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileInfo, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from gesture_control import app_watch
from gesture_control.gui import theme
from gesture_control.gui import widgets as ui
from gesture_control.gui.editors import StepsDialog
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    EmptyState,
    Page,
    StatusBadge,
    Toggle,
    button,
    card,
    clear_layout,
    label,
)
from gesture_control.profile import BUILTINS, SCOPE_ALL, SCOPE_CONNECTED, ConnectedApp, Profile
from gesture_control.steps import describe_steps


def connected_summary(profile: Profile, running: set[str]) -> tuple[int, int]:
    """(connected apps, how many of those are running now)."""
    connected = [a for a in profile.apps if a.enabled]
    return len(connected), sum(1 for a in connected if a.exe in running)


def _app_monogram(name: str) -> QLabel:
    initials = "".join(part[0] for part in name.split()[:2]).upper() or name[:2].upper()
    badge = QLabel(initials[:2])
    badge.setFixedSize(36, 36)
    badge.setAlignment(Qt.AlignCenter)
    badge.setStyleSheet(
        f"background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
        f"border-radius: 8px; font-weight: 700; font-size: 13px; color: {theme.TEXT};"
    )
    return badge


def _app_icon(app: ConnectedApp) -> QLabel:
    if Path(app.exe).is_file():
        icon = QFileIconProvider().icon(QFileInfo(app.exe))
        if not icon.isNull():
            result = QLabel()
            result.setFixedSize(36, 36)
            result.setAlignment(Qt.AlignCenter)
            result.setPixmap(icon.pixmap(28, 28))
            return result
    return _app_monogram(app.name)


class AppOverridesDialog(QDialog):
    """Per-application gesture action overrides dialog."""

    def __init__(self, parent, state: AppState, controller: EngineController, app: ConnectedApp) -> None:
        super().__init__(parent)
        self.state = state
        self.controller = controller
        self.app = app
        self.setWindowTitle(f"Gesture Mappings — {app.name}")
        self.setMinimumWidth(680)
        self.setMinimumHeight(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        layout.addWidget(label(f"Gesture Mappings for {app.name}", "section"))
        layout.addWidget(
            label(
                "Customize what each gesture triggers while this application is active (for example, swipe to advance slides).",
                "muted",
                wrap=True,
            )
        )
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filter gestures...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh)
        layout.addWidget(self.search_edit)

        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        layout.addLayout(self.rows)
        layout.addStretch(1)
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_row.addWidget(button("Done", self.accept, "primary"))
        layout.addLayout(close_row)
        self.refresh()

    def _gesture_ids(self) -> list[str]:
        builtin = [k for k, info in BUILTINS.items() if info.kind == "action"]
        return builtin + [g.id for g in self.state.profile.custom]

    def refresh(self) -> None:
        clear_layout(self.rows)
        query = self.search_edit.text().strip().lower()
        for gesture_id in self._gesture_ids():
            name = self.state.profile.gesture_name(gesture_id)
            if query and query not in name.lower():
                continue
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(label(name), 2)
            override = self.app.overrides.get(gesture_id)
            if override is None:
                row.addWidget(label("Inherits global default", "muted"), 3)
            else:
                row.addWidget(label(describe_steps(override), "accentText", wrap=True), 3)
            row.addWidget(button("Change", lambda g=gesture_id: self.change(g)))
            reset = button("Reset", lambda g=gesture_id: self.reset(g))
            reset.setEnabled(override is not None)
            row.addWidget(reset)
            self.rows.addLayout(row)

    def change(self, gesture_id: str) -> None:
        name = self.state.profile.gesture_name(gesture_id)
        binding = self.state.profile.bindings.get(gesture_id) or self.state.profile.find_custom(gesture_id)
        current = self.app.overrides.get(gesture_id, list(binding.steps) if binding else [])
        dialog = StepsDialog(self, self.state, self.controller, f"{name} in {self.app.name}", current)
        accepted = dialog.exec() == QDialog.Accepted
        if accepted:
            self.app.overrides[gesture_id] = dialog.editor.steps()
        dialog.deleteLater()
        if accepted:
            self.state.save()
            self.refresh()

    def reset(self, gesture_id: str) -> None:
        self.app.overrides.pop(gesture_id, None)
        self.state.save()
        self.refresh()


class AppsPage(Page):
    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__(
            "Applications",
            "Control where gestures are enabled and assign application-specific gesture mappings.",
        )
        self.state = state
        self.controller = controller
        self.running: set[str] = set()
        self._filter_mode = "all"
        self._query = ""

        self.add_running_button = button("Add open app", self.show_add_menu, "primary", icon_name="plus")
        self.header.addWidget(self.add_running_button, alignment=Qt.AlignTop)
        self.header.addWidget(button("Browse...", self.browse), alignment=Qt.AlignTop)

        scope_card = card()
        scope_layout = QVBoxLayout(scope_card)
        scope_layout.setContentsMargins(16, 12, 16, 12)
        scope_layout.setSpacing(6)
        scope_layout.addWidget(label("Activation Scope", "componentTitle"))
        self.scope_all = QRadioButton("Enabled in all applications (except those disabled below)")
        self.scope_connected = QRadioButton("Enabled only in the applications listed below")
        group = QButtonGroup(self)
        group.addButton(self.scope_all)
        group.addButton(self.scope_connected)
        scope_layout.addWidget(self.scope_all)
        scope_layout.addWidget(self.scope_connected)
        self.scope_all.setChecked(state.profile.scope == SCOPE_ALL)
        self.scope_connected.setChecked(state.profile.scope == SCOPE_CONNECTED)
        self.scope_all.toggled.connect(self._set_scope)
        self.body.addWidget(scope_card)

        # Search and filter toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search applications or executables...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search)
        toolbar.addWidget(self.search_input, 1)

        self._filter_group = QButtonGroup(self)
        self._filter_pills: dict[str, QPushButton] = {}
        for key, title in (("all", "All"), ("running", "Running"), ("custom", "With Overrides")):
            pill = QPushButton(title)
            pill.setObjectName("filterPill")
            pill.setCheckable(True)
            pill.setCursor(Qt.PointingHandCursor)
            pill.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            self._filter_group.addButton(pill)
            toolbar.addWidget(pill)
            self._filter_pills[key] = pill
        self._filter_pills["all"].setChecked(True)
        self.body.addLayout(toolbar)

        self.count_label = label("", "componentTitle")
        self.body.addWidget(self.count_label)
        self.warning = label("", "warning", wrap=True)
        self.body.addWidget(self.warning)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(0)
        self.body.addLayout(self.rows)
        self.body.addStretch(1)
        state.changed.connect(self.refresh)
        theme.bind_theme(self, self._on_theme_changed)
        self.refresh()

    def _on_theme_changed(self, _mode: str) -> None:
        self.refresh()

    def showEvent(self, event) -> None:
        self.running = app_watch.running_process_names()
        self.refresh()
        super().showEvent(event)

    def _on_search(self, text: str) -> None:
        self._query = text.strip().lower()
        self.refresh()

    def _set_filter(self, mode: str) -> None:
        self._filter_mode = mode
        self.refresh()

    def _set_scope(self) -> None:
        self.state.profile.scope = SCOPE_ALL if self.scope_all.isChecked() else SCOPE_CONNECTED
        self.state.save()

    def refresh(self) -> None:
        clear_layout(self.rows)
        profile = self.state.profile
        connected, running = connected_summary(profile, self.running)
        noun = "application" if connected == 1 else "applications"
        self.count_label.setText(f"{connected} {noun} configured · {running} running now")
        if profile.scope == SCOPE_CONNECTED and connected == 0:
            self.warning.setText("No apps are listed, so gestures will only work in this window.")
            self.warning.show()
        else:
            self.warning.hide()

        if not profile.apps:
            self.rows.addWidget(
                EmptyState(
                    "No application profiles configured",
                    "Gestures already work globally. Add an application when you want to mute gestures inside it or assign app-specific shortcuts.",
                    icon_name="apps",
                    action_text="Add open app",
                    on_action=self.show_add_menu,
                )
            )
            return

        filtered = []
        for app in profile.apps:
            if self._query and self._query not in app.name.lower() and self._query not in app.exe.lower():
                continue
            if self._filter_mode == "running" and app.exe not in self.running:
                continue
            if self._filter_mode == "custom" and not app.overrides:
                continue
            filtered.append(app)

        if not filtered:
            self.rows.addWidget(
                EmptyState(
                    "No matching applications",
                    "Adjust your search query or filter to view configured applications.",
                    icon_name="search",
                )
            )
            return

        for app in filtered:
            self.rows.addWidget(self._row(app))

    def _row(self, app: ConnectedApp) -> QWidget:
        row = QFrame()
        row.setObjectName("appListRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        toggle = Toggle(app.enabled, "Enable or disable gestures for this application")
        toggle.toggled.connect(lambda on: self._set_enabled(app, on))
        layout.addWidget(toggle)
        layout.addWidget(_app_icon(app))

        text = QVBoxLayout()
        text.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(label(app.name, "rowTitle"))
        if app.exe in self.running:
            title_row.addWidget(StatusBadge("Running", "success", "check"))
        else:
            title_row.addWidget(StatusBadge("Not running", "neutral"))
        if not app.enabled:
            title_row.addWidget(StatusBadge("Gestures Off", "warning"))
        title_row.addStretch(1)
        text.addLayout(title_row)

        overrides = len(app.overrides)
        summary = f"{app.exe} · {overrides} custom gesture mapping{'s' if overrides != 1 else ''}" if overrides else f"{app.exe} · uses global gesture mappings"
        text.addWidget(label(summary, "muted", wrap=True))
        layout.addLayout(text, 1)

        layout.addWidget(button("Configure mappings", lambda: self.customize(app)))
        layout.addWidget(button("Remove", lambda: self.remove(app), "danger", icon_name="trash"))
        return row

    def _set_enabled(self, app: ConnectedApp, on: bool) -> None:
        app.enabled = on
        self.state.save()

    def customize(self, app: ConnectedApp) -> None:
        ui.run_dialog(AppOverridesDialog(self, self.state, self.controller, app))

    def remove(self, app: ConnectedApp) -> None:
        if ui.confirm(self, "Remove application", f"Remove {app.name}? Any gestures changed for it go back to normal."):
            self.state.profile.apps.remove(app)
            self.state.save()

    def add_app(self, exe: str, name: str | None = None) -> bool:
        exe = exe.lower()
        if self.state.profile.find_app(exe) is not None:
            ui.notify(self, "Already added", f"{app_watch.friendly_name(exe)} is already in your list.")
            return False
        self.state.profile.apps.append(ConnectedApp(name or app_watch.friendly_name(exe), exe))
        self.state.save()
        return True

    def show_add_menu(self) -> None:
        menu = QMenu(self)
        windows = [w for w in app_watch.open_windows() if self.state.profile.find_app(w.exe) is None]
        if not windows:
            menu.addAction("No other applications are open").setEnabled(False)
        for window in windows:
            title = window.title if len(window.title) <= 40 else window.title[:37] + "..."
            menu.addAction(f"{app_watch.friendly_name(window.exe)}  ({title})", lambda w=window: self.add_app(w.exe))
        menu.exec(self.add_running_button.mapToGlobal(self.add_running_button.rect().bottomLeft()))

    def browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose an application", "", "Apps (*.exe);;All files (*)")
        if path:
            self.add_app(Path(path).name)
