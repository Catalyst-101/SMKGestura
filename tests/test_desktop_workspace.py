"""Exercise the workspace without starting the camera or controlling desktop windows."""

import os
import threading
import time
from types import SimpleNamespace as NS
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
import pytest
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtWidgets import QApplication

from gesture_control import windows as win
from gesture_control import workspaces as ws
from gesture_control.gui import desks, overview, page_spatial
from gesture_control.gui import screen_tools as ink
from gesture_control.gui.state import AppState, EngineController
from gesture_control.inputs import Direction, LandmarkEvent, Press
from gesture_control.profile import load_profile
from gesture_control.steps import Step, StepRunner

AREA = (-1600, 40, 1600, 900)
W = win.Window(1, 12, "Sensitive title", "a.exe", "C:/a.exe", (-1600, 40, 800, 450), "left")
B = win.Window(2, 13, "Second", "b.exe", "C:/b.exe", (-800, 40, 800, 450), "left")
DISPLAYS = {"left": AREA}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def profile():
    return dict(
        id="f" * 32,
        name="Study",
        description="",
        layout="Saved",
        macro="",
        view="Curve",
        apps=[ws.record(W, DISPLAYS, np.array([1, 1, 0, 2, 1]))],
    )


def test_filter():
    assert win.eligible(78, "Editor", "Normal", 0, True, False)
    for pid, title, kind, style, visible, hidden in [
        (os.getpid(), "a", "x", 0, 1, 0),
        (7, "", "x", 0, 1, 0),
        (7, "a", "WorkerW", 0, 1, 0),
        (7, "a", "x", 128, 1, 0),
        (7, "a", "x", 0, 0, 0),
        (7, "a", "x", 0, 1, 1),
    ]:
        assert not win.eligible(pid, title, kind, style, visible, hidden)


@pytest.mark.parametrize("layout", win.LAYOUTS)
def test_work_area(layout):
    boxes = win.regions(layout, AREA)
    assert sum(w * h for _, _, w, h in boxes) == 1600 * 900
    for box in boxes:
        assert win.absolute(win.relative(box, AREA), AREA) == box == win.clamp(box, AREA)
    assert win.absolute(win.relative(W.rect, AREA), (0, 0, 2000, 1000)) == (0, 0, 1000, 500)


def test_permission_and_undo(monkeypatch):
    d = win.Desktop(lambda k: False)
    with pytest.raises(PermissionError):
        d.act(W, "activate")
    monkeypatch.setattr(win, "valid", lambda w: True)
    monkeypatch.setattr(win, "discover", lambda: [W])
    monkeypatch.setattr(win, "user", Mock())
    d.allowed = lambda k: True
    with pytest.raises(PermissionError):
        d.act(W, "close")
    win.user.PostMessageW.assert_not_called()
    d.act = Mock()
    assert not d.apply([(W, AREA, "normal")])
    assert not d.undo()
    d.act.assert_called_with(W, "place", W.rect)


@pytest.mark.parametrize("layout", overview.VIEWS)
def test_project(app, layout):
    v = overview.Overview()
    v.resize(850, 600)
    v.set_windows([W, B])
    v.set_view(layout, False)
    assert not v.grab().isNull()
    w, poly = v.hit[-1]
    assert v.pick(poly.boundingRect().center()) == w
    v.choose(w)
    v.resize_selected(1.2)
    assert v.pose[w.hwnd][4] > 1
    assert not v.draft
    v.close()


def test_profile_and_monitor_fallback(tmp_path):
    store = ws.Workspaces(tmp_path / "temp.json")
    p = profile()
    store.put(p)
    store.duplicate(p)
    assert len(ws.Workspaces(store.path).profiles) == 2
    assert W.title not in store.path.read_text()
    p["apps"] *= 2
    changes, missing, poses, fallback = ws.match(p, [W], {"other": (0, 0, 1000, 600)})
    assert changes == [(W, (0, 0, 500, 300), "normal")] and missing == [W.path]
    assert fallback and poses[1] == [1, 1, 0, 2, 1]
    store.path.write_text("bad")
    with pytest.raises(ValueError):
        ws.Workspaces(store.path).save()
    assert store.path.read_text() == "bad"


