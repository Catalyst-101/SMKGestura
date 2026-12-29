"""The processing loop, shared by the desktop app and the command line."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from config import AppConfig
from gesture_control.actions import ActionMapper, MapperStatus, Mode, screen_fraction
from gesture_control.capture import CameraStream
from gesture_control.custom_gestures import CustomMatcher, pose_features, ready_pose_of
from gesture_control.detection import HandData, HandDetector
from gesture_control.overlay import HudStats, Overlay
from gesture_control.profile import BUILTINS, POSE_BUILTINS, Profile
from gesture_control.recognizer import Gesture, GestureReading, GestureRecognizer
from gesture_control.router import ProfileRouter

from .interaction import Interaction

log = logging.getLogger(__name__)


@dataclass
class EngineStats:
    fps: float
    inference_ms: float
    tracking: bool
    status: MapperStatus
    # The cursor, or where your fingertip would put it, as a fraction of the screen.
    screen_position: tuple[float, float] | None = None


@dataclass
class RunSummary:
    frames: int
    hand_frames: int
    fps: float
    inference_p50_ms: float
    inference_p95_ms: float


class Sampler:
    """Collects pose data for recording custom gestures and calibrating."""

    def __init__(self) -> None:
        self.features: list[np.ndarray] = []
        self.labels: list[Gesture] = []
        self.pinch_ratios: list[float] = []
        self.landmarks: list[np.ndarray] = []  # For drawing your recorded hand.
        self.ready_poses: list[str | None] = []


class GestureEngine:
    def __init__(self, cfg: AppConfig, os_ctl, profile: Profile, debug: bool = False) -> None:
        self.cfg = cfg
        self.os = os_ctl
        self.profile = profile
        self.router = ProfileRouter(profile, os_ctl)
        self.tools = Interaction(self.router)
        self.ink = None
        self.inhibit = False
        self.latest = None
        self.ready = None
        self.mapper = ActionMapper(cfg, os_ctl, self.router)
        from .controls import Controls

        self.controls = Controls(self)
        self.source = None
        self.screen = None
        self.gaze = None
        self.scene = None
        from .annotation import Toggle

        self.strings_gate = Toggle()
        self.strings_binding = ""
        self.instrument = False
        self.instrument_frame = None
        self.hand_ms = self.face_ms = None
        self.lens = "unknown"
        self.rates = ""
        self.evaluation = ""
        self.selection = None
        self.recognizer = GestureRecognizer(cfg.recognizer)
        self.overlay = Overlay(cfg.ui, cfg.pointer, debug=debug)
        self.matcher = CustomMatcher([])
        self.preview_enabled = True
        self.compact_preview = False
        self.toggle_pause = threading.Event()
        self.sampler: Sampler | None = None
        self._pending_profile: Profile | None = None
        self._paused_for_sampling = False
        self._paused_before_sampling = False
        self._apply_profile(profile)

    def set_profile(self, profile: Profile) -> None:
        """Safe from any thread: the swap happens between frames. Pass a private copy."""
        self._pending_profile = profile

    def _apply_profile(self, profile: Profile) -> None:
        if (self.profile.features.dominant, self.profile.features.swap_hands) != (
            profile.features.dominant,
            profile.features.swap_hands,
        ):
            self.mapper.set_paused(self.mapper.paused, time.monotonic())
            self.recognizer.reset()
        self.controls.reset()
        self.profile = profile
        self.router.profile = profile
        binding = profile.strings.binding(profile)
        if binding != self.strings_binding:
            self.strings_gate.start = None
            self.strings_gate.locked = False
            self.strings_binding = binding
        self.cfg.stability.hold_frames = profile.hold_frames()
        self.cfg.swipe.min_distance = profile.general.swipe_distance
        active = [g for g in profile.custom if g.enabled]
        # Gestures using a ready-made pose are looked up by id; recorded ones need the matcher.
        self.ready_gestures = {g.pose_id: g.id for g in active if g.pose_id}
        self.builtin_poses = {pose: key for key, pose in POSE_BUILTINS.items() if profile.bindings[key].enabled}
        self.matcher = CustomMatcher([(g.id, g.template, g.threshold) for g in active if not g.pose_id])
        self.overlay.custom_names = {key: BUILTINS[key].name for key in POSE_BUILTINS}
        self.overlay.custom_names.update({g.id: g.name for g in profile.custom})

    def _handle_sampling(self, t: float) -> None:
        # While sampling, nothing fires: a recorded pose must not trigger actions.
        sampling = self.inhibit or self.sampler is not None
        if sampling != self._paused_for_sampling:
            self._paused_for_sampling = sampling
            if sampling:
                self.tools.stop(t)
                self._paused_before_sampling = self.mapper.paused
                self.mapper.set_paused(True, t)
            else:
                self.mapper.set_paused(self._paused_before_sampling, t)

    def _recognize(self, hand: HandData) -> GestureReading:
        self.ready = None
        reading = self.recognizer.recognize(hand.world, hand.raw_image, hand.aspect)
        sampler = self.sampler
        in_idle = self.mapper.mode is Mode.IDLE
        if (self.ink or self.profile.features.dual) and not in_idle:
            self.ready = ready_pose_of(
                reading, hand.world, hand.raw_image, hand.aspect, self.cfg.recognizer.fist_thumb_max_ratio
            )
        if sampler is None and not in_idle:
            # A reserved custom pose must also work while the air mouse owns input.
            if self.strings_binding and self.ink:
                custom = self.ready_gestures.get(self.ready) or self.matcher.match(
                    pose_features(reading, hand.world, hand.raw_image, hand.aspect)
                )
                if custom == self.strings_binding:
                    reading.custom = custom
            return reading
        # Custom gestures may only claim a pose that no enabled built-in gesture is using.
        label_free = reading.gesture is Gesture.NONE or not self.profile.builtin_enabled(reading.gesture.value)
        if sampler is not None or label_free:
            features = pose_features(reading, hand.world, hand.raw_image, hand.aspect)
            ready = ready_pose_of(
                reading, hand.world, hand.raw_image, hand.aspect, self.cfg.recognizer.fist_thumb_max_ratio
            )
            self.ready = ready
            if sampler is not None:
                sampler.features.append(features)
                sampler.labels.append(reading.gesture)
                sampler.pinch_ratios.append(reading.pinch_ratio)
                sampler.landmarks.append(hand.raw_image[:, :2] * (hand.aspect, 1.0))
                sampler.ready_poses.append(ready)
            elif label_free:
                # Your own gestures come first, in case one recorded earlier looks like a built-in pose.
                reading.custom = (
                    self.ready_gestures.get(ready) or self.matcher.match(features) or self.builtin_poses.get(ready)
                )
        return reading

    def _strings_toggle(self, hand, reading, t):
        """Reserve the assigned pose, including the exit hold and its release."""
        key = self.strings_binding
        if not key or not self.ink or self.ink.active or (self.ink.blocked and not self.instrument):
            self.strings_gate.start = None
            return False
        match = None if hand is None else (reading.custom or self.ready) == key
        if self.strings_gate.feed(match, t, self.profile.strings.hold):
            if self.instrument or not self.router.scope_block():
                self.instrument = not self.instrument
                self.instrument_frame = None
                self.tools.stop(t)
                self.controls.reset()
                if self.gaze:
                    self.gaze.reset()
        if match or self.strings_gate.locked:
            self.mapper.set_paused(self.mapper.paused, t)
            self.latest = None
            self.instrument_frame = None
            return True
        return False

    def _screen_position(self, reading: GestureReading | None, status: MapperStatus) -> tuple[float, float] | None:
        # The real cursor comes first: it stays put during a click, even though the fingertip moves.
        if status.cursor is not None:
            return status.cursor
        if reading is None:
            return None
        x, y = screen_fraction(self.cfg.pointer.active_region, reading.index_tip)
        return float(x), float(y)

    def run(
        self,
        stop: threading.Event,
        on_frame: Callable[[np.ndarray, EngineStats], None] | None = None,
        on_started: Callable[[], None] | None = None,
    ) -> RunSummary:
        """Runs until stop is set. on_frame gets the annotated picture, or None without preview."""
        if self.profile.features.dual or self.screen or self.instrument:
            self.cfg.detection.num_hands = 2
        playing = False
        source_id = None
        from .gaze import MODES, Face, Gaze, context, features

        if self.screen and self.profile.general.gaze_enabled and self.profile.gaze.get("mode") in MODES[1:]:
            self.gaze = Gaze(self.profile.gaze, self.screen)
        g = self.gaze
        face = None
        detector = None if g and g.eye else HandDetector(self.cfg.detection, self.cfg.filters)
        ticks = deque(maxlen=45)
        if hasattr(detector, "mirror"):
            detector.mirror = self.source.f.mirror if self.source else self.cfg.capture.mirror
        camera: CameraStream | None = None
        frame_times: deque[float] = deque(maxlen=60)
        inference_ms: deque[float] = deque(maxlen=600)
        hand: HandData | None = None
        reading: GestureReading | None = None
        status = MapperStatus(Mode.IDLE, Gesture.NONE, 0.0)
        frames = hand_frames = 0
        last_hand_at = float("-inf")
        filters_cleared = True
        fps = 0.0
        try:
            if self.profile.features.source == "Phone Camera" and not self.source:
                raise RuntimeError("Connect a phone in Settings first.")
            if g:
                face = Face()
            camera = (self.source or CameraStream(self.cfg.capture)).start()
            if on_started is not None:
                on_started()
            while not stop.is_set():
                frame = camera.read(timeout=0.25)
                now = time.monotonic()
                if stop.is_set():
                    break
                # Swap profiles here, between frames, so one frame never sees two sets of settings.
                if self._pending_profile is not None:
                    pending, self._pending_profile = self._pending_profile, None
                    if self.tools.active or self.tools.sequence.path or self.tools.request:
                        self.tools.stop(now)
                    self._apply_profile(pending)
                if self.toggle_pause.is_set():
                    self.toggle_pause.clear()
                    self.tools.stop(
                        now, "Resumed" if self.mapper.paused and not self._paused_for_sampling else "Paused"
                    )
                    self.mapper.set_paused(self._paused_for_sampling or not self.mapper.paused, now)
                    # A pause pressed during sampling takes effect once sampling ends.
                    if self._paused_for_sampling:
                        self._paused_before_sampling = True
                lens = getattr(getattr(self.source, "phone", None), "lens", "unknown")
                change = (
                    lens,
                    getattr(getattr(self.source, "phone", None), "switch", 0),
                    self.profile.features.dominant,
                    self.profile.features.swap_for(self.cfg.capture.camera_index, lens),
                )
                if source_id and change != source_id:
                    self.strings_gate.start = None
                if playing != self.instrument or (source_id and change != source_id):
                    self.mapper.set_paused(self.mapper.paused, now)
                    self.tools.stop(now)
                    self.controls.reset()
                    self.recognizer.reset()
                    self.instrument_frame = None
                    if detector and hasattr(detector, "history"):
                        detector.history.clear()
                    if g:
                        g.reset()
                    if playing and not self.instrument and self.strings_gate.start is not None:
                        # Closing from the toolbar or Esc must cancel an unfinished exit hold.
                        self.strings_gate.start = None
                        self.strings_gate.locked = True
                        self.strings_gate.release = 0
                    playing = self.instrument
                self.lens = lens
                self.source_id = source_id = change
                if frame is None:
                    self.strings_gate.feed(None, now, self.profile.strings.hold)
                    self.instrument_frame = self.scene = None
                    if g:
                        g.reset()
                    self.controls.reset()
                    self.mapper.set_paused(self.mapper.paused, now)
                    if self.ink:
                        self.ink.route(self, None, None, now)
                    self.latest = None
                    if (
                        self.tools.active
                        or self.tools.sequence.path
                        or self.tools.request
                        or self.tools.open.is_set()
                        or self.router.runner.busy
                    ):
                        self.tools.stop(now, "Camera interrupted")
                    self.mapper.update(None, now)
                    continue
                frames += 1
                frame_times.append(frame.timestamp)
                self._handle_sampling(frame.timestamp)

                # On skipped frames the HUD simply keeps showing the previous result.
                ink_on = self.ink and self.ink.active
                if frames % self.cfg.detection.detect_every_n == 0:
                    t0 = time.perf_counter()
                    suspended = (
                        self.mapper.paused or self.inhibit or self.toggle_pause.is_set() or self.sampler is not None
                    )
                    if g:
                        self.mapper.gaze_anchor = None
                        if suspended or ink_on or playing:
                            g.reset()
                        else:
                            mirror = self.source.f.mirror if self.source else self.cfg.capture.mirror
                            key = context(self.profile, self.screen, frame.rgb.shape, mirror)
                            if self.source:
                                key.append(lens)
                            g.points = face.read(frame.rgb, frame.timestamp)
                            self.face_ms = (time.perf_counter() - t0) * 1000

                            g.observe(features(g.points) if g.points is not None else None, frame.timestamp, key)
                    listen = bool(self.ink and self.strings_binding)
                    hands = playing or not (g and g.eye) or ink_on or listen
                    if hands and detector is None:
                        detector = HandDetector(self.cfg.detection, self.cfg.filters)
                        detector.mirror = self.source.f.mirror if self.source else self.cfg.capture.mirror
                    if detector:
                        detector.dominant = self.profile.features.dominant
                        detector.swap = change[-1]
                    begin = time.perf_counter()
                    hand = detector.detect(frame.rgb, frame.timestamp) if hands else None
                    self.hand_ms = (time.perf_counter() - begin) * 1000 if hands else None
                    other = (
                        getattr(detector, "secondary", None) if hands and self.cfg.detection.num_hands == 2 else None
                    )
                    self.scene = (frame.timestamp, hand, other)
                    if not self.profile.features.dual and not playing and not hand:
                        hand = other
                    ticks.append(
                        (
                            time.monotonic(),
                            int(bool(hands)),
                            int(bool(g and not playing and not suspended and not ink_on)),
                        )
                    )
                    if len(ticks) > 1:
                        dt = max(0.001, ticks[-1][0] - ticks[0][0])
                        hr, fr = [(sum(v[i] for v in ticks) - ticks[0][i]) / dt for i in (1, 2)]
                        camera_rate = getattr(camera, "input_fps", None)
                        rate = (
                            f"Camera {camera_rate:.1f}"
                            if isinstance(camera_rate, (int, float)) and camera_rate > 0
                            else f"Processed {(len(ticks) - 1) / dt:.1f}"
                        )
                        self.rates = f"{rate} fps · Hand {hr:.1f} · Face {fr:.1f} · {(ticks[-1][0] - t0) * 1000:.0f} ms · Queue drops {getattr(camera, 'dropped', '—')}"
                        if self.hand_ms is not None:
                            self.rates += f" · Hands {self.hand_ms:.1f} ms"
                        if g and not playing and not suspended and not ink_on:
                            self.rates += f" · Face {self.face_ms:.1f} ms"
                    inference_ms.append((time.perf_counter() - t0) * 1000.0)
                    if (
                        listen
                        and playing
                        and self.instrument
                        and not suspended
                        and not stop.is_set()
                        and (not self.source or self.source.live())
                    ):
                        primary = hand if hand is not None or self.profile.features.dual else other
                        toggle_reading = self._recognize(primary) if primary else None
                        if self._strings_toggle(primary, toggle_reading, frame.timestamp):
                            continue
                    if suspended:
                        self.strings_gate.start = None
                    if playing or self.instrument:
                        self.tools.open.clear()
                        self.tools.request = None
                        self.latest = None
                        if (
                            playing
                            and self.instrument
                            and not suspended
                            and not self.toggle_pause.is_set()
                            and not stop.is_set()
                            and (not self.source or self.source.live())
                        ):
                            self.instrument_frame = (frame.timestamp, hand, other)
                        else:
                            self.instrument_frame = None
                        continue
                    if hand is not None:
                        hand_frames += 1
                        last_hand_at = frame.timestamp
                        filters_cleared = False
                        reading = self._recognize(hand)
                    else:
                        reading = None
                        # Tracking often drops for a frame or two, so keep the filters through short gaps.
                        grace = self.cfg.stability.hand_lost_grace_s
                        if not filters_cleared and frame.timestamp - last_hand_at > grace:
                            detector.reset_filters()
                            self.recognizer.reset()
                            filters_cleared = True
                    tools = self.tools
                    self.controls.secondary = other if self.profile.features.dual else None
                    self.controls.drawing_pair = self.scene[1:]
                    self.controls.uncertain = getattr(detector, "uncertain", False)
                    if self.source and not self.source.live():
                        self.mapper.set_paused(self.mapper.paused, now)
                        self.controls.reset()
                        self.tools.stop(now)
                        self.latest = self.scene = None
                        if g:
                            g.reset()
                        continue
                    if stop.is_set():
                        break
                    if g and time.monotonic() - frame.timestamp > 0.32:
                        g.reset()
                        self.controls.reset()
                        self.mapper.set_paused(self.mapper.paused, now)
                        self.latest = None
                        continue
                    if self.instrument:
                        continue
                    if (
                        listen
                        and not suspended
                        and not self.toggle_pause.is_set()
                        and self._strings_toggle(hand, reading, frame.timestamp)
                    ):
                        if g:
                            g.reset()
                        continue
                    if self.ink and self.ink.route(self, hand, reading, frame.timestamp):
                        self.controls.reset()
                        if g:
                            g.reset()
                        consumed = True
                    elif self.mapper.paused or self.inhibit or self.toggle_pause.is_set() or self.sampler is not None:
                        self.controls.reset()
                        if tools.active or tools.sequence.path or tools.open.is_set() or self.router.runner.busy:
                            tools.stop(now)
                        tools.request = None
                        consumed = self.toggle_pause.is_set()
                    elif g and g.eye:
                        if not self.evaluation:
                            g.drive(self)
                        consumed = True
                    elif self.controls.route(reading, hand, frame.timestamp):
                        if g:
                            g.reset()
                        consumed = True
                    elif (
                        g
                        and not (tools.active or tools.sequence.path or tools.open.is_set() or tools.request)
                        and g.hybrid(self, reading, frame.timestamp)
                    ):
                        consumed = True
                    elif self.controls.lab and self.controls.lab != "dual":
                        consumed = False
                    elif self.mapper.mode is Mode.IDLE:
                        consumed = tools.update(reading, self.ready, frame.timestamp, hand.aspect if hand else 1)
                    else:
                        tools.open.clear()
                        tools.request = None
                        consumed = False
                    # The wheel or a macro used this pose, so it must not trigger a normal gesture too.
                    if self.instrument or consumed or self.inhibit or self.sampler is not None:
                        self.mapper.stabilizer.reset()
                        self.mapper.swipe.reset()
                        status = self.mapper._status()
                    else:
                        status = self.mapper.update(reading, frame.timestamp)
                    if self.evaluation and status.mouse_down and not self.controls.was_down and status.cursor:
                        self.selection = (frame.timestamp, status.cursor)
                    self.controls.report(hand, reading, status, frame.timestamp)
                    if g:
                        self.controls.status = "Paused" if self.mapper.paused else g.status or g.sample.reason
                    self.latest = (
                        frame.timestamp,
                        hand.world.copy() if hand else None,
                        reading,
                        self.ready if hand else None,
                    )

                if on_frame is None:
                    continue
                if len(frame_times) > 1:
                    fps = (len(frame_times) - 1) / (frame_times[-1] - frame_times[0])
                latest_ms = inference_ms[-1] if inference_ms else 0.0
                image = None
                if self.preview_enabled:
                    if self.compact_preview and (not g or not g.eye or ink_on):
                        self.overlay.draw_compact(frame.bgr, hand, status)
                    elif not g or not g.eye or ink_on:
                        self.overlay.draw(frame.bgr, hand, reading, status, HudStats(fps, latest_ms), now)
                    if self.profile.features.dual:
                        self.controls.draw(frame.bgr, hand)
                    if g and g.sample.t:
                        g.draw(frame.bgr, frame.rgb.shape)
                    image = frame.bgr
                position = self._screen_position(reading, status)
                on_frame(image, EngineStats(fps, latest_ms, hand is not None, status, position))
        finally:
            # Runs on any exit, so a held mouse button is never left pressed.
            self.latest = self.scene = self.instrument_frame = None
            self.tools.stop(time.monotonic())
            self.mapper.close(time.monotonic())
            if camera is not None:
                camera.stop()
            self.controls.assist.close()
            if face:
                face.close()
            if detector:
                detector.close()

        final_fps = 0.0
        if len(frame_times) > 1:
            final_fps = (len(frame_times) - 1) / (frame_times[-1] - frame_times[0])
        timings = np.array(inference_ms) if inference_ms else np.zeros(1)
        return RunSummary(
            frames,
            hand_frames,
            final_fps,
            float(np.percentile(timings, 50)),
            float(np.percentile(timings, 95)),
        )


def start_pause_hotkey(combo: str, toggle: threading.Event, cancel=None):
    """Listen for the global pause shortcut. Failing to is not fatal: P still works."""
    try:
        from pynput.keyboard import GlobalHotKeys

        def pause():
            toggle.set()
            if cancel:
                cancel()

        listener = GlobalHotKeys({combo: pause})
        listener.start()
        return listener
    except Exception as exc:
        log.warning("Global pause hotkey unavailable: %s", exc)
        return None
