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
                handedness=[[NS(category_name=k, score=0.98)] for k in labels],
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
    assert detect(1, "Right").handedness == "Left"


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
