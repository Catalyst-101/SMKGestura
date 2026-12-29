"""Instrument and shared-input regression checks. No physical devices."""

import threading
import time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock

import numpy as np
import pytest

from config import AppConfig
from gesture_control.assist import Assist
from gesture_control.capture import Frame
from gesture_control.detection import physical_hand
from gesture_control.engine import GestureEngine
from gesture_control.gaze import GRID, Gaze, fit, settings
from gesture_control.gui.spatial import project_scene
from gesture_control.motion import Air, Features
from gesture_control.os_control import DryRunController
from gesture_control.phone import Phone
from gesture_control.profile import Profile, load_profile, save_profile
from gesture_control.recognizer import Gesture
from gesture_control.string_audio import Mixer
from gesture_control.strings import MIN_LENGTH, SCALE, Instrument, length, pitch


def hand(x, y=0.5, opened=False):
    p = np.zeros((21, 3))
    p[:, :2] = x, y
    p[4, 0] += 0.13 if opened else 0.01
    p[0, 1] += 0.2
    return NS(image=p, world=p, aspect=1.0, score=0.93)


def make(b, y=0.5):
    b.preview((0.2, y), (0.8, y), 1)
    assert b.commit()


def test_two_hand_hold_release_and_loss():
    b = Instrument(None)
    pair = hand(0.2), hand(0.8)
    b.frame(1, pair)
    assert b.draft is None
    b.frame(1.12, pair)
    assert b.draft.start == pytest.approx((0.205, 0.5))
    b.frame(1.16, (pair[0], None))
    assert not b.draft and not b.strings
    opened = hand(0.3, opened=True), hand(0.7, opened=True)
    b.frame(1.25, opened)
    b.frame(1.32, opened)
    b.frame(1.35, pair)
    b.frame(1.47, pair)
    b.frame(1.52, (pair[0], hand(0.9)))
    assert b.draft.end == pytest.approx((0.905, 0.5))
    for i in range(9):
        b.frame(1.56 + i * 0.04, (opened[0], pair[1]))
    assert len(b.strings) == 1 and b.strings[0].end == pytest.approx((0.905, 0.5))
    b.frame(2, pair)
    b.frame(2.15, pair)
    assert not b.draft


def test_scale_length_limit_and_history():
    assert [pitch(v) for v in np.linspace(0.89, MIN_LENGTH, 24)] == list(range(24))
    assert len(set(SCALE)) == 24 and SCALE[10][1] == pytest.approx(261.626, abs=0.01)
    assert all(a[1] < b[1] for a, b in zip(SCALE, SCALE[1:]))
    assert length((0, 0), (0.5, 0), 2) == length((0, 0), (0, 1), 2)
    b = Instrument(None)
    b.preview((0, 0), (0.01, 0.01), 0)
    assert not b.commit()
    for i in range(24):
        make(b, i / 24)
    b.preview((0.1, 0.3), (0.9, 0.4), 1)
    assert not b.commit()
    b.erase((0.35, 0.5))
    assert len(b.strings) == 23 and all(s.uid != 12 for s in b.strings)
    b.history()
    assert len(b.strings) == 24
    b.history(True)
    assert len(b.strings) == 23
    b.change([])
    b.history()
    assert len(b.strings) == 23


@pytest.mark.parametrize("x,count", [(0.5, 2), (0.09, 0), (0.91, 0)])
def test_swept_hits_not_infinite_line(x, count):
    calls = Mock()
    b = Instrument(calls)
    make(b, 0.4)
    make(b, 0.6)
    for i, y in enumerate([0.2, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8]):
        b.finger((0, 8), (x, y), 1 + i * 0.03)
    assert calls.call_count == count
    if count:
        s = b.strings[0]
        assert s.vibration(1.03, 0.5) > 0.9
        assert s.vibration(1.03, 0) == s.vibration(1.03, 1) == s.vibration(3, 0.5) == 0


