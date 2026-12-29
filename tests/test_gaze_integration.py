"""Deterministic input fixtures. Nothing opens the camera or sends desktop actions."""

import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from config import AppConfig
from gesture_control.engine import GestureEngine
from gesture_control.gaze import CHECK, GRID, MODES, Dwell, Gaze, features, fit, metrics, predict, settings
from gesture_control.motion import Air, Features, load, match
from gesture_control.os_control import DryRunController
from gesture_control.profile import Profile, load_profile, save_profile
from gesture_control.recognizer import Gesture, GestureReading

SCREEN = (0, 0, 1920, 1080, "test", 1.0)
KEY = list(SCREEN) + ["camera", 0, True, 0, 480, 640]


def data(x=0.5, y=0.5, lid=0.22):
    return ((x - 0.5) * 0.23, (y - 0.5) * 0.14, 0.0, 0.32, lid, lid)


def gaze(**options):
    c = fit([data(*p) for p in GRID], KEY)
    return Gaze(dict(calibration=c, mode=MODES[1], **options), SCREEN)


def engine(monkeypatch):
    e = GestureEngine(AppConfig(), DryRunController(), Profile())
    monkeypatch.setattr(e.router, "scope_block", lambda: None)
    monkeypatch.setattr(e.router.watcher, "current", lambda: None)
    monkeypatch.setattr("gesture_control.gaze.foreground_window", lambda: 1)
    return e


def test_fit_validation_and_profile(tmp_path):
    p = Profile()
    p.gaze = gaze().o
    save_profile(p, tmp_path / "file")
    profile, err = load_profile(tmp_path / "file")
    assert err is None
    c = profile.gaze["calibration"]
    errors = [np.linalg.norm((predict(c, data(*xy)) - xy) * SCREEN[2:4]) for xy in CHECK]
    assert max(errors) < 22 and "80%" in metrics(errors, SCREEN[2:4], 8, 10)
    with pytest.raises(ValueError):
        fit([data()] * 9, KEY)
    assert settings({"calibration": {"coef": "NaN"}, "delay": -1})["calibration"] == {}
    assert settings({"mode": "wrong"})["mode"] == MODES[0]


def test_eye_geometry():
    p = np.zeros((478, 2))
    for x, (a, b, c, d, i) in zip([20, 90], [(33, 133, 159, 145, 468), (362, 263, 386, 374, 473)]):
        p[[a, b, c, d, i]] = [[x, 40], [x + 30, 40], [x + 15, 37], [x + 15, 43], [x + 16, 40]]
    p[1] = [70, 70]
    assert features(p) is not None and np.allclose(features(p), features(1.7 * p + 30))
    assert features(p[:468]) is None
    p[1] = [400, 500]
    assert features(p) is None


def test_dwell_cooldown_and_release():
    o = settings({})
    d = Dwell()
    for t in (0, 0.2, 0.8):
        assert not d.update(t, (10, 20), o)
    assert not d.update(0.95, None, o)
    assert not d.update(1, (10, 20), o)
    assert d.update(2.1, (10, 20), o)
    assert not d.update(12, (10, 20), o)
    assert not d.update(12.2, (400, 20), o)
    assert d.update(13.3, (400, 20), o)


def test_tracking_context_loss_and_pause(monkeypatch):
    e = engine(monkeypatch)
    g = gaze(dwell=True)
    moves = []
    e.os.move_cursor = lambda x, y: moves.append((x, y))
    for i in range(9):
        g.observe(data(1.07, 0.45), 1 + i * 0.05, KEY)
        g.drive(e)
    assert moves and all(0 <= x < 1920 and 0 <= y < 1080 for x, y in moves)
    n = len(moves)
    for t, obs, key in [(1.5, None, KEY), (1.6, data(), KEY + [90]), (1.7, data(2, 0.3), KEY)]:
        g.observe(obs, t, key)
        g.drive(e)
        assert g.sample.pos is None and g.dwell.progress == 0
    e.toggle_pause.set()
    for i in range(40):
        g.observe(data(), 2 + i * 0.05, KEY)
        g.drive(e)
    assert len(moves) == n and not g.events


