"""Deterministic software tests only. No camera, OS injection or human scores."""

import math
import os
from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from config import AppConfig
from gesture_control.engine import GestureEngine
from gesture_control.gui.spatial import Inspector, project, rotation
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.workflows import Studio, WheelPage, Workflow
from gesture_control.interaction import Interaction, Macro, Sequence, Wheel, sector, valid_steps
from gesture_control.os_control import DryRunController
from gesture_control.profile import Profile, load_profile, profile_from_dict
from gesture_control.recognizer import HAND_CONNECTIONS, Gesture
from gesture_control.router import ProfileRouter
from gesture_control.steps import Step, StepRunner


def setup_tools():
    p = Profile()
    p.wheel.enabled = True
    p.permissions["keyboard"] = True
    watch = Mock()
    watch.current.return_value = (1, "example.exe")
    watch.is_own_window.return_value = False
    return Interaction(ProfileRouter(p, Mock(), watch))


def reading(k="NONE", x=0.5, y=0.5):
    return SimpleNamespace(gesture=Gesture(k), palm_center=(x, y), custom=None, pinch_ratio=0.31)


def hold(a, k, t, x=0.5, y=0.5, pose=None):
    return [a.update(reading(k, x, y), pose, t + i * 0.03) for i in range(4)]


def macro(*keys):
    return Macro(str(keys), str(keys), list(keys), [Step("system", "mute")])


@pytest.mark.parametrize("n", range(4, 9))
def test_sectors(n):
    assert sector(0.01, 0.01, n, 0.05) is None
    for i in range(n):
        angle = i * math.tau / n
        assert sector(math.sin(angle), -math.cos(angle), n, 0.05) == i
        angle += 0.51 * math.tau / n
        assert sector(math.sin(angle), -math.cos(angle), n, 0.05) == (i + 1) % n
        assert sector(math.sin(angle), -math.cos(angle), n, 0.05, i) == i


def test_wheel_consumes_confirmation_and_release():
    a = setup_tools()
    hold(a, "NONE", 1, pose="three")
    assert a.active
    assert a.update(reading(y=0.2), None, 2)
    assert a.selected == 0
    assert all(hold(a, "PINCH", 3, y=0.2))
    assert not a.active
    a.router.runner._worker.join(1)
    a.router.runner.os.trigger.assert_called_once_with("play_pause")
    assert all(hold(a, "PINCH", 4))
    hold(a, "NONE", 5)
    assert not a.locked


@pytest.mark.parametrize("reason", ["lost", "cancel", "timeout", "focus", "fist", "permission"])
def test_wheel_cancel(reason):
    a = setup_tools()
    a.open.set()
    a.update(reading(), None, 0)
    a.update(reading(y=0.2), None, 0.2)
    if reason == "lost":
        a.update(None, None, 0.4)
    if reason == "timeout":
        a.update(reading(), None, 11)
    if reason == "focus":
        a.router.watcher.current.return_value = (2, "other.exe")
        a.update(reading(), None, 0.5)
    if reason == "cancel":
        a.cancel.set()
        a.update(reading(), None, 0.4)
    if reason == "fist":
        hold(a, "FIST", 1)
    if reason == "permission":
        a.router.profile.permissions["keyboard"] = False
        hold(a, "PINCH", 1, y=0.2)
        assert "permission" in a.note
    assert not a.active
    a.router.runner.os.trigger.assert_not_called()


def test_prefix_and_timeout():
    s = Sequence()
    first = macro("FIST")
    long = macro("FIST", "PEACE")
    assert not s.feed("FIST", 0, [first, long])
    assert s.feed("PEACE", 0.5, []) == long
    s.feed("FIST", 1, [first, long])
    assert s.feed(None, 4, []) == first
    s.feed("FIST", 5, [long])
    assert not s.feed(None, 8, []) and not s.path
    s.feed("FIST", 9, [long])
    assert not s.feed("PINCH", 10, []) and not s.path


def test_repeats_and_scope():
    a = setup_tools()
    m = macro("FIST", "FIST")
    a.router.profile.macros = [m]
    assert all(hold(a, "FIST", 1))
    a.update(reading(), None, 1.15)
    hold(a, "FIST", 1.2)
    assert len(a.sequence.path) == 1
    hold(a, "NONE", 1.4)
    hold(a, "FIST", 1.6)
    a.router.runner._worker.join(1)
    a.router.runner.os.trigger.assert_called_once_with("mute")
    assert "Cooling" in a.execute(m, 2)
    m.scope = "other.exe"
    assert "scope" in a.execute(m, 5)


def test_corrupt_or_missing_references():
    a = setup_tools()
    p = a.router.profile
    p.macros = [macro("custom:missing")]
    assert "missing" in a.execute(p.macros[0], 1)
    assert profile_from_dict(asdict(p)).wheel == p.wheel
    raw = asdict(p)
    raw["wheel"]["shortcut"] = "<ctrl>+<alt>+g"
    raw["macros"][0]["steps"] = [{"type": "shell", "value": "invalid"}]
    recovered = profile_from_dict(raw)
    assert recovered.wheel == Wheel() and not recovered.macros
    assert not valid_steps([Step("app", "x.cmd")])
    assert not valid_steps([Step("level", "101")])
    assert not valid_steps([Step("wait", "31000")])


