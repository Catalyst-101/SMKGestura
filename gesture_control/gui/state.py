"""Shared app state, and the engine running on its own thread."""

from __future__ import annotations

import copy
import gc
import logging
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from config import CALIBRATION_PATH, load_config
from gesture_control.profile import PROFILE_PATH, Profile, load_profile, save_profile

log = logging.getLogger(__name__)

_FRAME_INTERVAL_S = 1 / 15  # The preview doesn't need the full rate, and this saves CPU.
_STATS_INTERVAL_S = 0.2
_PAUSE_HOTKEY_FALLBACK = "<ctrl>+<alt>+g"


class AppState(QObject):
    """Owns the profile. Everything that edits it calls save(), which tells everyone else."""

    changed = Signal()

    def __init__(self, path: Path = PROFILE_PATH, calibration_path: Path = CALIBRATION_PATH) -> None:
        super().__init__()
        self.path = path
        self.calibration_path = calibration_path
        self.profile, self.load_warning = load_profile(path)

    def save(self) -> None:
        try:
            save_profile(self.profile, self.path)
        except OSError as exc:
            log.warning("Could not save settings: %s", exc)
        self.changed.emit()


class EngineController(QObject):
    STOPPED, STARTING, RUNNING, STOPPING = "stopped", "starting", "running", "stopping"

    state_changed = Signal(str)
    failed = Signal(str)
    frame_ready = Signal(object)
    stats_ready = Signal(object)
    # The picture with the stats from the same moment, for what must stay in step with your hand.
    live_ready = Signal(object, object)

    def __init__(self, state: AppState) -> None:
        super().__init__()
        from ..phone import Phone

        self.phone = Phone()
        from ..annotation import Input

        self.ink = Input()
        self.state = state
        self.status = self.STOPPED
        self.engine = None
        self.practice = False
        # A silent run only exists to watch your hand for a recording. It can't act.
        self.silent = False
        self.strings_active = False
        self._gaze_session = False
        self.purpose = ""
        self.compact_preview = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        state.changed.connect(self._push_profile)
        if sys.platform == "win32":
            # comtypes sets up COM on whichever thread first imports it, and undoes that on the
            # main thread at exit. If that first import is on the engine thread, the exit undoes
            # setup that Qt owns, and the process crashes while shutting down.
            import comtypes  # noqa: F401

    @property
    def is_active(self) -> bool:
        return self.status in (self.STARTING, self.RUNNING)

    def start(self, practice: bool = False, silent: bool = False, *, purpose="") -> None:
        if self.status != self.STOPPED:
            return
        if not self.state.profile.permissions.get("camera"):
            self.failed.emit("The Camera permission is off. Add it on the Permissions page to start.")
            return
        from ..gaze import MODES

        profile = self.state.profile
        if purpose.startswith("gaze:") and not profile.general.gaze_enabled:
            return
        self._gaze_session = purpose.startswith("gaze:") or (
            profile.general.gaze_enabled and not silent and not purpose and profile.gaze.get("mode") in MODES[1:]
        )
        if practice or silent or purpose:
            self.ink.set(False)
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication

        window = QApplication.activeWindow() if QApplication.instance() else None
        screen = window.screen() if window else QGuiApplication.primaryScreen()
        self.screen = None
        if screen:
            geom = screen.geometry()
            dpr = screen.devicePixelRatio()
            self.screen = (
                geom.x(),
                geom.y(),
                round(geom.width() * dpr),
                round(geom.height() * dpr),
                screen.name(),
                dpr,
            )
        self.purpose = purpose
        self.practice = practice or silent or bool(purpose)
        self.silent = silent
        self._stop = threading.Event()
        self._set_status(self.STARTING)
        self._thread = threading.Thread(target=self._run, args=(self._stop,), name="engine", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self.is_active:
            self._set_status(self.STOPPING)
            self._stop.set()
            if self.engine and hasattr(self.engine, "router"):
                self.engine.router.cancel()

    def toggle_pause(self) -> None:
        if self.engine is not None:
            if hasattr(self.engine, "router"):
                self.engine.router.cancel()
            self.engine.toggle_pause.set()

    def set_compact_preview(self, compact: bool) -> None:
        self.compact_preview = compact
        if self.engine is not None:
            self.engine.compact_preview = compact

    def shutdown(self, timeout: float = 5.0) -> None:
        """Stop and wait, for when the whole app is exiting."""
        self.phone.close()
        if self.engine and hasattr(self.engine, "router"):
            self.engine.router.cancel()
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _set_status(self, status: str) -> None:
        self.status = status
        self.state_changed.emit(status)

    def _push_profile(self) -> None:
        if not self.state.profile.permissions.get("camera"):
            self.phone.close()
        if self.is_active and (
            not self.state.profile.permissions.get("camera")
            or (self._gaze_session and not self.state.profile.general.gaze_enabled)
        ):
            self.stop()
            return
        if (
            self.purpose.startswith("gaze:")
            and self.engine
            and self.state.profile.permissions == self.engine.profile.permissions
        ):
            return
        if self.engine is not None:
            # The engine reads this from another thread, so it gets its own copy.
            if hasattr(self.engine, "router") and (
                self.engine.profile.permissions != self.state.profile.permissions
                or self.engine.profile.macros != self.state.profile.macros
                or self.engine.profile.wheel != self.state.profile.wheel
            ):
                self.engine.router.cancel()
            pending = copy.deepcopy(self.state.profile)
            if self.practice and self.purpose == "dual":
                pending.features.dual = True
            self.engine.set_profile(pending)
            self.engine.preview_enabled = (
                self.state.profile.general.show_preview
                or self.silent
                or self.purpose in ("dual", "air_lab", "air")
                or bool(getattr(self.engine, "gaze", None))
            )

    def _make_engine(self, profile: Profile):
        # Imported here because MediaPipe takes seconds to load, and the window shouldn't wait.
        from gesture_control.engine import GestureEngine
        from gesture_control.os_control import DryRunController, SystemController

        cfg = load_config(self.state.calibration_path)
        cfg.capture.camera_index = profile.general.camera_index
        os_ctl = DryRunController() if self.practice else SystemController()
        from ..gaze import MODES, settings

        task = self.purpose.removeprefix("gaze:") if self.purpose.startswith("gaze:") else ""
        if task:
            profile.gaze = settings(profile.gaze)
            profile.gaze["mode"] = MODES[2 if task == "Hybrid" else 0 if task == "Hand" else 1]
            profile.gaze["pinch"] = False
            profile.gaze["assist"] = True
            if task == "Calibrate":
                profile.gaze["calibration"] = {}
                profile.gaze["maps"] = []
            profile.features.air = profile.features.dual = False
            os_ctl.screen_size = self.screen[2:4]
        elif self.silent or self.purpose:
            profile.gaze = {}
        engine = GestureEngine(cfg, os_ctl, profile)
        if hasattr(engine, "controls"):
            engine.screen = getattr(self, "screen", None)
            engine.evaluation = task
            engine.controls.practice = self.practice
            engine.controls.lab = self.purpose if self.purpose in ("air", "dual", "air_lab") else ""
            if task:
                engine.controls.lab = "gaze"
            if self.purpose == "dual":
                profile.features.dual = True
            if self.purpose == "air_lab":
                profile.features.air = True
            engine.controls.skip = bool(task) or self.silent or self.purpose.startswith(("wheel", "test:"))
            engine.controls.air.training = self.purpose == "air"
            if profile.features.source == "Phone Camera":
                engine.source = self.phone.source(cfg.capture, profile.features)
        if not self.practice:
            engine.ink = self.ink
            stop = self._stop

            def annotate():
                if (
                    not engine.instrument
                    and not stop.is_set()
                    and not engine.mapper.paused
                    and not engine.toggle_pause.is_set()
                ):
                    self.ink.set(True)

            os_ctl.annotate = annotate
        engine.tools.wheel_only = self.purpose == "wheel"
        if self.purpose.startswith("test:"):
            engine.tools.test = self.purpose[5:]
        engine.preview_enabled = (
            task
            or profile.gaze.get("mode") in MODES[1:]
            or profile.general.show_preview
            or self.silent
            or self.purpose in ("dual", "air_lab", "air")
        )
        engine.compact_preview = self.compact_preview
        engine.instrument = self.purpose == "strings" or (self.strings_active and not self.purpose and not self.silent)
        return engine

    def _run(self, stop: threading.Event) -> None:
        """Everything on the engine thread, including COM setup, which is per-thread on Windows."""
        com = None
        if sys.platform == "win32":
            import comtypes as com

            com.CoInitialize()
        hotkey = None
        extra = None
        error = None
        try:
            from gesture_control.engine import start_pause_hotkey

            self.engine = self._make_engine(copy.deepcopy(self.state.profile))
            if not self.purpose and not self.silent:
                self.engine.instrument = self.strings_active
            if not self.silent:
                combo = self.engine.cfg.actions.pause_hotkey or _PAUSE_HOTKEY_FALLBACK
                hotkey = start_pause_hotkey(combo, self.engine.toggle_pause, self.engine.router.cancel)
            if not self.silent:
                try:
                    from pynput.keyboard import GlobalHotKeys

                    tools = self.engine.tools

                    def escape():
                        if getattr(self.engine, "controls", None):
                            self.engine.controls.air.cancel = True
                        if (
                            tools.open.is_set()
                            or tools.request
                            or tools.active
                            or tools.sequence.path
                            or tools.router.runner.busy
                        ):
                            tools.cancel.set()
                            tools.router.cancel()

                    keys = {"<esc>": escape}
                    if getattr(self.engine, "profile", None) and self.engine.profile.wheel.enabled:
                        keys[self.engine.profile.wheel.shortcut] = tools.open.set
                    extra = GlobalHotKeys(keys)
                    extra.start()
                except Exception as exc:
                    log.warning("Wheel shortcuts unavailable: %s", exc)
            last_frame = last_stats = 0.0

            def on_frame(image, stats) -> None:
                nonlocal last_frame, last_stats
                now = time.monotonic()
                if image is not None and now - last_frame >= _FRAME_INTERVAL_S:
                    last_frame = now
                    self.frame_ready.emit(image)
                    self.live_ready.emit(image, stats)
                if now - last_stats >= _STATS_INTERVAL_S:
                    last_stats = now
                    self.stats_ready.emit(stats)

            self.engine.run(stop, on_frame, on_started=lambda: self._on_engine_started(stop))
        except Exception as exc:
            log.exception("Engine stopped")
            error = str(exc)
        finally:
            if extra is not None:
                extra.stop()
            if hotkey is not None:
                hotkey.stop()
            self.engine = None
            # COM objects must be gone before COM shuts down on this thread.
            gc.collect()
            if com is not None:
                com.CoUninitialize()
        self.ink.set(False)
        self._set_status(self.STOPPED)
        if error:
            self.failed.emit(error)

    def _on_engine_started(self, stop: threading.Event) -> None:
        if not stop.is_set():
            self._set_status(self.RUNNING)
