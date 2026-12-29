"""No live camera, screenshots, keyboard injection or writes to user settings."""

import os
import threading
import time
from types import SimpleNamespace as NS
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
import pytest
from PySide6.QtCore import QPointF as Pt
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from gesture_control.annotation import SHAPES, Input, Options, Toggle, available, finger_gap
from gesture_control.gui import theme
from gesture_control.gui.ink import Drawing, Item
from gesture_control.gui.ink_toolbar import Tile
from gesture_control.gui.main_window import MainWindow
from gesture_control.gui.state import AppState, EngineController
from gesture_control.profile import CustomGesture, Profile, load_profile
from gesture_control.steps import Step, StepRunner


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def owner(app, tmp_path):
    state = AppState(tmp_path / "settings.json", tmp_path / "cal.json")
    c = EngineController(state)
    w = MainWindow(state, c)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    a = w.annotation
    a.toggle()
    app.processEvents()
    yield a
    c.status = c.STOPPED
    c.engine = None
    a.shutdown()
    w.poll.stop()
    w.deleteLater()
    app.processEvents()


def test_hold():
    g = Toggle()
    events = [i for i in range(55) if g.feed(True, i / 10, 1000)]
    assert events == [10]
    g.feed(None, 6, 1000)
    assert not any(g.feed(True, 6 + i / 10, 1000) for i in range(20))
    for i in range(4):
        g.feed(False, 8 + i / 10, 1000)
    assert any(g.feed(True, 9 + i / 10, 1000) for i in range(15))


def test_cooldown_and_lost_hold():
    g = Toggle()
    for i in range(6):
        fire = g.feed(True, 1 + i * 0.1, 500)
    assert fire
    for i in range(4):
        g.feed(False, 1.6 + i * 0.1, 500)
    assert not any(g.feed(True, 2 + i * 0.1, 500) for i in range(10))
    g.feed(None, 3, 500)
    assert not g.feed(True, 3.2, 500)


def test_existing_bindings_win():
    p = Profile()
    assert available(p, "rock")
    p.custom.append(CustomGesture("mine", "user", [], 0, pose_id="rock"))
    assert not available(p, "rock")
    p.wheel.enabled = True
    assert not available(p, p.wheel.pose)


def test_detector_exclusivity():
    e = NS(
        profile=Profile(),
        tools=Mock(active=False, sequence=NS(path=[])),
        toggle_pause=threading.Event(),
        mapper=Mock(paused=False, mode=NS(value="IDLE")),
        inhibit=False,
        sampler=None,
        ready="rock",
        router=NS(runner=NS(busy=False)),
    )
    r = NS(gesture=NS(value="NONE"), pinch_active=False, custom=None)
    hand = NS(image=np.ones((21, 3)))
    m = Input()
    for i in range(17):
        assert m.route(e, hand, r, 1 + i / 10)
    assert m.active and m.entered
    e.ready = None
    for i in range(10):
        assert m.route(e, hand, r, 3 + i / 10)
    e.ready = "rock"
    for i in range(15):
        assert m.route(e, hand, r, 4 + i / 10)
    assert not m.active and e.mapper.set_paused.call_count == 2
    e.ready = None
    for i in range(5):
        blocked = m.route(e, hand, r, 6 + i / 10)
    assert not blocked
    m.set(True)
    e.toggle_pause.set()
    m.route(e, hand, r, 7)
    assert not m.active and not m.sample


def test_step():
    ctl = Mock()
    runner = StepRunner(ctl, lambda k: False)
    step = Step("annotation", "toggle")
    assert runner.run([step, Step("wait", "50")])
    assert runner.run([step]) is None
    runner._worker.join(1)
    ctl.annotate.assert_called_once()


@pytest.mark.parametrize("tool", SHAPES)
def test_shapes(owner, tool):
    c = owner.canvas
    c.select(tool)
    c.begin(Pt(30, 30))
    c.move_tip(Pt(31, 31))
    c.end()
    assert not c.doc.items
    c.begin(Pt(30, 30))
    c.move_tip(Pt(100, 110))
    assert not c.doc.items
    c.end()
    assert len(c.doc.items) == 1 and not c.doc.items[0].regions[0].isEmpty()
    c.undo()
    assert not c.doc.items
    c.redo()
    assert len(c.doc.items) == 1


def stroke(c):
    c.begin(Pt(10, 200))
    for i in range(20, 171, 10):
        c.move_tip(Pt(i, 200))
    c.end()


