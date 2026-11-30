"""Permissions, Settings, Gesture Guide, and About pages for SMKGestura."""

from __future__ import annotations

from importlib import metadata

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QRadioButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import ROOT, ActionConfig, load_config
from gesture_control import APP_DESCRIPTION, APP_NAME, APP_TAGLINE, __version__, shell_integration
from gesture_control.gui import theme
from gesture_control.gui import widgets as ui
from gesture_control.gui.capture_dialog import CalibrationDialog
from gesture_control.gui.illustrations import GENERAL_TIPS, GUIDE_STEPS, GestureDemo
from gesture_control.gui.page_gestures import gesture_summary
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    Banner,
    Page,
    StatusBadge,
    Toggle,
    button,
    card,
    clear_layout,
    label,
)
from gesture_control.profile import BUILTINS, PERMISSIONS, default_bindings

_PERMISSION_CATEGORIES = (
    ("Mouse & Cursor Control", ("mouse",)),
    ("Keyboard & Text Input", ("keyboard", "typing")),
    ("Camera & Media", ("camera", "volume")),
    ("Application Launching & Web", ("open_apps", "websites")),
    ("System Startup", ("startup",)),
)


def _pkg_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "installed"


class PermissionsPage(Page):
    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__(
            "Permissions",
            "Review and control every system capability SMKGestura is allowed to access.",
        )
        self.state = state
        self.controller = controller

        privacy = card()
        privacy_layout = QHBoxLayout(privacy)
        privacy_layout.setContentsMargins(16, 12, 16, 12)
        privacy_layout.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        hdr.addWidget(label("Windows Camera Access", "rowTitle"))
        self.privacy_badge = StatusBadge("Checking...", "neutral")
        hdr.addWidget(self.privacy_badge)
        hdr.addStretch(1)
        text.addLayout(hdr)
        self.privacy_label = label("", "muted", wrap=True)
        text.addWidget(self.privacy_label)
        privacy_layout.addLayout(text, 1)
        privacy_layout.addWidget(button("Open Windows Settings", shell_integration.open_camera_privacy_settings))
        self.body.addWidget(privacy)

        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        self.body.addLayout(self.rows)
        self.body.addStretch(1)
        state.changed.connect(self.refresh)
        self.refresh()

    def showEvent(self, event) -> None:
        status = shell_integration.camera_privacy_status()
        descriptions = {
            "Allowed": "Windows allows desktop applications to access the webcam.",
            "Blocked": "Windows is blocking camera access. Allow desktop apps in Windows settings so SMKGestura can see your hand.",
            "Unknown": "Unable to read the Windows camera privacy status.",
        }
        tones = {"Allowed": ("Allowed", "success", "check"), "Blocked": ("Blocked", "error", "warning"), "Unknown": ("Unknown", "neutral", None)}
        badge_text, tone, icon_name = tones[status]
        self.privacy_badge.set_status(badge_text, tone, icon_name)
        self.privacy_label.setText(descriptions[status])
        super().showEvent(event)

    def refresh(self) -> None:
        clear_layout(self.rows)
        permissions = self.state.profile.permissions
        granted_count = sum(1 for k in PERMISSIONS if permissions.get(k))
        self.rows.addWidget(label(f"Active Permissions: {granted_count} of {len(PERMISSIONS)} enabled", "muted"))

        for category_title, keys in _PERMISSION_CATEGORIES:
            self.rows.addSpacing(6)
            self.rows.addWidget(label(category_title, "section"))
            for key in keys:
                self.rows.addWidget(self._row(key, bool(permissions.get(key))))

    def _row(self, key: str, granted: bool) -> QWidget:
        info = PERMISSIONS[key]
        row = card()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        text = QVBoxLayout()
        text.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(label(info.name, "rowTitle"))
        if granted:
            title_row.addWidget(StatusBadge("Allowed", "success", "check"))
        else:
            title_row.addWidget(StatusBadge("Disabled", "neutral"))
        title_row.addStretch(1)
        text.addLayout(title_row)
        text.addWidget(label(info.description, "muted", wrap=True))
        layout.addLayout(text, 1)

        if granted:
            layout.addWidget(button("Disable", lambda: self.remove(key), "danger"))
        else:
            layout.addWidget(button("Allow", lambda: self.add(key), "primary"))
        return row

    def _apply_startup(self, enabled: bool) -> bool:
        try:
            shell_integration.set_start_with_windows(enabled)
            return True
        except (OSError, ValueError) as exc:
            ui.show_error(self, "Start with Windows", f"Couldn't change this: {exc}")
            return False

    def add(self, key: str) -> None:
        if key == "startup" and not self._apply_startup(True):
            return
        self.state.profile.permissions[key] = True
        self.state.save()

    def remove(self, key: str) -> None:
        affected = self.state.profile.steps_using(key)
        if affected:
            names = ", ".join(affected)
            text = f"Without {PERMISSIONS[key].name}, these will stop working: {names}.\n\nRemove it anyway?"
            if not ui.confirm(self, "Remove permission", text):
                return
        if key == "startup" and not self._apply_startup(False):
            return
        self.state.profile.permissions[key] = False
        self.state.save()
        if key == "camera":
            self.controller.stop()


