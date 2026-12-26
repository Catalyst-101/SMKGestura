import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

from config import AppConfig
from gesture_control.assist import Assist, scan
from gesture_control.detection import HandDetector
from gesture_control.engine import GestureEngine
from gesture_control.motion import Air, Features, match, normalize
from gesture_control.os_control import DryRunController
from gesture_control.phone import Phone
from gesture_control.profile import Profile, load_profile, save_profile
from gesture_control.recognizer import Gesture


@pytest.mark.parametrize("i", range(11))
def test_directional_templates(i):
    f = Features()
    expected = f.commands[i]
    p = np.asarray(expected["samples"][0]) * 0.35 + [0.6, 0.2]
    assert match(p, f)[0] == expected
    assert not match(p[:6], f)[0]


def test_ambiguous_unknown_and_duplicate(tmp_path):
    profile = Profile()
    f = profile.features
    f.commands.append(dict(f.commands[0], name="Custom", builtin=False))
    path = f.commands[0]["samples"][0]
    assert match(path, f)[0] is None
    assert not match(np.random.default_rng(42).random((40, 2)), f)[0]
    f.commands[0]["enabled"] = False
    save_profile(profile, tmp_path / "profile")
    loaded, warning = load_profile(tmp_path / "profile")
    assert not warning and match(path, loaded.features)[0]["name"] == "Custom"
    assert np.isfinite(normalize([(1, 2)] * 50)).all()


def test_air_gate_and_cancel():
    air = Air()
    f = Features()
    events = []

    def feed(t, x, pose=Gesture.POINTER, trigger=False):
        return air.feed(NS(gesture=pose, index_tip=(x, 0.5)), 1, t, f, trigger, events.append)

    for t in range(10):
        assert not feed(t, t / 10)
    feed(11, 0, trigger=True)
    feed(11.6, 0, trigger=True)
    for t in range(20):
        feed(12 + t / 20, t / 22)
    for t in range(3):
        feed(14 + t / 20, 0, Gesture.OPEN_PALM)
    assert events == [f.commands[6]["steps"]]
    feed(16, 0, Gesture.NONE)
    feed(17, 0, trigger=True)
    feed(18, 0, trigger=True)
    air.cancel = True
    feed(19, 0)
    assert not air.active and len(events) == 1


def test_assist_geometry():
    f = Features()
    a = Assist()
    p = np.array([-115.0, 10.0])
    item = (-100, 0, -80, 20, -91, 9)
    assert np.allclose(a.move(p, 1, [], f), p)
    assert p[0] < a.move(p, 1.1, [item], f)[0] < item[4]
    a.move(p, 1.15, [item, (-102, 0, -80, 20, -90, 10)], f)
    assert a.target == item
    f.bubble = True
    assert np.allclose(a.move(p, 1.2, [item], f), item[4:])
    a.settings = f
    assert np.allclose(a.apply(p, 1.3, True), p) and a.target is None
    a.precise = True
    a.move(p, 2, [], f)
    assert a.move(p + [10, 0], 2.1, [], f)[0] < -105


def test_elements_no_text_access():
    item = NS(
        CurrentControlType=50000,
        CurrentIsOffscreen=False,
        CurrentBoundingRectangle=NS(left=-120, top=0, right=-80, bottom=40),
        GetClickablePoint=lambda: (NS(x=-87, y=23), True),
    )
    u = NS(
        ElementFromHandle=lambda _: NS(FindAll=lambda *_: NS(Length=1, GetElement=lambda _: item)),
        CreatePropertyCondition=lambda *_: True,
    )
    assert list(scan(u, 12)) == [(-120, 0, -80, 40, -87, 23)]
    item.CurrentIsOffscreen = True
    assert not list(scan(u, 12))