@pytest.mark.parametrize("tool", ["Eraser", "Area eraser", "Object eraser"])
def test_erase(owner, tool):
    c = owner.canvas
    stroke(c)
    c.select(tool)
    c.begin(Pt(68, 163))
    c.move_tip(Pt(88, 237))
    c.end()
    assert c.doc.hit(Pt(78, 200)) is None
    assert bool(c.doc.items) == (tool != "Object eraser")
    if c.doc.items:
        assert c.doc.hit(Pt(32, 200)) == 0
    c.undo()
    assert c.doc.hit(Pt(78, 200)) == 0


def test_select_move_rotate_duplicate(owner):
    c = owner.canvas
    stroke(c)
    c.select("Select")
    c.begin(Pt(48, 200))
    c.move_tip(Pt(48, 240))
    c.end()
    assert c.doc.hit(Pt(48, 240)) == 0
    c.rotate(90)
    assert c.doc.items[0].bounds.height() > 150
    c.style("color", "#00ff00")
    c.style("width", 11)
    assert c.current()["width"] == 11
    c.duplicate()
    assert len(c.doc.items) == 2
    c.delete()
    assert len(c.doc.items) == 1
    c.clear()
    c.undo()
    assert len(c.doc.items) == 1


def test_session_and_png(owner, tmp_path):
    c = owner.canvas
    c.select("Highlighter")
    stroke(c)
    path = tmp_path / "editable.json"
    size = QSize(220, 300)
    c.doc.save(path, size)
    other = Drawing()
    other.load(path, size)
    assert c.doc.items == other.items and not other.dirty
    png = tmp_path / "output.png"
    assert other.render(size, 1.5).save(str(png))
    pix = QImage(str(png))
    assert pix.width() == 330 and 0 < pix.pixelColor(120, 300).alpha() < 120
    assert not pix.pixelColor(10, 10).alpha()
    path.write_text('{"version":23}')
    with pytest.raises(ValueError):
        other.load(path, size)
    assert other.items


def test_typography(app):
    obj = Item("Text", ((32, 72),), Options().brush("Text") | dict(bold=True, fill="#ffff00"), "Hello")
    assert obj.bounds.width() > 40 and not obj.regions[1].isEmpty()


def test_pointer_mode_and_toolbar(owner, app):
    c = owner.canvas
    b = c.bar
    c.select("Pointer")
    assert c.windowFlags() & Qt.WindowTransparentForInput
    assert not b.windowFlags() & Qt.WindowTransparentForInput
    c.select("Pen")
    assert not c.windowFlags() & Qt.WindowTransparentForInput
    b.popup("Shapes")
    app.processEvents()
    assert b.width() > 350 and b.height() > 70
    tile = next(x for x in b.findChildren(Tile) if x.name == "Circle" and x.isVisible())
    pos = c.mapFromGlobal(tile.mapToGlobal(tile.rect().center()))
    # Thumb pinches over the toolbar neither select tools nor draw.
    c.aim(Pt(pos), True, True, 1, None)
    assert c.tool == "Pen" and not c.drag
    for i, gap in enumerate((0.55, 0.55, 0.2, 0.2, 0.2)):
        c.aim(Pt(pos), False, False, 1.1 + i * 0.1, gap)
    c.aim(Pt(200, 230), False, False, 1.6, 0.55)
    assert c.tool == "Circle" and not c.doc.items
    b.dock("Bottom")
    b.fold()
    assert b.area.contains(b.geometry())
    b.fold()
    assert b.area.contains(b.geometry())


def test_session_policy_and_per_tool_settings(owner):
    c = owner.canvas
    c.style("color", "#ef0102")
    c.style("width", 12)
    stroke(c)
    c.select("Pencil")
    assert c.current()["width"] != 12
    owner.toggle()
    owner.toggle()
    assert len(owner.canvas.doc.items) == 1
    saved = load_profile(owner.state.path)[0].annotation
    assert saved.brush("Pen")["width"] == 12 and saved.brush("Pen")["color"] == "#ef0102"
    owner.cfg.close = "Clear"
    owner.toggle()
    owner.toggle()
    assert not owner.canvas.doc.items