def test_observations(tmp_path):
    db = ws.Workspaces(tmp_path / "temp.json")
    db.observe([W, B], 0)
    assert not db.path.exists()
    db.collect = True
    for t in (0, 1, 300, 599):
        db.observe([B, W, B], t)
    assert not db.recommended()
    db.observe([W, B], 600)
    assert ws.Workspaces(db.path).recommended() == [(3, "a.exe | b.exe")]


def test_ink(app):
    size = QSize(40, 40)
    drawing = ink.Ink()
    pts = [QPointF(4, 4), QPointF(12, 12), QPointF(30, 30)]
    for tool in ink.TOOLS[:-1]:
        assert not ink.path_for(tool, pts, "Test").isEmpty()
    drawing.replace([("Pen", pts, "#123456", 4, 1, "")])
    data = drawing.serialize(size)
    drawing.replace(drawing.lines + [("Eraser", pts, "#000000", 4, 1, "")])
    assert not drawing.paint(size).pixelColor(12, 12).alpha()
    drawing.undo()
    assert drawing.paint(size).pixelColor(12, 12).alpha()
    drawing.redo()
    assert len(drawing.lines) == 2
    drawing.load(data, size)
    assert len(drawing.lines) == 1 and drawing.lines[0][1] == pts


def test_keyboard(monkeypatch):
    assert ink.key_value("a", True, True) == "a"
    assert ink.key_value("2", True, False) == "@"
    assert ink.key_value("Copy", False, False) == "ctrl+c"
    gate = ink.Gate()
    assert [gate.feed("x", t, False, False, 0.6, 0) for t in (0, 0.7, 2)] == [False, True, False]
    fake = NS(target=W, page=NS(allowed=lambda k: False), sender=Mock())
    monkeypatch.setattr(ink, "foreground", lambda w: True)
    ink.Keyboard.send(fake, "q")
    fake.page.allowed = lambda k: True
    monkeypatch.setattr(ink, "foreground", lambda w: False)
    ink.Keyboard.send(fake, "q")
    fake.sender.type.assert_not_called()


def test_edges():
    p = Press()
    assert [p.feed(k) for k in (1, 1, 0, 1, 1, 1, 0, 1, 1)] == [0, 0, 0, 0, 1, 0, 0, 0, 1]
    d = Direction()
    assert not d.feed((0.4, 0.5), 1)
    assert d.feed((0.75, 0.5), 1.28) == "right"
    assert not d.feed((0.1, 0.5), 1.3)


def test_migration_and_macro(tmp_path):
    path = tmp_path / "old.json"
    path.write_text('{"permissions":{"mouse":false}}')
    p = load_profile(path)[0]
    assert not p.permissions["windows"] and not p.permissions["mouse"]
    ctl = Mock()
    runner = StepRunner(ctl, p.permissions.get)
    step = Step("workspace", "Arrange")
    assert runner.run([step]) and runner.run([step, Step("wait", "100")])
    ctl.workspace_command.assert_not_called()
    p.permissions["windows"] = True
    assert runner.run([step]) is None
    runner._worker.join(1)
    ctl.workspace_command.assert_called_once_with("Arrange")


@pytest.fixture
def page(app, tmp_path, monkeypatch):
    for mod in (page_spatial, desks):
        monkeypatch.setattr(mod, "discover", lambda: [W, B])
        monkeypatch.setattr(mod, "monitors", lambda: DISPLAYS)
    state = AppState(tmp_path / "cfg.json", tmp_path / "cal.json")
    c = EngineController(state)
    p = page_spatial.SpatialPage(state, c)
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    app.processEvents()
    p.desktop = Mock()
    p.desktop.apply.return_value = []
    yield p
    c.status = c.STOPPED
    c.engine = None
    p.close()


def test_restore_and_draft(page):
    page.state.profile.permissions["windows"] = True
    page.switch()
    v = page.view
    v.press(v.screen_rect(v.slots[1]).center())
    assert W.hwnd in v.draft
    page.desktop.apply.assert_not_called()
    page.apply()
    page.desktop.apply.assert_called_once_with([(W, v.slots[1], "normal")])
    p = profile()
    page.db.put(p)
    page.restore_profile(p)
    assert page.db.active == p["id"] and v.layout_name == "Curve"
    assert list(v.pose[1]) == [1, 1, 0, 2, 1]
    page.desktop.apply.assert_called_with([(W, W.rect, "normal")])