def test_roles_order_and_mirror():
    class Filter:
        def reset(self):
            pass

        def __call__(self, x, t):
            return x

    d = HandDetector.__new__(HandDetector)
    d.history = {}
    d.pairs = {k: (Filter(), Filter()) for k in ("Left", "Right")}
    d.mirror = True
    d.dominant = "Right"

    def detect(t, *labels):
        d.secondary = None
        pts = [[NS(x=0.8 if name == "Right" else 0.2, y=0, z=0)] * 21 for name in labels]
        return d.assign(
            NS(
                hand_landmarks=pts,
                hand_world_landmarks=pts,
                handedness=[
                    [NS(category_name=("Left" if k == "Right" else "Right") if d.mirror else k, score=0.98)]
                    for k in labels
                ],
            ),
            t,
            1,
        )

    assert detect(0, "Left", "Right").image[0, 0] == 0.8
    assert detect(0.1, "Right", "Left").image[0, 0] == 0.8
    assert detect(0.2, "Left") is None
    d.dominant = "Left"
    assert detect(0.3, "Left").handedness == "Left"
    d.mirror = False
    assert detect(1, "Left").handedness == "Left"


def test_secondary_zoom_and_pause(monkeypatch):
    p = Profile()
    p.features.dual = p.features.zoom = True
    p.permissions["keyboard"] = True
    e = GestureEngine(AppConfig(), DryRunController(), p)
    c = e.controls
    other = NS(gesture=Gesture.OPEN_PALM, palm_center=(0.3, 0.65))
    r = NS(gesture=Gesture.OPEN_PALM, palm_center=(0.6, 0.65))
    c.secondary = NS(world=None, raw_image=None, aspect=1)
    monkeypatch.setattr(c.other, "recognize", lambda *_: other)
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: None)
    monkeypatch.setattr(e.router, "scope_block", lambda: None)
    events = []
    monkeypatch.setattr(e.router.runner, "run", lambda steps: events.append(steps[0].value))
    for t in [1, 1.4]:
        assert c.route(r, None, t)
    other.palm_center = (0.1, 0.65)
    c.route(r, None, 1.5)
    assert events == ["ctrl+="]
    e.toggle_pause.set()
    other.palm_center = (0.4, 0.65)
    c.route(r, None, 2)
    assert events == ["ctrl+="]
    c.secondary = None
    assert not c.route(r, None, 3)


def test_phone_source():
    p = Phone()
    p.start("http://unsafe.invalid")
    assert not p.active
    f = Features(rotation=90, mirror=False)
    src = p.source(NS(processing_scale=1), f)
    with pytest.raises(RuntimeError):
        src.start()
    frame = np.zeros((4, 6, 3), np.uint8)
    frame[:, :, 0] = 33
    p.received = time.monotonic()
    p.frame = (frame, p.received)
    out = src.start().read(0.1)
    assert out.rgb.shape == (6, 4, 3) and out.rgb[0, 0, 2] == 33
    p.received -= 1
    with pytest.raises(RuntimeError):
        src.read(0.01)
    src.stop()
    assert not src.live()


def test_air_action_safety(monkeypatch):
    e = GestureEngine(AppConfig(), DryRunController(), Profile())
    c = e.controls
    c.t = 1
    seen = []
    monkeypatch.setattr(e.router, "scope_block", lambda: None)
    monkeypatch.setattr(e.os, "press_keys", lambda v: seen.append(v))
    steps = [{"type": "hotkey", "value": "ctrl+z"}]
    e.profile.permissions["keyboard"] = False
    c.execute(steps)
    assert "Blocked" in c.air.view[1]
    e.profile.permissions["keyboard"] = True
    e.ink = NS(active=True)
    c.execute(steps)
    e.ink.active = False
    c.practice = True
    c.execute(steps)
    c.practice = False
    e.toggle_pause.set()
    c.execute(steps)
    assert not seen
    e.toggle_pause.clear()
    c.execute(steps)
    assert seen == [["ctrl", "z"]]


def test_qr_payload_round_trip():
    import cv2
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from gesture_control.gui.features import qr

    app = QApplication.instance() or QApplication([])
    value = "https://smkgestura-connect.vercel.app/#" + "a" * 64 + "." + "b" * 64
    image = qr(value).toImage().convertToFormat(QImage.Format_Grayscale8)
    img = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, : image.width()]
    assert app and cv2.QRCodeDetector().detectAndDecode(img)[0] == value