class SettingsPage(Page):
    SWIPE_RANGE = (10, 45)
    PIN_CORNERS = (
        ("bottom_right", "Bottom right"),
        ("bottom_left", "Bottom left"),
        ("top_right", "Top right"),
        ("top_left", "Top left"),
    )

    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__("Settings", "Configure appearance, camera, tracking thresholds, startup behavior, and workspace preferences.")
        self.state = state
        self.controller = controller
        general = state.profile.general

        # 1. Appearance
        self.body.addWidget(label("Appearance", "section"))
        appearance = card()
        app_layout = QVBoxLayout(appearance)
        app_layout.setContentsMargins(16, 14, 16, 14)
        app_layout.setSpacing(8)
        app_layout.addWidget(label("Color Theme", "rowTitle"))
        app_layout.addWidget(label("Light Mode is the default workspace theme. Changes apply immediately.", "muted", wrap=True))
        theme_row = QHBoxLayout()
        theme_row.setSpacing(16)
        self.light_radio = QRadioButton("Light Mode (Default)")
        self.dark_radio = QRadioButton("Dark Mode")
        theme_group = QButtonGroup(self)
        theme_group.addButton(self.light_radio)
        theme_group.addButton(self.dark_radio)
        self._sync_theme_radios(general.theme)
        self.light_radio.toggled.connect(lambda checked: checked and self._set_theme("light"))
        self.dark_radio.toggled.connect(lambda checked: checked and self._set_theme("dark"))
        theme_row.addWidget(self.light_radio)
        theme_row.addWidget(self.dark_radio)
        theme_row.addStretch(1)
        app_layout.addLayout(theme_row)
        self.body.addWidget(appearance)

        # 2. Camera & Preview
        self.body.addWidget(label("Camera & Preview", "section"))
        camera_card = card()
        cam_form = QFormLayout(camera_card)
        cam_form.setContentsMargins(16, 14, 16, 14)
        cam_form.setVerticalSpacing(12)
        cam_form.setHorizontalSpacing(24)

        self.camera = QSpinBox()
        self.camera.setRange(0, 9)
        self.camera.setValue(general.camera_index)
        self.camera.setToolTip("Select camera device index (applies on next tracking start).")
        self.camera.valueChanged.connect(lambda v: self._set("camera_index", v))
        cam_form.addRow("Camera device index", self.camera)

        self.show_preview = Toggle(general.show_preview, "Turning this off reduces CPU usage.")
        self.show_preview.toggled.connect(lambda on: self._set("show_preview", on))
        cam_form.addRow("Show live camera preview", self.show_preview)

        self.pin_camera = Toggle(
            general.pin_camera,
            "Pin a compact always-on-top camera preview in a screen corner when minimized or in the tray.",
        )
        self.pin_camera.toggled.connect(lambda on: self._set("pin_camera", on))
        cam_form.addRow("Pin compact preview when minimized", self.pin_camera)

        self.pin_corner = QComboBox()
        for key, name in self.PIN_CORNERS:
            self.pin_corner.addItem(name, key)
        self.pin_corner.setCurrentIndex(max(self.pin_corner.findData(general.pin_corner), 0))
        self.pin_corner.currentIndexChanged.connect(lambda _: self._set("pin_corner", self.pin_corner.currentData()))
        cam_form.addRow("Pinned preview corner", self.pin_corner)
        self.show_preview.toggled.connect(lambda _: self._sync_pin_controls())
        self.pin_camera.toggled.connect(lambda _: self._sync_pin_controls())
        self._sync_pin_controls()
        self.body.addWidget(camera_card)

        # 3. Tracking & Gesture Behavior
        self.body.addWidget(label("Tracking & Gesture Behavior", "section"))
        tuning = card()
        tuning_layout = QVBoxLayout(tuning)
        tuning_layout.setContentsMargins(16, 14, 16, 14)
        tuning_layout.setSpacing(10)
        tuning_layout.addWidget(label("Swipe travel distance", "rowTitle"))
        tuning_layout.addWidget(label("Fraction of frame width required for swipe gestures. Shorter is easier, longer reduces accidental swipes.", "muted", wrap=True))
        slider_row = QHBoxLayout()
        self.swipe = QSlider(Qt.Horizontal)
        self.swipe.setRange(*self.SWIPE_RANGE)
        self.swipe.setValue(round(general.swipe_distance * 100))
        self.swipe_value = label(f"{self.swipe.value()}% of the picture", "muted")
        self.swipe_value.setFixedWidth(130)
        self.swipe.valueChanged.connect(self._swipe_changed)
        slider_row.addWidget(self.swipe, 1)
        slider_row.addWidget(self.swipe_value)
        tuning_layout.addLayout(slider_row)

        practice_row = QHBoxLayout()
        pt = QVBoxLayout()
        pt.addWidget(label("Default to Practice Mode on launch", "rowTitle"))
        pt.addWidget(label("Start safely without triggering real OS actions until turned off.", "muted", wrap=True))
        practice_row.addLayout(pt, 1)
        self.default_practice = Toggle(general.practice_mode, "Launch with Practice Mode enabled")
        self.default_practice.toggled.connect(lambda on: self._set("practice_mode", on))
        practice_row.addWidget(self.default_practice)
        tuning_layout.addLayout(practice_row)

        hotkey = ActionConfig().pause_hotkey or "None"
        tuning_layout.addWidget(label(f"Global emergency pause shortcut: {hotkey}", "muted"))
        self.body.addWidget(tuning)

        # 4. Calibration
        self.body.addWidget(label("Calibration", "section"))
        cal_card = card()
        cal_layout = QHBoxLayout(cal_card)
        cal_layout.setContentsMargins(16, 14, 16, 14)
        cal_text = QVBoxLayout()
        cal_text.addWidget(label("Hand Pinch & Volume Range Calibration", "rowTitle"))
        self.cal_summary = label("", "muted", wrap=True)
        cal_text.addWidget(self.cal_summary)
        cal_layout.addLayout(cal_text, 1)
        cal_layout.addWidget(button("Calibrate Now", self.calibrate, "primary"))
        self.body.addWidget(cal_card)
        self._refresh_calibration_summary()

        # 5. Startup & Notifications
        self.body.addWidget(label("Startup & Notifications", "section"))
        startup_card = card()
        startup_form = QFormLayout(startup_card)
        startup_form.setContentsMargins(16, 14, 16, 14)
        startup_form.setVerticalSpacing(12)
        startup_form.setHorizontalSpacing(24)

        self.auto_start = Toggle(general.start_engine_on_launch, "Turn tracking on automatically when SMKGestura launches.")
        self.auto_start.toggled.connect(lambda on: self._set("start_engine_on_launch", on))
        startup_form.addRow("Start tracking on launch", self.auto_start)

        self.close_to_tray = Toggle(general.close_to_tray, "Keep running in the system tray when closing the main window.")
        self.close_to_tray.toggled.connect(lambda on: self._set("close_to_tray", on))
        startup_form.addRow("Keep running in system tray on close", self.close_to_tray)

        desktop_row = QHBoxLayout()
        dt = QVBoxLayout()
        dt.addWidget(label("Desktop shortcut", "rowTitle"))
        self.desktop_status = label("Create an SMKGestura shortcut on your Desktop.", "muted", wrap=True)
        dt.addWidget(self.desktop_status)
        desktop_row.addLayout(dt, 1)
        desktop_row.addWidget(button("Add to Desktop", self.add_to_desktop))
        startup_form.addRow(desktop_row)

        welcome_row = QHBoxLayout()
        wt = QVBoxLayout()
        wt.addWidget(label("Dashboard welcome guide", "rowTitle"))
        wt.addWidget(label("Show the getting-started banner on the Dashboard again.", "muted", wrap=True))
        welcome_row.addLayout(wt, 1)
        welcome_row.addWidget(button("Show Welcome", self.show_welcome))
        startup_form.addRow(welcome_row)
        self.body.addWidget(startup_card)

        # 6. Advanced & Reset
        self.body.addWidget(label("Advanced Settings", "section"))
        adv_card = card()
        adv_layout = QVBoxLayout(adv_card)
        adv_layout.setContentsMargins(16, 14, 16, 14)
        adv_layout.setSpacing(10)

        data_row = QHBoxLayout()
        data_t = QVBoxLayout()
        data_t.addWidget(label("Local user data & diagnostics", "rowTitle"))
        data_t.addWidget(label(f"Configuration path: {state.path}", "muted", wrap=True))
        data_row.addLayout(data_t, 1)
        data_row.addWidget(button("Open Data Folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(state.path.parent)))))
        adv_layout.addLayout(data_row)

        reset_row = QHBoxLayout()
        rt = QVBoxLayout()
        rt.addWidget(label("Reset default gesture bindings", "rowTitle"))
        rt.addWidget(label("Restores built-in gestures to factory defaults. Your custom gestures and app profiles are kept.", "muted", wrap=True))
        reset_row.addLayout(rt, 1)
        reset_row.addWidget(button("Reset Gestures", self.reset_gestures, "danger"))
        adv_layout.addLayout(reset_row)
        self.body.addWidget(adv_card)

        # 7. About Summary
        self.body.addWidget(label("About", "section"))
        about_card = card()
        about_layout = QHBoxLayout(about_card)
        about_layout.setContentsMargins(16, 14, 16, 14)
        about_t = QVBoxLayout()
        about_t.addWidget(label(f"{APP_NAME} v{__version__} — {APP_TAGLINE}", "rowTitle"))
        about_t.addWidget(label("Open source under the MIT License (Copyright (c) 2026 Agni-glitch).", "muted", wrap=True))
        about_layout.addLayout(about_t, 1)
        self.open_about_btn = button("Open About Page", lambda: self.on_open_about())
        about_layout.addWidget(self.open_about_btn)
        self.body.addWidget(about_card)

        self.body.addStretch(1)
        self.on_show_welcome = lambda: None
        self.on_open_about = lambda: None
        state.changed.connect(self._on_profile_changed)

    def _on_profile_changed(self) -> None:
        general = self.state.profile.general
        self._sync_theme_radios(general.theme)
        if self.default_practice.isChecked() != general.practice_mode:
            self.default_practice.blockSignals(True)
            self.default_practice.setChecked(general.practice_mode)
            self.default_practice.blockSignals(False)

    def _sync_theme_radios(self, mode: str) -> None:
        self.light_radio.blockSignals(True)
        self.dark_radio.blockSignals(True)
        self.light_radio.setChecked(mode != "dark")
        self.dark_radio.setChecked(mode == "dark")
        self.light_radio.blockSignals(False)
        self.dark_radio.blockSignals(False)

    def _set_theme(self, mode: str) -> None:
        self.state.profile.general.theme = mode
        theme.apply_theme(mode)
        self.state.save()

    def _set(self, attr: str, value) -> None:
        setattr(self.state.profile.general, attr, value)
        self.state.save()

    def _sync_pin_controls(self) -> None:
        preview = self.show_preview.isChecked()
        self.pin_camera.setEnabled(preview)
        self.pin_corner.setEnabled(preview and self.pin_camera.isChecked())

    def _swipe_changed(self, value: int) -> None:
        self.swipe_value.setText(f"{value}% of the picture")
        self._set("swipe_distance", value / 100)

    def _refresh_calibration_summary(self) -> None:
        cfg = load_config(self.state.calibration_path)
        if self.state.calibration_path.exists():
            self.cal_summary.setText(
                f"Calibrated (pinch on/off: {cfg.recognizer.pinch_on_ratio:.2f}/{cfg.recognizer.pinch_off_ratio:.2f}, "
                f"volume: {cfg.volume.min_ratio:.2f}–{cfg.volume.max_ratio:.2f})."
            )
        else:
            self.cal_summary.setText("Using factory default thresholds. Calibrate if clicking or volume feels too sensitive.")

    def calibrate(self) -> None:
        if ui.run_dialog(CalibrationDialog(self.controller, self)) == QDialog.Accepted:
            self._refresh_calibration_summary()
            ui.notify(self, "Calibration Saved", "Saved. New thresholds apply the next time you press Start.")

    def add_to_desktop(self) -> None:
        try:
            path = shell_integration.create_shortcut("Desktop")
        except (OSError, ValueError) as exc:
            ui.show_error(self, "Desktop Shortcut", f"Couldn't create it: {exc}")
            return
        self.desktop_status.setText(f"Created at {path}")

    def show_welcome(self) -> None:
        self._set("show_welcome", True)
        self.on_show_welcome()

    def reset_gestures(self) -> None:
        if ui.confirm(self, "Reset gestures", "Put the ready-to-use gestures back as they first were?"):
            self.state.profile.bindings = default_bindings()
            self.state.save()


class GestureGuidePage(Page):
    """Visual reference encyclopedia and troubleshooting guide for all gestures."""

    def __init__(self, state: AppState) -> None:
        super().__init__(
            "Gesture Guide",
            "Step-by-step visual instructions, assigned actions, and ergonomic tips for accurate tracking.",
        )
        self.state = state
        self._selected = "pointer_mode"

        self.tips_banner = Banner(GENERAL_TIPS, "info")
        self.tips_banner.dismiss_btn.hide()
        self.body.addWidget(self.tips_banner)

        main = QHBoxLayout()
        main.setSpacing(12)

        left_card = card()
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(14, 12, 14, 12)
        left_layout.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search guide...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._populate)
        left_layout.addWidget(self.search_edit)
        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_selected)
        left_layout.addWidget(self.list_widget, 1)
        main.addWidget(left_card, 2)

        right_card = card()
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(18, 16, 18, 16)
        right_layout.setSpacing(10)
        self.guide_title = label("", "section")
        self.guide_action = label("", "accentText", wrap=True)
        right_layout.addWidget(self.guide_title)
        right_layout.addWidget(self.guide_action)
        self.demo_box = QHBoxLayout()
        right_layout.addLayout(self.demo_box)
        right_layout.addWidget(label("How to Perform", "componentTitle"))
        self.steps_label = label("", "muted", wrap=True)
        right_layout.addWidget(self.steps_label)
        right_layout.addSpacing(8)
        right_layout.addWidget(label("Troubleshooting & Best Practices", "componentTitle"))
        self.troubleshoot_label = label(
            "- Keep your hand 30–80 cm away with your palm facing the camera.\n"
            "- Avoid strong backlighting behind your hand.\n"
            "- Use Calibration if pinch clicks or volume pickup feel tight or loose.\n"
            "- Press Ctrl+Alt+G at any time to pause recognition globally.",
            "muted",
            wrap=True,
        )
        right_layout.addWidget(self.troubleshoot_label)
        right_layout.addStretch(1)
        main.addWidget(right_card, 3)

        self.body.addLayout(main, 1)
        state.changed.connect(self._refresh_detail)
        self._populate()

    def _populate(self) -> None:
        query = self.search_edit.text().strip().lower()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        target = 0
        for gid, info in BUILTINS.items():
            if query and query not in info.name.lower() and query not in info.how.lower():
                continue
            item = QListWidgetItem(info.name)
            item.setData(Qt.UserRole, gid)
            self.list_widget.addItem(item)
            if gid == self._selected:
                target = self.list_widget.count() - 1
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(target)
            self._selected = self.list_widget.item(target).data(Qt.UserRole)
        self.list_widget.blockSignals(False)
        self._refresh_detail()

    def _on_selected(self, row: int) -> None:
        item = self.list_widget.item(row)
        if item is None:
            return
        self._selected = item.data(Qt.UserRole)
        self._refresh_detail()

    def _refresh_detail(self) -> None:
        gid = self._selected
        if gid not in BUILTINS:
            return
        info = BUILTINS[gid]
        self.guide_title.setText(info.name)
        self.guide_action.setText(f"Assigned action: {gesture_summary(self.state, gid)}")
        clear_layout(self.demo_box)
        self.demo_box.addWidget(GestureDemo(gid, side=240), alignment=Qt.AlignLeft)
        steps = GUIDE_STEPS.get(gid, [])
        self.steps_label.setText("\n".join(f"{i}.  {s}" for i, s in enumerate(steps, 1)))