def test_route_and_pause(page):
    c = page.c
    c.start()
    assert c.status == c.STOPPED
    page.switch()
    assert c.workspace == "Arrange"
    c.status = c.RUNNING
    c.purpose = "Arrange"
    t = time.monotonic()
    e = c.engine = NS(toggle_pause=threading.Event(), mapper=NS(paused=False))
    page.last_seen = t - 0.9
    e.local_sample = LandmarkEvent("test", t, (), None)
    page.press.down = True
    page.tick()
    assert not page.press.down
    page.wheel()
    assert page.menu is not None
    e.toggle_pause.set()
    page.tick()
    assert page.menu is None
    page.desktop.act.assert_not_called()


def test_no_desktop_dispatch(monkeypatch):
    from config import AppConfig
    from gesture_control import engine as core
    from gesture_control.os_control import DryRunController
    from gesture_control.profile import Profile

    cfg = AppConfig()
    cfg.detection.detect_every_n = 1
    e = core.GestureEngine(cfg, DryRunController(), Profile())
    e.local_mode = "Keyboard"
    e.preview_enabled = False
    cam = Mock()
    cam.start.return_value = cam
    cam.read.return_value = NS(timestamp=1, rgb=None)
    e.source_factory = lambda _: cam
    d = Mock()
    d.detect.return_value = None
    d.hands = ()
    monkeypatch.setattr(core, "HandDetector", lambda *_: d)
    e.mapper.update = Mock()
    e.tools.update = Mock()
    stop = threading.Event()

    def frame(*_):
        assert not e.local_sample.tracked
        stop.set()

    e.run(stop, frame)
    e.mapper.update.assert_not_called()
    e.tools.update.assert_not_called()
    assert e.local_sample is None


def test_hand_routes_only_to_draft(page):
    page.switch()
    hand = NS(image=np.full((21, 3), 0.5), aspect=1)
    reading = NS(gesture=NS(value="OPEN_PALM"), palm_center=(0.3, 0.4), pinch_active=False)
    page.route(LandmarkEvent("fixture", 1, (hand,), reading))
    reading.palm_center = (0.6, 0.4)
    page.route(LandmarkEvent("fixture", 1.25, (hand,), reading))
    v = page.view
    assert v.draft[W.hwnd] == v.slots[1]
    reading.gesture.value = "POINTER"
    other = NS(image=np.full((21, 3), 0.5))
    other.image[0, 0] = 0.75
    page.route(LandmarkEvent("fixture", 1.3, (hand, other), reading))
    other.image[0, 0] = 0.875
    page.route(LandmarkEvent("fixture", 1.4, (hand, other), reading))
    assert v.draft[W.hwnd][2] == 1200
    page.cancel()
    assert v.draft[W.hwnd] == v.slots[1]
    page.desktop.apply.assert_not_called()


def test_pair_rejection():
    from gesture_control.detection import PairTracker

    pair = PairTracker()
    a = NS(image=np.zeros((21, 3)), world=np.zeros((21, 3)), handedness="Left")
    b = NS(image=np.zeros((21, 3)), world=np.zeros((21, 3)), handedness="Right")
    assert not pair.order([a, b], 0)
    b.image[0, 0] = 0.4
    assert pair.order([b, a], 1)[0] is a
    b.image[0, 0] = np.nan
    assert not pair.order([b, a], 2)


def test_manual_layer(page, monkeypatch):
    monkeypatch.setattr(ink.Layer, "shortcuts", lambda *_: None)
    page.open_layer("Annotate")
    layer = page.layer
    layer.aim(QPointF(50, 200), True, True)
    assert layer.live
    page.reset_input()
    assert not layer.live and not layer.ink.lines
    layer.select("Laser")
    layer.aim(QPointF(50, 200), True, True)
    assert layer.laser and not layer.ink.lines
    page.finish()
    assert not page.layer and page.c.workspace == "Spatial"