@pytest.mark.parametrize("mirrored", [True, False])
def test_physical_identity(mirrored):
    from gesture_control.detection import physical_hand

    for real, opposite in [("Left", "Right"), ("Right", "Left")]:
        raw = opposite if mirrored else real
        assert physical_hand(raw, mirrored) == real
        assert physical_hand(raw, mirrored, True) == opposite


def test_ambiguous_hands_do_not_force_a_primary():
    d = HandDetector.__new__(HandDetector)
    d.mirror = False
    d.dominant = "Right"
    d.history = {}

    def frame(labels):
        points = [[NS(x=0.5, y=0.4, z=0)] * 21 for _ in labels]
        return NS(
            hand_landmarks=points,
            hand_world_landmarks=points,
            handedness=[[NS(category_name=k, score=v)] for k, v in labels],
        )

    for labels in [[("Left", 0.9), ("Left", 0.91)], [("Right", 0.59)], [("Left", 0.9), ("Right", 0.95)]]:
        assert d.assign(frame(labels), 1, 1) is None
        assert d.uncertain and d.secondary is None


def active_pointer(monkeypatch):
    from gesture_control.actions import Mode
    from gesture_control.recognizer import GestureReading

    p = Profile()
    p.features.dual = p.features.air = True
    p.permissions["mouse"] = True
    e = GestureEngine(AppConfig(), DryRunController(), p)
    monkeypatch.setattr(e.router, "scope_block", lambda: None)
    r = GestureReading(Gesture.POINTER, False, 1.0, 0, (0.32, 0.45), (0.5, 0.52), {}, {})
    h = NS(aspect=1, score=0.95)
    for i in range(22):
        r.gesture = Gesture.NONE if i == 5 else Gesture.POINTER
        assert not e.controls.route(r, h, i / 30)
        e.mapper.update(r, i / 30)
    assert e.mapper.mode is Mode.POINTER
    return e, r, h


def test_simultaneous_scroll_volume_precision_and_dropout(monkeypatch):
    e, r, h = active_pointer(monkeypatch)
    ctl = e.controls
    ctl.practice = True
    ctl.lab = "dual"
    cursor = e.mapper._cursor
    start = cursor.position
    ctl.secondary = NS(world=None, raw_image=None, aspect=1)
    rr = NS(gesture=Gesture.PEACE, palm_center=(0.2, 0.6))
    monkeypatch.setattr(ctl.other, "recognize", lambda *_: rr)
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: None)
    for t in (1, 1.4, 1.5):
        r.index_tip = (0.6, 0.4)
        if t == 1.5:
            rr.palm_center = (0.2, 0.3)
        assert not ctl.route(r, h, t)
        e.mapper.update(r, t)
    assert cursor.position[0] > start[0] and ctl.events[-1][0] == "Scroll up"
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: "thumbs_up")
    for t in (2, 2.4):
        assert not ctl.route(r, h, t)
    assert ctl.events[-1][0] == "Volume up"
    rr.gesture = Gesture.OPEN_PALM
    monkeypatch.setattr("gesture_control.controls.ready_pose_of", lambda *_: None)
    for t in (3, 3.4):
        assert not ctl.route(r, h, t)
    assert ctl.assist.precise
    ctl.secondary = None
    assert not ctl.route(r, h, 3.5) and not ctl.assist.precise
    assert e.mapper._cursor is cursor
    r.pinch_active = True
    for t in (3.6, 3.7, 3.8):
        e.mapper.update(r, t)
    assert cursor.button_down
    ctl.route(None, None, 3.82)
    assert not cursor.button_down


def test_air_does_not_destroy_pointer(monkeypatch):
    e, r, h = active_pointer(monkeypatch)
    cursor = e.mapper._cursor
    ctl = e.controls
    ctl.air.training = True
    r.gesture = Gesture.OPEN_PALM
    r.palm_center = (0.2, 0.2)
    assert ctl.route(r, h, 1) and ctl.route(r, h, 1.6)
    r.gesture = Gesture.POINTER
    for i in range(22):
        r.index_tip = (0.2 + i * 0.025, 0.5)
        assert ctl.route(r, h, 2 + i * 0.03)
    r.gesture = Gesture.OPEN_PALM
    for t in (3, 3.1, 3.2, 4, 5):
        assert ctl.route(r, h, t)
    assert not ctl.air.active and ctl.air.result[1] == "Right"
    ctl.air.training = False
    r.gesture = Gesture.POINTER
    for t in (6, 6.1):
        ctl.route(r, h, t)
    assert not ctl.route(r, h, 6.2)
    assert e.mapper._cursor is cursor


