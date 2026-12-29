"""Tests for SMKGestura rebranding, Cyber Lime themes, navigation, and new pages."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import gc
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from config import ROOT, UIConfig
from gesture_control import APP_NAME, APP_TAGLINE, overlay, shell_integration
from gesture_control.actions import MapperStatus, Mode
from gesture_control.engine import EngineStats
from gesture_control.gui import theme
from gesture_control.gui import widgets as ui
from gesture_control.gui.main_window import MainWindow
from gesture_control.gui.state import AppState, EngineController
from gesture_control.profile import ConnectedApp, CustomGesture, load_profile
from gesture_control.recognizer import Gesture
from gesture_control.steps import HOTKEY, Step


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    yield application
    for widget in QApplication.allWidgets():
        widget.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    gc.collect()


@pytest.fixture
def env(app, tmp_path, monkeypatch):
    state = AppState(tmp_path / "settings.json", tmp_path / "calibration.json")
    controller = EngineController(state)
    window = MainWindow(state, controller)
    prompts = []

    monkeypatch.setattr(ui, "confirm", lambda _p, title, text: prompts.append((title, text)) or True)
    monkeypatch.setattr(ui, "notify", lambda *_: None)
    monkeypatch.setattr(ui, "show_error", lambda *_: None)

    class Env:
        pass

    e = Env()
    e.state, e.controller, e.window, e.prompts = state, controller, window, prompts
    e.path = tmp_path / "settings.json"
    yield e
    controller.shutdown()
    window.really_quit = True
    window.mini_view.deleteLater()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    if theme.CURRENT_MODE != "light":
        theme.apply_theme("light")


def test_smkgestura_branding_and_cyber_lime_tokens(env):
    assert APP_NAME == "SMKGestura"
    assert APP_TAGLINE == "Your hands. Your interface."
    assert UIConfig().window_name == "SMKGestura"
    assert shell_integration.SHORTCUT_NAME == "SMKGestura.lnk"
    assert "SMKGestura" in env.window.windowTitle()
    assert overlay.ACCENT == (75, 243, 184)  # #B8F34B in BGR
    assert theme.CYBER_LIME == "#B8F34B"
    assert (ROOT / "assets" / "icon.png").exists()
    assert (ROOT / "assets" / "icon.ico").exists()
    assert (ROOT / "assets" / "logo_light.png").exists()
    assert (ROOT / "assets" / "logo_dark.png").exists()


def test_light_mode_is_default_and_dark_mode_switches_and_persists(env):
    assert env.state.profile.general.theme == "light"
    assert theme.CURRENT_MODE == "light"
    assert theme.BG == "#F5F5F5"
    assert theme.CARD == "#FFFFFF"

    # Toggle from top bar to Dark Mode
    QTest.mouseClick(env.window.theme_toggle_btn, Qt.LeftButton)
    assert theme.CURRENT_MODE == "dark"
    assert theme.BG == "#171717"
    assert theme.CARD == "#222222"
    assert env.window.settings.dark_radio.isChecked()

    loaded, warning = load_profile(env.path)
    assert warning is None
    assert loaded.general.theme == "dark"

    # Toggle back via Settings radio
    env.window.settings.light_radio.setChecked(True)
    assert theme.CURRENT_MODE == "light"
    loaded2, _ = load_profile(env.path)
    assert loaded2.general.theme == "light"


def test_horizontal_navigation_and_contextual_tools(env):
    pages = (
        ("Workspace", env.window.dashboard),
        ("Gestures", env.window.gestures),
        ("Applications", env.window.apps),
        ("Practice", env.window.practice),
        ("Settings", env.window.settings),
    )
    for name, page in pages:
        QTest.mouseClick(env.window.nav_buttons[name], Qt.LeftButton)
        assert env.window.stack.currentWidget() is page
        assert env.window.nav_buttons[name].isChecked()

    for name, page in (
        ("Calibration", env.window.calibration),
        ("Permissions", env.window.permissions),
        ("Gesture Guide", env.window.guide),
    ):
        action = next(a for a in env.window.tools_button.menu().actions() if a.text() == name)
        action.trigger()
        assert env.window.stack.currentWidget() is page
    assert "About" not in env.window.nav_buttons
    env.window.show()
    env.window.resize(780, 620)
    QApplication.processEvents()
    assert all(not tab.text() and tab.toolTip() for tab in env.window.nav_buttons.values())


def test_dashboard_expand_preview_and_quick_access(env):
    dash = env.window.dashboard
    env.window.show()
    assert dash.side_rail.isVisible()
    dash._toggle_expand()
    assert not dash.side_rail.isVisible()
    assert dash.expand_button.text() == "Restore"
    dash._toggle_expand()
    assert dash.side_rail.isVisible()

    QTest.mouseClick(dash.calibrate_quick_btn, Qt.LeftButton)
    assert env.window.stack.currentWidget() is env.window.calibration


def test_gesture_practice_opens_safe_training_page(env):
    env.window.gestures.on_practice("fist")
    assert env.window.stack.currentWidget() is env.window.practice
    assert env.window.practice._selected_id == "fist"


def test_gestures_search_filter_and_undo_delete(env):
    page = env.window.gestures
    env.state.profile.custom.append(CustomGesture("custom:u1", "Salute", [0.0], 0.9))
    env.state.profile.apps.append(
        ConnectedApp("Notes", "notepad.exe", overrides={"custom:u1": [Step(HOTKEY, "ctrl+s")]})
    )
    env.state.save()

    page.search_input.setText("Salute")
    QApplication.processEvents()
    rows = [w.property("gesture_id") for w in page.findChildren(QWidget) if w.property("gesture_id")]
    assert rows == ["custom:u1"]

    page.search_input.clear()
    page.delete("custom:u1")
    assert env.state.profile.find_custom("custom:u1") is None
    assert "custom:u1" not in env.state.profile.apps[0].overrides
    assert not page.undo_banner.isHidden()

    page._undo_delete()
    assert env.state.profile.find_custom("custom:u1") is not None
    assert "custom:u1" in env.state.profile.apps[0].overrides


def test_apps_search_and_filter(env):
    page = env.window.apps
    page.add_app("chrome.exe", "Chrome")
    page.add_app("code.exe", "VS Code")
    env.state.profile.apps[0].overrides["fist"] = [Step(HOTKEY, "space")]
    env.state.save()

    page.search_input.setText("code")
    assert "VS Code" in [lbl.text() for lbl in page.findChildren(type(page.count_label))]
    page.search_input.clear()
    page._set_filter("custom")
    texts = [lbl.text() for lbl in page.findChildren(type(page.count_label))]
    assert "Chrome" in texts and "VS Code" not in texts


def test_practice_page_enforces_practice_mode_and_scores_target(env, monkeypatch):
    calls = []
    monkeypatch.setattr(env.controller, "start", lambda **kw: calls.append(kw))
    page = env.window.practice
    page._toggle_practice_camera()
    assert calls == [{"practice": True}]

    # Simulate pointer aim + pinch hit on active target (0.22, 0.35)
    canvas = page.target_canvas
    canvas.update_pointer((0.22, 0.35), False)
    canvas.update_pointer((0.22, 0.35), True)
    assert canvas.hits == 1

    # Simulate live stats matching pointer_mode
    page._selected_id = "pointer_mode"
    stats = EngineStats(30.0, 10.0, True, MapperStatus(Mode.POINTER, Gesture.POINTER, 1.0), (0.5, 0.5))
    env.window.show()
    page.show()
    page._on_stats(stats)
    assert page._success_count == 1


def test_calibration_page_writes_and_resets_calibration(env):
    class FakeEngine:
        sampler = None

    page = env.window.calibration
    env.controller.status = EngineController.RUNNING
    env.controller.engine = FakeEngine()
    page.begin()
    page.advance(page.PREPARE_S + 0.1)
    env.controller.engine.sampler.pinch_ratios.extend([0.2] * 30)
    page.advance(page.MEASURE_S + 0.1)
    page.advance(page.PREPARE_S + 0.1)
    env.controller.engine.sampler.pinch_ratios.extend([1.4] * 30)
    page.advance(page.MEASURE_S + 0.1)
    assert env.state.calibration_path.exists()
    assert page.reset_btn.isEnabled()

    page.reset_calibration()
    assert not env.state.calibration_path.exists()
    env.controller.engine = None


def test_license_and_guide_without_about_page(env):
    notices = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in notices and "Agni-glitch" in notices
    assert not hasattr(env.window, "about")

    env.window.guide.search_edit.setText("Volume")
    assert env.window.guide.list_widget.count() >= 1

    # Face inference is opt-in and only the integrated gaze module opens the model.
    from gesture_control.gaze import settings

    assert settings(env.state.profile.gaze)["mode"] == "Hand Mode"
    assert "Eye Gaze" in env.window.nav_buttons
    assert "Eye Control Mouse Contributors" in (ROOT / "EYE_CONTROL_MOUSE_LICENSE.txt").read_text(encoding="utf8")
    for py_file in Path(ROOT / "gesture_control").rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        if py_file.name != "gaze.py":
            assert "face_landmarker" not in content
        assert "eye_tracking_test" not in content


def test_eye_gaze_is_optional_and_disabling_stops_gaze_only(env, monkeypatch):
    from gesture_control.gaze import GRID, MODES, fit
    from gesture_control.profile import profile_from_dict

    w, c = env.window, env.controller
    tab = w.nav_buttons["Eye Gaze"]
    toggle = w.settings.gaze_enabled
    assert tab.isHidden() and not toggle.isChecked()
    tab.click()
    assert w.stack.currentWidget() is w.dashboard
    assert "Testing" in w.gaze.page_title_label.text()
    assert "Testing" in toggle.accessibleName()
    monkeypatch.setattr("gesture_control.gui.state.threading.Thread.start", lambda thread: None)
    c.start(purpose="gaze:Calibrate")
    assert c.status == c.STOPPED

    mapping = fit([((x - 0.5) * 0.23, (y - 0.5) * 0.14, 0.0, 0.32, 0.22, 0.22) for x, y in GRID], ["fixture"])
    legacy = profile_from_dict({"gaze": {"mode": MODES[2], "calibration": mapping}})
    assert not legacy.general.gaze_enabled and legacy.gaze["mode"] == MODES[0]
    assert legacy.gaze["calibration"] == mapping

    toggle.click()
    assert not tab.isHidden() and c.status == c.STOPPED
    tab.click()
    assert w.stack.currentWidget() is w.gaze
    w.gaze.save("calibration", mapping)
    w.gaze.group.buttons()[2].click()
    saved, warning = load_profile(env.path)
    assert not warning and saved.general.gaze_enabled and saved.gaze["mode"] == MODES[2]
    c.start()
    assert c.status == c.STARTING
    toggle.click()
    assert c.status == c.STOPPING and c._stop.is_set()
    assert tab.isHidden() and w.stack.currentWidget() is w.dashboard
    saved, warning = load_profile(env.path)
    assert not warning and not saved.general.gaze_enabled
    assert saved.gaze["mode"] == MODES[0] and saved.gaze["calibration"] == mapping
    c._thread = None
    c._set_status(c.STOPPED)
    toggle.click()
    assert w.gaze.group.buttons()[0].isChecked()
    c.start()
    toggle.click()
    assert c.status == c.STARTING and not c._stop.is_set()
    c._thread = None