def test_loss_and_pause(owner):
    c = owner.canvas
    owner.c.status = owner.c.RUNNING
    t = time.monotonic()
    for i, on in enumerate([False, True, True, True]):
        owner.input.sample = (t + i * 0.03, (0.5, 0.5), on, None)
        owner.tick()
    assert c.drag and abs(c.cursor_pos.x() - c.width() / 2) < 1
    owner.input.sample = None
    owner.tick()
    assert not c.drag and not c.doc.items
    for i in range(4):
        owner.input.sample = (t + 0.2 + i * 0.03, (0.9, 0.9), True, None)
        owner.tick()
    assert not c.drag
    owner.c.engine = NS(mapper=NS(paused=True))
    owner.tick()
    assert not owner.canvas and not owner.input.active


def test_theme(owner, app):
    c = owner.canvas
    before = c.current()
    for mode in ("dark", "light"):
        theme.apply_theme(mode, app=app)
        app.processEvents()
        assert c.bar.width() > 300 and c.current() == before
        assert not c.bar.grab().isNull()


def test_laser(owner):
    c = owner.canvas
    c.select("Laser")
    c.move_tip(Pt(55, 66))
    assert c.laser
    c.fade_out()
    assert not c.laser and not c.doc.items


def test_saved_binding_migration(tmp_path):
    from gesture_control.profile import save_profile

    p = Profile()
    p.custom.append(CustomGesture("mine", "User", [], 0, pose_id="rock"))
    p.annotation.hold = 1300
    p.annotation.shortcut = "<ctrl>+<shift>+a"
    path = tmp_path / "profile.json"
    save_profile(p, path)
    loaded = load_profile(path)[0]
    assert loaded.annotation.pose == "call" and loaded.custom == p.custom
    assert loaded.annotation.hold == 1300 and loaded.annotation.shortcut == p.annotation.shortcut


def test_normal_gesture_draw(owner):
    owner.c.status = owner.c.RUNNING
    t = time.monotonic()
    for i, pinch in enumerate([False, True, True, True, True, False]):
        owner.input.sample = (t + i * 0.04, (0.35 + i * 0.04, 0.55), pinch, None)
        owner.tick()
    assert len(owner.canvas.doc.items) == 1
    assert owner.canvas.doc.items[0].bounds.width() > 5
    assert not owner.canvas.drag


def test_drag_scale_and_partial_cut(owner):
    c = owner.canvas
    c.select("Rectangle")
    c.style("fill", "#3474ed")
    c.begin(Pt(30, 30))
    c.move_tip(Pt(180, 120))
    c.end()
    c.select("Select")
    c.begin(Pt(80, 60))
    c.end()
    corner = c.bounds().bottomRight()
    c.begin(corner)
    c.move_tip(corner + Pt(80, 50))
    c.end()
    assert c.doc.items[0].scale > 1
    c.rotate(30)
    c.select("Area eraser")
    c.begin(Pt(65, 45))
    c.move_tip(Pt(145, 105))
    c.end()
    assert c.doc.hit(Pt(100, 75)) is None
    c.undo()
    assert c.doc.hit(Pt(100, 75)) == 0


def test_toolbar_gap_tracks_two_extended_fingers_independently_of_thumb():
    hand = NS(image=np.zeros((21, 3)), aspect=2.0, score=0.96)
    p = hand.image
    p[0, 1] = 0.40
    p[5, 1] = p[9, 1] = 0.20
    p[12, 0] = 0.05
    assert finger_gap(hand) == pytest.approx(0.5)
    p[12, 0] = 0.02
    assert finger_gap(hand) == pytest.approx(0.2)
    p[4, 0] = 0.4
    assert finger_gap(hand) == pytest.approx(0.2)
    p[12, 1] = 0.3
    assert finger_gap(hand) is None


def test_toolbar_join_rearm_loss_and_target_lock(owner):
    b = owner.canvas.bar
    tile = next(x for x in b.findChildren(Tile) if x.name == "Laser" and x.isVisible())
    center = tile.mapToGlobal(tile.rect().center())
    shifted = center + Pt(45, 0).toPoint()
    clicks = []
    tile.clicked.disconnect()
    tile.clicked.connect(lambda: clicks.append(1))
    t = 1

    def feed(*gaps):
        nonlocal t
        for gap in gaps:
            t += 0.09
            b.point_tools(t, [None if gap is None else (center if gap >= 0.4 else shifted, gap)])

    feed(0.2, 0.2, 0.2, 0.5, 0.5, 0.2, None, 0.2, 0.2)
    assert not clicks
    feed(0.5, 0.5, 0.2, 0.2, 0.2, 0.2, 0.35, 0.2, 0.2)
    assert len(clicks) == 1
    feed(0.5, 0.5, 0.2, 0.2)
    assert len(clicks) == 2