def test_motion_reasons_and_vertical_direction():
    from gesture_control.motion import evaluate

    f = Features()
    for c in f.commands:
        c["enabled"] = True
        assert evaluate(c["samples"][0], f)[0] == c
    assert evaluate([[0, 0]] * 4, f)[2] == "Incomplete gesture"
    assert evaluate([[0, 0]] * 10, f)[2] == "Movement too small"
    f.commands.append(dict(f.commands[0], name="Duplicate"))
    assert evaluate(f.commands[0]["samples"][0], f)[2] == "Ambiguous command"


def test_settings_and_swap_roundtrip(tmp_path):
    p = Profile()
    p.features.swap_hands = True
    p.features.dominant = "Left"
    p.features.secondary["pinky"] = "Shortcut"
    p.features.shortcut = "ctrl+r"
    save_profile(p, tmp_path / "profile")
    assert load_profile(tmp_path / "profile")[0].features == p.features


def test_target_sequence_requires_modifiers():
    from PySide6.QtWidgets import QApplication

    from gesture_control.gui.interaction_pages import Targets

    app = QApplication.instance() or QApplication([])
    w = Targets()
    w.started = time.monotonic()
    for i in [0, 1, 1, 2, 2]:
        if w.misses == 2:
            w.scrolled = True
        w.select(w.spots[i][:2], w.misses == 1, 0.12)
    assert app and w.index == 3 and w.misses == 2 and w.finished
    w.reset()
    assert not w.finished and not w.times


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_labs_safe_and_navigable(monkeypatch, tmp_path, mode):
    from copy import deepcopy

    from PySide6.QtWidgets import QApplication

    from gesture_control.gui import theme
    from gesture_control.gui.interaction_pages import AirPage, DualPage
    from gesture_control.gui.state import AppState, EngineController

    app = QApplication.instance() or QApplication([])
    state = AppState(tmp_path / "settings.json", tmp_path / "calibration.json")
    ctrl = EngineController(state)
    state.profile.permissions["camera"] = True
    state.profile.permissions["mouse"] = False
    previous = theme.CURRENT_MODE
    theme.apply_theme(mode)
    # Exercise real start/stop and controller setup without opening a camera.
    monkeypatch.setattr(ctrl, "_run", lambda stop: None)
    for cls in [DualPage, AirPage]:
        page = cls(state, ctrl)
        page.resize(920, 700)
        page.show()
        app.processEvents()
        page.begin()
        assert ctrl.practice and ctrl.purpose == page.kind
        engine = ctrl._make_engine(deepcopy(state.profile))
        ctrl.engine = engine
        ctrl._set_status(ctrl.RUNNING)
        assert isinstance(engine.os, DryRunController) and not engine.ink
        if cls is DualPage:
            assert engine.profile.features.dual and not state.profile.permissions["mouse"]
            engine.controls.monitor = (("POINTER", 0.91, "Active", 1), ("PEACE", 0.95, "Scroll", 1), (0.28, 0.4), False)
            page.tick()
            engine.controls.event("Select", (0.1, False), (0.28, 0.4))
            engine.controls.event("Volume up", 0.35)
            page.tick()
            assert page.area.index == 1 and page.volume.value() == 55
        else:
            page.guide.setCurrentText("Clockwise")
            engine.controls.air.result = (10, "Right", 97, "", 1.05)
            page.tick()
            page.tick()
            assert page.attempts == 1 and page.hits == 0
            page.reset()
            page.tick()
            assert page.attempts == 0
        assert not page.grab().isNull()
        page.end()
        ctrl.shutdown()
        ctrl.engine = None
        ctrl._set_status(ctrl.STOPPED)
        page.close()
    theme.apply_theme(previous)