class AboutPage(Page):
    """SMKGestura brand identity, privacy guarantee, technology stack, and open-source licenses."""

    def __init__(self) -> None:
        super().__init__("About SMKGestura", "Product information, offline privacy architecture, and open-source notices.")

        hero = card()
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(18)
        self._logo = QLabel()
        self._logo.setFixedSize(72, 72)
        self._logo.setAlignment(Qt.AlignCenter)
        hero_layout.addWidget(self._logo)

        hero_text = QVBoxLayout()
        hero_text.setSpacing(4)
        hero_text.addWidget(label(f"{APP_NAME}  v{__version__}", "section"))
        hero_text.addWidget(label(APP_TAGLINE, "accentText"))
        hero_text.addWidget(label(APP_DESCRIPTION, "muted", wrap=True))
        hero_layout.addLayout(hero_text, 1)
        self.body.addWidget(hero)

        privacy_card = card()
        p_layout = QVBoxLayout(privacy_card)
        p_layout.setContentsMargins(16, 14, 16, 14)
        p_layout.setSpacing(4)
        p_layout.addWidget(label("100% Local & Privacy-First Processing", "componentTitle"))
        p_layout.addWidget(
            label(
                "All webcam frames and hand landmark inference run locally on your device using MediaPipe and OpenCV. "
                "No video frames or personal recordings are ever saved to disk or transmitted over the network.",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(privacy_card)

        stack_card = card()
        s_layout = QVBoxLayout(stack_card)
        s_layout.setContentsMargins(16, 14, 16, 14)
        s_layout.setSpacing(4)
        s_layout.addWidget(label("Runtime Technology Stack", "componentTitle"))
        s_layout.addWidget(
            label(
                f"PySide6 Essentials {_pkg_version('PySide6-Essentials')} · "
                f"MediaPipe {_pkg_version('mediapipe')} · "
                f"OpenCV {_pkg_version('opencv-contrib-python')} · "
                f"NumPy {_pkg_version('numpy')} · "
                f"pynput {_pkg_version('pynput')}",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(stack_card)

        license_card = card()
        l_layout = QVBoxLayout(license_card)
        l_layout.setContentsMargins(16, 14, 16, 14)
        l_layout.setSpacing(8)
        l_layout.addWidget(label("License & Third-Party Attribution", "componentTitle"))
        l_layout.addWidget(
            label(
                "Original HandGestureSoftware code is licensed under the MIT License (Copyright (c) 2026 Agni-glitch). "
                "All original open-source license notices and third-party attributions are preserved below.",
                "muted",
                wrap=True,
            )
        )
        self.notice_view = QPlainTextEdit()
        self.notice_view.setReadOnly(True)
        self.notice_view.setMinimumHeight(200)
        license_path = ROOT / "LICENSE"
        notices_path = ROOT / "THIRD_PARTY_NOTICES.md"
        combined = ""
        if license_path.exists():
            combined += license_path.read_text(encoding="utf-8").strip() + "\n\n"
        if notices_path.exists():
            combined += notices_path.read_text(encoding="utf-8").strip()
        self.notice_view.setPlainText(combined)
        l_layout.addWidget(self.notice_view)
        self.body.addWidget(license_card)
        self.body.addStretch(1)

        theme.bind_theme(self, self._on_theme_changed)
        self._refresh_logo()

    def _on_theme_changed(self, _mode: str) -> None:
        self._refresh_logo()

    def _refresh_logo(self) -> None:
        logo_file = ROOT / "assets" / ("logo_dark.png" if theme.CURRENT_MODE == "dark" else "logo_light.png")
        if logo_file.exists():
            self._logo.setPixmap(QPixmap(str(logo_file)).scaled(68, 68, Qt.KeepAspectRatio, Qt.SmoothTransformation))