def test_no_retrigger_in_deadband_or_after_loss():
    hit = Mock()
    b = Instrument(hit)
    make(b)
    b.mode = "Play"
    for i, y in enumerate([0.47, 0.5, 0.505, 0.496, 0.505, 0.496, 0.505, None, 0.3]):
        b.frame(1 + i * 0.052, (hand(0.4, y) if y else None, None))
    assert hit.call_count == 1
    soft = hit.call_args.args[2]
    b.frame(1.47, (hand(0.4, 0.7), None))
    assert hit.call_count == 2 and hit.call_args.args[2] > soft


def test_synthesis_polyphony_limit_decay_and_mute():
    m = Mixer()
    for i, (_, hz) in enumerate(SCALE):
        m.play(i, hz, 1)
    out = m.render(2048)
    assert len(m.active) == 24 and out.dtype == np.float32
    assert np.isfinite(out).all() and 0 < np.max(np.abs(out)) <= 1
    m.mute = True
    m.render(256)
    assert not m.render(256).any() and not m.active
    m.mute = False
    m.play(0, 220, 0.7)
    first = m.render(4800)
    for _ in range(35):
        last = m.render(4800)
    assert first.std() > last.std() and not m.active


def test_excitation_brightness_tuning_and_damping():
    def audio(speed, damping=0.4):
        m = Mixer()
        m.rng = np.random.default_rng(20)
        m.damping = damping
        m.play(0, 220, speed)
        return m.render(24000)

    a, b = audio(0.15), audio(1)
    assert a.std() < b.std()
    assert np.diff(a).std() / a.std() < np.diff(b).std() / b.std()
    assert audio(1, 0.05)[-3000:].std() > audio(1, 0.9)[-3000:].std()
    period = max(range(205, 230), key=lambda lag: np.dot(b[:-lag], b[lag:]))
    assert abs(48000 / period - 220) < 1


@pytest.mark.parametrize("mirror", [True, False])
def test_camera_swap_per_lens_and_webcam(mirror, tmp_path):
    profile = Profile()
    f = profile.features
    assert not f.swap_for(0)
    f.source = "Phone Camera"
    f.camera_swaps["phone:rear"] = False
    save_profile(profile, tmp_path / "config.json")
    f = load_profile(tmp_path / "config.json")[0].features
    for label in ("Right", "Left"):
        flipped = "Left" if label == "Right" else "Right"
        assert physical_hand(label if mirror else flipped, mirror, f.swap_for(0, "front")) == label
        assert physical_hand(flipped if mirror else label, mirror, f.swap_for(0, "rear")) == label
    f.source = "External Webcam"
    assert not f.swap_for(1)


def test_phone_lifecycle():
    p = Phone()
    p.thread = NS(is_alive=lambda: True)
    f = Features(rotation=90, mirror=False)
    cfg = AppConfig().capture
    cfg.processing_scale = 1.0
    s = p.source(cfg, f)
    p.received = time.monotonic()
    s.start().stop()
    assert p.live() and not p.stop.is_set() and s is p.source(cfg, f)
    p.received -= 1
    assert s.read(0) is None
    p.control("rear")
    p.received = time.monotonic()
    p.frame = (np.zeros((12, 20, 3), np.uint8), p.received)
    assert s.read(0).bgr.shape == (20, 12, 3)
    p.notify = Mock(return_value=True)
    p.stop_camera()
    p.control("stopped")
    assert not p.live() and p.active and not p.stop.is_set()
    p.control("front")
    assert not p.paused and not p.live()
    p.close()
    assert p.stop.is_set()


def test_render_two_recorded_skeletons():
    with np.load(Path(__file__).parent / "fixtures/real_hand_landmarks.npz") as data:
        key = next(k for k in data.files if "|assets_thumb_up|raw|0|" in k and k.endswith("|world"))
        world = data[key]
    pair = {i: NS(world=world, image=world + [x, 0.4, 0], aspect=1.6) for i, x in enumerate((0.25, 0.75))}

    def project(h, angle=0, zoom=1, perspective=False):
        return project_scene(h, (0, angle, 0), (800, 500), zoom, perspective)

    scene = project(pair)
    assert scene[0].shape == (21, 3) and scene[0][:, 0].mean() < scene[1][:, 0].mean()
    assert np.allclose(scene[1], project({1: pair[1]})[1])
    for role in pair:
        assert not np.allclose(scene[role], project(pair, 40)[role])
        assert not np.allclose(scene[role], project(pair, perspective=True)[role])
        assert np.ptp(project(pair, zoom=2)[role][:, 0]) == pytest.approx(2 * np.ptp(scene[role][:, 0]))