@pytest.mark.parametrize(("frames", "hits"), [(3, 0), (14, 1), (40, 0)])
def test_blink(monkeypatch, frames, hits):
    e = engine(monkeypatch)
    g = gaze(blink=True)
    for i in range(16 + frames):
        g.observe(data(lid=0.02 if 8 <= i < 8 + frames else 0.22), 1 + i * 0.05, KEY)
        g.drive(e)
    assert len(g.events) == hits and not e.os._button_down


def test_edge_scroll(monkeypatch):
    e = engine(monkeypatch)
    g = gaze(scroll=True)
    seen = []
    e.os.scroll = seen.append
    for i in range(27):
        g.observe(data(0.5, 0.03), 1 + i * 0.05, KEY)
        g.drive(e)
    assert seen == [1, 1]
    for i in range(30):
        g.observe(data(), 2.4 + i * 0.05, KEY)
        g.drive(e)
    assert len(seen) == 2


def test_hybrid_one_jump_then_manual(monkeypatch):
    e = engine(monkeypatch)
    g = gaze()
    moves = []
    e.os.move_cursor = lambda x, y: moves.append((x, y))
    r = GestureReading(Gesture.POINTER, False, 1.0, 0, (0.65, 0.5), (0.5, 0.52), {}, {})
    for i in range(46):
        t = 1 + i / 30
        g.observe(data(0.25 if i < 25 else 0.8, 0.5), t, KEY)
        assert not g.hybrid(e, r, t)
        if i == 36:
            r.index_tip = (0.71, 0.5)
        e.mapper.update(r, t)
    assert e.mapper._cursor.anchor
    assert 420 < moves[0][0] < 550
    assert moves[0][0] + 30 < moves[-1][0] < 900
    e.mapper.set_paused(True, t)
    assert not e.mapper._cursor


def test_direct_pinch_once_and_revalidation(monkeypatch):
    e = engine(monkeypatch)
    g = gaze(pinch=True)
    for i in range(42):
        t = 1 + i / 30
        g.observe(data(), t, KEY)
        g.hybrid(e, NS(pinch_active=i >= 10), t)
    assert len(g.events) == 1
    g.observe(None, 2.5, KEY)
    assert g.hybrid(e, NS(pinch_active=True), 2.5)
    assert not g.hybrid(e, NS(pinch_active=False), 2.55)
    assert e.mapper.gaze_anchor is None


@pytest.mark.parametrize("idx", range(13))
def test_commands_replayed_through_confirmation(idx):
    f = Features()
    cmd = f.commands[idx]
    cmd["enabled"] = True
    air = Air()
    calls = []

    def feed(t, pose, p=(0, 0), trigger=False):
        air.feed(NS(gesture=pose, index_tip=p), 1.5, t, f, trigger, calls.append)

    feed(1, Gesture.OPEN_PALM, trigger=True)
    feed(1.6, Gesture.OPEN_PALM, trigger=True)
    for i, p in enumerate(np.array(cmd["samples"][0]) * [0.34, 0.51] + 0.5):
        feed(2 + i * 0.025, Gesture.POINTER, p)
    for i in range(15):
        feed(4 + i * 0.05, Gesture.OPEN_PALM)
    assert calls == [cmd["steps"]]
    assert not air.active and len(air.raw) == 64


@pytest.mark.parametrize("scale", [0.18, 0.36, 0.82])
def test_noisy_z(scale):
    f = Features()
    pts = np.array(f.commands[2]["samples"][0])
    pts = pts @ np.array([[1.0, 0.08], [-0.07, 0.61]]) * scale + 0.5
    pts += np.random.default_rng(2).normal(0, 0.004, pts.shape)
    assert match(pts, f)[0]["name"] == "Z"
    assert not match(pts[:4], f)[0]
    assert not match(np.ones((35, 2)), f)[0]