@pytest.mark.parametrize("stop", ["cancel", "revoke", "normal"])
def test_worker(stop):
    allowed = {"volume", "keyboard"}
    ctl = Mock(spec=DryRunController)
    runner = StepRunner(ctl, allowed.__contains__)
    assert not runner.run([Step("system", "mute"), Step("wait", "130"), Step("level", "25")], background=True)
    assert runner.run([Step("system", "copy")])
    if stop == "cancel":
        runner.cancel()
    if stop == "revoke":
        allowed.remove("volume")
    runner._worker.join(1)
    if stop == "normal":
        assert [c[0] for c in ctl.method_calls] == ["trigger", "set_volume"]
        ctl.set_volume.assert_called_once_with(0.25)
    else:
        ctl.set_volume.assert_not_called()


def test_graphics():
    xyz = np.arange(63).reshape(21, 3)
    mat = rotation((31, 67, 92))
    assert np.allclose(mat @ mat.T, np.eye(3))
    assert np.linalg.det(mat) == pytest.approx(1)
    assert set(sum(HAND_CONNECTIONS, ())) == set(range(21))

    def f(x, z):
        return project(x, (0, 0, 0), (400, 300), z, False)

    a = f(xyz, 1)
    assert np.allclose(a, f(xyz * 2 + 95, 1))
    assert np.allclose(a[10, :2], [200, 150])
    assert np.allclose(f(xyz, 2)[:, :2] - [200, 150], 2 * (a[:, :2] - [200, 150]))
    assert not np.allclose(a, project(xyz, (0, 0, 0), (400, 300)))
    for bad in [None, [], np.full((21, 3), np.nan), ["bad"]]:
        assert f(bad, 1) is None


def test_safe_sampling():
    e = GestureEngine(AppConfig(), DryRunController(), Profile())
    e.inhibit = True
    e._handle_sampling(1)
    assert e.mapper.paused
    e.inhibit = False
    e._handle_sampling(2)
    assert not e.mapper.paused


@pytest.fixture
def ui(tmp_path):
    app = QApplication.instance() or QApplication([])
    state = AppState(tmp_path / "profile.json", tmp_path / "calibration.json")
    ctrl = EngineController(state)
    yield state, ctrl
    ctrl.shutdown()
    app.processEvents()


def test_editor_and_wheel(ui):
    s, c = ui
    studio = Studio(s, c)
    dialog = Workflow(studio, macro("PINCH"))
    dialog.append()
    dialog.pop()
    dialog.save()
    assert dialog.result() == 1
    s.profile.macros.append(dialog.obj)
    wheel = WheelPage(s, c)
    wheel.on.setChecked(True)
    wheel.move(1)
    wheel.save()
    p = load_profile(s.path)[0]
    assert p.macros == s.profile.macros and p.wheel.enabled
    view = Inspector()
    view.hand.scale(2)
    view.hand.view()
    assert view.hand.zoom == 1
    for widget in (studio, wheel, view):
        widget.deleteLater()


def test_shared_engine_interrupt(monkeypatch):
    import threading

    import gesture_control.engine as core

    cfg = AppConfig()
    cfg.detection.detect_every_n = 1
    p = Profile()
    p.wheel.enabled = True
    e = GestureEngine(cfg, DryRunController(), p)
    e.preview_enabled = False
    stop = threading.Event()
    camera = Mock()
    camera.start.return_value = camera
    camera.read.side_effect = [SimpleNamespace(timestamp=i, rgb=None) for i in (1, 2, 3)]
    detector = Mock()
    detector.detect.return_value = SimpleNamespace(world=np.ones((21, 3)), aspect=1)
    monkeypatch.setattr(core, "CameraStream", lambda _: camera)
    monkeypatch.setattr(core, "HandDetector", lambda *_: detector)
    r = reading()
    r.index_tip = (0.5, 0.5)
    monkeypatch.setattr(e, "_recognize", lambda _: r)
    e.tools.open.set()

    def frame(_, stats):
        if e.latest[0] == 1:
            assert e.tools.active and e.latest[1].shape == (21, 3)
            e.toggle_pause.set()
        else:
            assert e.mapper.paused and not e.tools.active
            stop.set()

    e.run(stop, frame)
    assert e.latest is None
    camera.stop.assert_called_once()
    detector.close.assert_called_once()


@pytest.mark.parametrize("purpose", ["wheel", "test:t"])
def test_simulated_sessions(ui, purpose):
    state, c = ui
    c.purpose = purpose
    c.practice = True
    e = c._make_engine(state.profile)
    assert isinstance(e.os, DryRunController)
    assert e.tools.wheel_only == (purpose == "wheel")
    assert bool(e.tools.test) == purpose.startswith("test:")