def test_engine_instrument_ownership_pause_and_cleanup(monkeypatch):
    e = GestureEngine(AppConfig(), DryRunController(), Profile())
    e.instrument = True
    e.cfg.detection.detect_every_n = 1
    detector = Mock(secondary=hand(0.8), history={})
    detector.detect.return_value = hand(0.2)
    monkeypatch.setattr("gesture_control.engine.HandDetector", lambda *_: detector)
    stop = threading.Event()
    seen = []
    frame = np.zeros((32, 44, 3), np.uint8)

    def read(timeout):
        seen.append(e.instrument_frame)
        if len(seen) == 2:
            e.toggle_pause.set()
        if len(seen) == 3:
            stop.set()
        return Frame(frame, frame, time.monotonic())

    camera = Mock(read=read)
    camera.start.return_value = camera
    monkeypatch.setattr("gesture_control.engine.CameraStream", lambda *_: camera)
    e.mapper.update = Mock()
    e.controls.route = Mock()
    e.tools.update = Mock()
    e.run(stop)
    assert e.cfg.detection.num_hands == 2 and seen[1][1:3] == (detector.detect.return_value, detector.secondary)
    assert seen[2] is None and e.instrument_frame is None
    for method in (e.mapper.update, e.controls.route, e.tools.update):
        method.assert_not_called()
    camera.stop.assert_called_once()
    detector.close.assert_called_once()


def test_air_rejects_discontinuous_stroke():
    air = Air()
    calls = Mock()
    f = Features()
    for t, pose, x in [
        (1, Gesture.OPEN_PALM, 0.1),
        (1.6, Gesture.OPEN_PALM, 0.1),
        (1.65, Gesture.POINTER, 0.4),
        (1.7, Gesture.POINTER, 0.402),
        (1.75, Gesture.POINTER, 0.5),
        (1.8, None, 0),
        (1.86, Gesture.POINTER, 0.7),
    ]:
        air.feed(NS(gesture=pose, index_tip=(x, 0.3)) if pose else None, 1, t, f, pose == Gesture.OPEN_PALM, calls)
        if t == 1.7:
            assert air.state == "Ready" and len(air.path) == 1
    assert air.state == "Cancelled" and len(air.view[0]) == 2
    calls.assert_not_called()


def test_fixation_suppresses_noise_then_moves_and_selects_profile():
    screen = (0, 0, 1920, 1080, "fixture", 1.0)

    def data(x, y):
        return ((x - 0.5) * 0.23, (y - 0.5) * 0.14, 0.0, 0.32, 0.22, 0.22)

    key = [*screen, "Phone Camera", 0, False, 90, 480, 640, "front"]
    c = fit([data(*p) for p in GRID], key)
    g = Gaze(dict(maps=[c], fixation=True), screen)
    rng = np.random.default_rng(6)
    points = []
    for i in range(40):
        g.observe(data(*rng.normal(0.5, 0.004, 2)), 1 + i * 0.03, key)
        points.append(g.sample.pos)
    assert g.locked and np.std(points[10:], axis=0).max() < 1
    g.observe(data(0.85, 0.4), 2.21, key)
    assert g.sample.pos is None
    g.observe(data(0.85, 0.4), 2.25, key)
    assert g.sample.pos[0] > 1450
    g.observe(None, 2.28, key)
    assert not g.locked and g.stable() is None
    g.observe(data(0.85, 0.4), 2.32, key[:-1] + ["rear"])
    assert g.sample.pos is None