def test_measured_z_trace_dispatch_and_migration(monkeypatch):
    # Detector output from a translated MediaPipe pointing_up still. No webcam or human accuracy claim.
    pts = json.loads((Path(__file__).parent / "fixtures/z_detected.json").read_text())
    e = engine(monkeypatch)
    f = e.profile.features
    f.air = True
    f.commands[2]["steps"] = [dict(type="hotkey", value=k) for k in ("alt+space", "n")]
    assert load(vars(f)).commands[2]["steps"][0]["value"] == "minimize_window"
    calls = []
    e.os.trigger = calls.append
    ctl = e.controls
    h = NS(aspect=4 / 3)
    r = NS(gesture=Gesture.OPEN_PALM, palm_center=(0.2, 0.25))
    for t in (0, 0.6):
        ctl.route(r, h, t)
    r.gesture = Gesture.POINTER
    for t, x, y in pts:
        r.index_tip = (x, y)
        ctl.route(r, h, t + 1)
    r.gesture = Gesture.OPEN_PALM
    for i in range(20):
        ctl.route(r, h, 3 + i * 0.05)
    assert calls == ["minimize_window"]
    assert ctl.air.ranks[0][0] == "Z"
    f.commands[2]["steps"] = [dict(type="hotkey", value="ctrl+b")]
    assert load(vars(f)).commands[2]["steps"][0]["value"] == "ctrl+b"


def test_secondary_only_dispatch_and_permission(monkeypatch):
    e = engine(monkeypatch)
    e.profile.features.dual = True
    ctl = e.controls
    ctl.lab = "dual"
    ctl.secondary = NS(world=None, raw_image=None, aspect=1)
    monkeypatch.setattr(ctl.other, "recognize", lambda *_: NS(gesture=Gesture.NONE))
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: "thumbs_up")
    e.profile.permissions["volume"] = False
    for t in (1, 1.36):
        ctl.route(None, None, t)
    assert not ctl.events and "permission" in ctl.reason
    e.profile.permissions.update(keyboard=False, volume=True)
    for t in (1.4, 1.7, 2.1):
        ctl.route(None, None, t)
    assert e.os.get_volume() == 0.55 and len(ctl.events) == 1
    ctl.secondary = None
    ctl.route(None, None, 3)
    assert ctl.key is None


def test_air_tracking_loss():
    a = Air()
    for t in (0, 0.6):
        a.feed(NS(gesture=Gesture.OPEN_PALM), 1, t, Features(), True, pytest.fail)
    a.feed(None, 1, 1, Features(), False, pytest.fail)
    assert not a.active and "lost" in a.view[1]


def test_calibration_dialog_and_dry_run(monkeypatch, tmp_path):
    from copy import deepcopy

    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from gesture_control.gui.gaze_page import GazePage, Trial
    from gesture_control.gui.state import AppState, EngineController

    app = QApplication.instance() or QApplication([])
    state = AppState(tmp_path / "settings.json", tmp_path / "cal.json")
    ctrl = EngineController(state)
    state.profile.general.gaze_enabled = True
    page = GazePage(state, ctrl)
    page.resize(1000, 750)
    for mode, b in zip(MODES, page.group.buttons()):
        b.click()
        assert state.profile.gaze["mode"] == mode
    monkeypatch.setattr("gesture_control.gui.state.threading.Thread.start", lambda t: None)
    d = Trial(page, "Calibrate")
    d.resize(960, 650)
    d.show()
    app.processEvents()
    QTest.keyClick(d, Qt.Key_Return)
    ctrl.engine = ctrl._make_engine(deepcopy(state.profile))
    ctrl._set_status(ctrl.RUNNING)
    assert ctrl.practice and isinstance(ctrl.engine.os, DryRunController)
    assert ctrl.engine.profile.gaze["mode"] == MODES[1]
    g = ctrl.engine.gaze = gaze()
    g.o["calibration"] = {}
    clock = NS(t=20)
    monkeypatch.setattr("gesture_control.gui.gaze_page.time", NS(monotonic=lambda: clock.t))
    for _ in range(500):
        if d.finished_test:
            break
        clock.t += 0.05
        g.observe(data(*d.targets[d.i]), clock.t, KEY)
        d.tick()
        if d.i == 2:
            d.grab()
    assert d.finished_test and len(d.pairs) == 5 and len(d.rows) == 9
    assert state.profile.gaze["mode"] == MODES[2] and "Mean" in state.profile.gaze["calibration"]["report"]
    assert not d.heat.max()
    d.heat[4, 7] = 0.1
    d.toggle()
    assert d.overlay and not d.image.isNull()
    d.clear()
    assert not d.heat.max() and d.image is None
    d.reject()
    before = deepcopy(state.profile.gaze)
    d = Trial(page, "Calibrate")
    d.reject()
    assert state.profile.gaze == before
    page.close()