def test_assist_requires_consistent_unambiguous_target():
    a = Assist()
    o = settings({})
    p = np.array([100.0, 100.0])
    left = (70, 88, 98, 112, 84, 100)
    right = (102, 88, 130, 112, 116, 100)
    assert a.gaze_targets(p, 1, o, [left, right])[1] and a.target is None
    assert a.gaze_targets(p, 1.1, o, [left])[1]
    q, wait = a.gaze_targets(p, 1.4, o, [left])
    assert not wait and a.target == left and 84 <= q[0] < 100
    a.gaze_targets(p, 1.5, o, [])
    assert a.target is None


def test_strings_overlay_navigation_mouse_hand_controls_and_stop(tmp_path, monkeypatch):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from gesture_control.gui.main_window import MainWindow
    from gesture_control.gui.state import AppState, EngineController

    app = QApplication.instance() or QApplication([])
    state = AppState(tmp_path / "settings.json", tmp_path / "calibration.json")
    controller = EngineController(state)
    w = MainWindow(state, controller)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1240, 820)
    w.show()
    app.processEvents()
    page = w.strings
    monkeypatch.setattr(page.audio, "start", Mock())
    p = controller.phone
    p.thread = NS(is_alive=lambda: True)
    p.received = time.monotonic()
    e = controller.engine = GestureEngine(AppConfig(), DryRunController(), state.profile)
    controller.status = controller.RUNNING
    assert "Air Strings" not in w.nav_buttons
    monkeypatch.setattr(page, "listen", Mock())
    monkeypatch.setattr(w.annotation, "notify", Mock())
    page.btn.click()
    app.processEvents()
    assert controller.strings_active and e.instrument and page.stage.isVisible()
    canvas = page.stage
    bar = canvas.bar
    assert canvas.isWindow() and canvas.geometry() == canvas.screen().geometry()
    assert canvas.testAttribute(Qt.WA_TranslucentBackground)
    assert canvas.windowFlags() & Qt.WindowStaysOnTopHint and canvas.windowFlags() & Qt.FramelessWindowHint
    assert abs(bar.geometry().center().x() - canvas.screen().availableGeometry().center().x()) <= 1
    assert not hasattr(canvas, "frame")
    assert canvas.grab().toImage().pixelColor(1, 1).alpha() <= 1
    w.annotation.toggle()
    assert w.annotation.canvas is None and not controller.ink.active
    y = canvas.height() // 2
    QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(canvas.width() // 3, y))
    QTest.mouseRelease(canvas, Qt.LeftButton, pos=QPoint(2 * canvas.width() // 3, y))
    assert len(page.body.strings) == 1

    def toolbar_press(target):
        pt = canvas.mapFromGlobal(target.mapToGlobal(target.rect().center()))
        x = (pt.x() / (canvas.width() - 1) - 0.5) / page.body.reach + 0.5
        y = (pt.y() / (canvas.height() - 1) - 0.5) / page.body.reach + 0.5
        for i, gap in enumerate((0.55, 0.55, 0.2, 0.2, 0.2, 0.2, 0.55, 0.55)):
            h = hand(x, y, opened=True)
            h.image[5, 1] = h.image[9, 1] = y + 0.10
            h.image[12, 0] = x + 0.1 * gap
            page.toolbar_input(10 + i * 0.10, (h, None))
        page.toolbar_input(10.8, (hand(0.6, 0.6, True), None))

    # A held pinch moving over Clear must not press the button.
    pt = canvas.mapFromGlobal(bar.clear.mapToGlobal(bar.clear.rect().center()))
    x = (pt.x() / (canvas.width() - 1) - 0.5) / page.body.reach + 0.5
    y_hit = (pt.y() / (canvas.height() - 1) - 0.5) / page.body.reach + 0.5
    for i, sample in enumerate([hand(0.5, opened=True)] * 2 + [hand(0.5)] * 2 + [hand(x, y_hit)] * 2):
        assert not page.toolbar_input(1 + i * 0.13, (sample, None))
    assert page.body.strings
    toolbar_press(bar.tools["Play"])
    assert page.body.mode == "Play" and len(page.body.strings) == 1
    page.stage.bones = True
    for val in [0.3, 0.7]:
        e.instrument_frame = (time.monotonic(), hand(0.5, val), hand(0.1))
        page.tick()
    assert page.audio.events
    assert not canvas.grab().isNull()
    toolbar_press(bar.mute)
    assert page.audio.mute
    toolbar_press(bar.volume)
    assert 0.47 < page.audio.volume < 0.53
    bar.tools["Erase"].click()
    QTest.mouseClick(canvas, Qt.LeftButton, pos=QPoint(canvas.width() // 2, y))
    assert not page.body.strings
    page.tick()
    bar.undo.click()
    assert page.body.strings
    bar.redo.click()
    assert not page.body.strings
    bar.undo.click()
    bar.clear.click()
    assert not page.body.strings
    bar.undo.click()
    assert page.body.strings
    w.nav_buttons["Workspace"].click()
    assert page.stage and e.instrument
    page.escaped.emit()
    app.processEvents()
    assert page.stage is None and not e.instrument and not controller.strings_active
    assert not page.audio.events and page.audio.done.is_set()
    assert controller.engine is e and controller.is_active and not controller._stop.is_set()
    controller.ink.set(True)
    page.toggle()
    assert not page.stage
    controller.ink.set(False)
    page.toggle()
    assert page.body.strings
    page.stage.bar.exit.click()
    assert page.stage is None

    # A worker-initiated session must also work while the app is hidden.
    w.hide()
    e.instrument = True
    w.sync_tools()
    assert page.stage.isVisible()
    page.stage.bar.clear.click()
    page.stage.bar.tools["Create"].click()
    now = time.monotonic()

    def sample(dt, x, opened):
        t = now + dt
        e.instrument_frame = (t, hand(x, 0.6, opened), hand(1 - x, 0.6, opened))
        clock.setattr(time, "monotonic", lambda: t)
        page.tick()

    with monkeypatch.context() as clock:
        for i, (x, opened) in enumerate(
            ((0.4, True), (0.4, False), (0.35, False), (0.25, False), (0.25, True), (0.25, True))
        ):
            sample(i * 0.12, x, opened)
    assert len(page.body.strings) == 1
    assert page.body.strings[0].start[0] < 0.25
    e.instrument = False
    page.tick()
    assert not page.stage and not controller.strings_active
    controller.engine = None
    controller.status = controller.STOPPED
    w.settings.gaze_enabled.click()
    for name in ("Eye Gaze", "Practice", "Air Commands", "Two-Hand Mode", "Settings", "Workspace"):
        w.nav_buttons[name].click()
        app.processEvents()
        assert not p.stop.is_set() and p is controller.phone
    p.thread = None
    w.hide()
    w.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("start,end", [((0.5, 0.1), (0.5, 0.9)), ((0.1, 0.1), (0.9, 0.9)), ((0.9, 0.1), (0.1, 0.9))])
def test_vertical_diagonal_and_independent_fingertips(start, end):
    hit = Mock()
    b = Instrument(hit)
    b.preview(start, end, 0)
    b.commit()
    b.mode = "Play"
    b.multi = True
    for t, x in [(1, 0.3), (1.06, 0.7)]:
        a = hand(0.3)
        a.image[12, 0] = x
        b.frame(t, (a, None))
    assert hit.call_count == 1 and b.strings[0].contact == pytest.approx(0.5)


def test_persistent_output_single_worker_and_shutdown(monkeypatch):
    import sys

    from gesture_control.string_audio import Output

    seen = threading.Event()
    stream = Mock()

    def consume(samples):
        assert samples.shape == (256,) and samples.dtype == np.float32
        if samples.any():
            seen.set()
        time.sleep(0.001)
        return False

    stream.write = consume
    from contextlib import nullcontext

    fake = NS(
        query_devices=lambda kind: {"default_samplerate": 48000}, OutputStream=Mock(return_value=nullcontext(stream))
    )
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    output = Output()
    output.start()
    output.play(1, 220, 0.4)
    output.start()
    output.play(2, 440, 0.8)
    assert seen.wait(2)
    output.stop()
    output.thread.join(2)
    assert output.status == "Audio off" and not output.active and not output.thread.is_alive()
    fake.OutputStream.assert_called_once()


def test_receiver_survives_brief_timeout():
    import asyncio

    p = Phone()
    p.received = time.monotonic()
    frame = NS(to_ndarray=lambda **kw: np.zeros((8, 10, 3), np.uint8), width=10, height=8)
    calls = []

    async def recv():
        calls.append(p.status)
        if len(calls) == 1:
            raise asyncio.TimeoutError
        if len(calls) == 3:
            p.stop.set()
        return frame

    asyncio.run(p.receive(NS(recv=recv)))
    assert "Reconnecting" in calls[1] and "Streaming" in calls[2]


@pytest.mark.parametrize("change", [False, True])
def test_smart_blink_revalidates_before_confirmation(monkeypatch, change):
    screen = (0, 0, 1920, 1080, "monitor", 1.0)
    key = list(screen) + ["camera", 0, True, 0, 480, 640]

    def sample(x=0.5, y=0.5, lid=0.22):
        return ((x - 0.5) * 0.23, (y - 0.5) * 0.14, 0.0, 0.32, lid, lid)

    c = fit([sample(*p) for p in GRID], key)
    from gesture_control.gaze import MODES

    g = Gaze(dict(calibration=c, mode=MODES[1], smart=True, blink=True), screen)
    e = GestureEngine(AppConfig(), DryRunController(), Profile())
    monkeypatch.setattr(e.router, "scope_block", lambda: None)
    monkeypatch.setattr(e.router.watcher, "current", lambda: None)
    monkeypatch.setattr("gesture_control.gaze.foreground_window", lambda: 1)
    a = e.controls.assist
    items = [(975, 520, 1025, 570, 981, 535)]
    monkeypatch.setattr(a, "gaze", lambda p, t, o, error: a.gaze_targets(p, t, o, items, error))
    for i in range(36):
        if i == 20 and change:
            items.clear()
        g.observe(sample(lid=0.02 if 10 <= i < 24 else 0.22), 1 + i * 0.05, key)
        g.drive(e)
    if change:
        assert not g.events
    else:
        assert len(g.events) == 1 and g.events[0][1] == (981, 535)


def test_overlay_eraser_requires_new_pinch():
    b = Instrument(None)
    make(b, 0.5)
    make(b, 0.51)
    b.mode = "Erase"
    for t in [1, 1.06]:
        b.frame(t, (hand(0.5), None))
        assert len(b.strings) == 2
    for t in [1.12, 1.3, 1.45, 1.6]:
        b.frame(t, (hand(0.5), None))
        assert len(b.strings) == 1
    for t in [1.7, 1.8]:
        b.frame(t, (hand(0.5, opened=True), None))
    for t in [1.9, 2.02]:
        b.frame(t, (hand(0.5), None))
    assert not b.strings


@pytest.mark.parametrize("custom", [True, False])
def test_overlay_hold_release_cooldown_and_scope(custom, tmp_path):
    from gesture_control.annotation import Input
    from gesture_control.profile import CustomGesture
    from gesture_control.steps import Step

    profile = Profile()
    profile.custom.append(
        CustomGesture("custom:recording", "My pose", [0.5] * 20, 0.1, steps=[Step("system", "play_pause")])
    )
    key = profile.strings.gesture = "custom:recording" if custom else "call"
    profile.strings.hold = 500
    save_profile(profile, tmp_path / "profile.json")
    profile, warning = load_profile(tmp_path / "profile.json")
    assert not warning and profile.strings.binding(profile) == key and profile.strings.hold == 500
    e = GestureEngine(AppConfig(), DryRunController(), profile)
    e.ink = Input()
    e.router.scope_block = lambda: None

    def feed(t, on=True):
        e.ready = key if on and not custom else None
        return e._strings_toggle(None if on is None else hand(0.5), NS(custom=key if on and custom else None), t)

    for t in [1, 1.2, 1.35]:
        assert feed(t) and not e.instrument
    feed(1.4, None)
    for t in [1.5, 1.7, 1.9, 2.01]:
        feed(t)
    assert e.instrument
    for t in [2.1, 2.2, 2.3, 2.4]:
        feed(t, False)
    for t in [2.5, 2.7, 2.9, 3.1]:
        feed(t)
    assert e.instrument
    for t in [3.3, 3.5, 3.7, 3.9]:
        feed(t)
    assert not e.instrument
    for i in range(40):
        assert feed(4 + i * 0.1)
    assert not e.instrument
    for i in range(4):
        feed(8 + i * 0.1, False)
    e.ink.set(True)
    for i in range(10):
        assert not feed(9 + i * 0.1)
    assert not e.instrument
    e.ink.set(False)
    e.router.scope_block = lambda: "blocked"
    for i in range(10):
        feed(11 + i * 0.1)
    assert not e.instrument and profile.custom[0].steps[0].value == "play_pause"
    if custom:
        profile.custom[0].enabled = False
    else:
        profile.annotation.pose = key
    assert not profile.strings.binding(profile)


@pytest.mark.parametrize("manual_close", [True, False])
def test_custom_pose_toggles_in_one_camera_session(monkeypatch, manual_close):
    from gesture_control.annotation import Input
    from gesture_control.profile import CustomGesture
    from gesture_control.steps import Step

    profile = Profile()
    key = profile.strings.gesture = "custom:instrument"
    profile.strings.hold = 500
    profile.custom.append(CustomGesture(key, "My sign", [], 0.1, steps=[Step("system", "play_pause")], pose_id="call"))
    e = GestureEngine(AppConfig(), DryRunController(), profile)
    e.ink = Input()
    e.screen = (0, 0, 1280, 720, "test", 1.0)
    e.cfg.detection.detect_every_n = 1
    e.router.scope_block = lambda: None
    e.router.fire = Mock()
    e.controls.route = Mock(return_value=False)
    e.controls.report = Mock()
    e.tools.update = Mock(return_value=True)
    e.mapper.update = Mock()
    sample = hand(0.2)
    sample.raw_image = sample.image
    detector = Mock(secondary=None, history={})
    detector.detect.return_value = sample
    monkeypatch.setattr("gesture_control.engine.HandDetector", lambda *_: detector)
    e.recognizer.recognize = lambda *_: NS(gesture=Gesture.NONE, custom=None, pinch_active=False)
    monkeypatch.setattr("gesture_control.engine.pose_features", lambda *_: np.zeros(10))
    seen = []
    monkeypatch.setattr(
        "gesture_control.engine.ready_pose_of", lambda *_: "call" if len(seen) <= 8 or 16 <= len(seen) < 32 else None
    )
    stop = threading.Event()
    pixels = np.zeros((32, 44, 3), np.uint8)

    def read(timeout):
        seen.append((e.instrument, e.instrument_frame is not None))
        if len(seen) == 21 and manual_close:
            e.instrument = False
        if len(seen) == 40:
            stop.set()
        return Frame(pixels, pixels, len(seen) * 0.1)

    camera = Mock(read=read)
    camera.start.return_value = camera
    monkeypatch.setattr("gesture_control.engine.CameraStream", lambda *_: camera)
    e.run(stop)
    assert not any(active for active, _ in seen[:5])
    assert seen[8][0] and seen[14] == (True, True)
    assert not any(active for active, _ in seen[24:])
    # Only neutral frames after exit can reach desktop input again.
    assert e.controls.route.called and all(c.args[2] >= 3.5 for c in e.controls.route.call_args_list)
    assert e.tools.update.called and all(c.args[2] >= 3.5 for c in e.tools.update.call_args_list)
    e.router.fire.assert_not_called()
    e.mapper.update.assert_not_called()
    camera.start.assert_called_once()
    camera.stop.assert_called_once()