@pytest.mark.parametrize(
    ("fixture", "action"),
    [("assets_thumb_up", "Volume up"), ("gesture_recognizer_thumbs_down", "Volume down"), ("assets_victory", "Scroll")],
)
def test_secondary_from_recorded_landmarks(fixture, action, monkeypatch):
    d = np.load(Path(__file__).parent / "fixtures/real_hand_landmarks.npz")
    k = next(k[:-5] for k in d.files if f"|{fixture}|raw|0|world" in k)
    e = engine(monkeypatch)
    e.profile.features.dual = True
    c = e.controls
    c.secondary = NS(world=d[k + "world"], raw_image=d[k + "image"], aspect=float(d[k + "aspect"]))
    c.lab = "dual"
    for t in (1.0, 1.18, 1.36, 1.42):
        c.route(None, None, t)
    assert c.key == action
    if action == "Scroll":
        c.secondary.raw_image[:, 1] -= 0.18
        c.route(None, None, 1.48)
        assert c.events[-1][0] == "Scroll up"
    else:
        assert c.events[-1][0] == action


def test_secondary_activation_then_primary_z(monkeypatch):
    e = engine(monkeypatch)
    c = e.controls
    f = e.profile.features
    f.dual = f.air = True
    seen = []
    e.os.trigger = seen.append
    c.secondary = NS(world=None, raw_image=None, aspect=1.0)
    monkeypatch.setattr(c.other, "recognize", lambda *_: NS(gesture=Gesture.NONE))
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: "call")
    r = NS(gesture=Gesture.NONE, palm_center=(0.6, 0.6))
    h = NS(aspect=1.0)
    for t in (1, 1.6):
        assert c.route(r, h, t)
    assert c.air.active
    c.secondary = None
    r.gesture = Gesture.POINTER
    for i, p in enumerate(np.asarray(f.commands[2]["samples"][0]) * 0.42 + 0.5):
        r.index_tip = p
        c.route(r, h, 2 + i * 0.03)
    r.gesture = Gesture.OPEN_PALM
    for i in range(4):
        c.route(r, h, 4 + 0.04 * i)
    assert seen == ["minimize_window"] and c.air.result[1] == "Z"


def test_minimize_refuses_a_different_foreground(monkeypatch):
    from gesture_control.os_control import minimize_window

    monkeypatch.setattr("gesture_control.os_control.foreground_window", lambda: None)
    with pytest.raises(RuntimeError):
        minimize_window(123)


def test_secondary_cooldown_blocks_duplicates(monkeypatch):
    e = engine(monkeypatch)
    c = e.controls
    e.profile.features.dual = True
    e.profile.features.secondary["PEACE"] = "Shortcut"
    c.secondary = NS(world=None, raw_image=None, aspect=1.0)
    seen = []
    e.os.press_keys = seen.append
    hand = NS(gesture=Gesture.PEACE)
    monkeypatch.setattr(c.other, "recognize", lambda *_: hand)
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: None)
    for i in range(45):
        hand.gesture = Gesture.NONE if i == 24 else Gesture.PEACE
        c.route(None, None, 1 + i / 30)
    assert seen == [["ctrl", "z"]]


def test_gaze_screen_camera_and_mode_guard():
    from gesture_control.gaze import context

    p = Profile()
    key = context(p, SCREEN, (720, 1280, 3), True)
    p.general.camera_index += 1
    assert key != context(p, SCREEN, (720, 1280, 3), True)
    p.general.camera_index -= 1
    assert key != context(p, SCREEN, (720, 1280, 3), False)
    assert key != context(p, SCREEN[:-1] + (1.25,), (720, 1280, 3), True)
    assert key != context(p, SCREEN, (480, 640, 3), True)


def test_mouse_revocation_stops_gaze(monkeypatch):
    e = engine(monkeypatch)
    e.profile.permissions["mouse"] = False
    g = gaze(dwell=True, scroll=True)
    e.os.move_cursor = e.os.scroll = e.os.mouse_down = lambda *_: pytest.fail("mouse disabled")
    for i in range(40):
        g.observe(data(), 1 + i * 0.05, KEY)
        g.drive(e)
    assert not g.events and not g.dwell.progress
