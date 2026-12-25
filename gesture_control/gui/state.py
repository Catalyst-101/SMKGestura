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


LOCAL_MODES = ("Spatial", "Arrange", "Annotate", "Keyboard")


class EngineController(QObject):
    workspace = ""

    def enter(self, workspace):
        if self.workspace != workspace:
            self.workspace = workspace
            self.stop()

    @property
    def mode(self):
        if self.status != self.RUNNING:
            return self.status
        if getattr(getattr(self.engine, "mapper", None), "paused", False):
            return "Paused"
        return self.purpose or ("Practice" if self.practice else "Desktop")

    STOPPED, STARTING, RUNNING, STOPPING = "stopped", "starting", "running", "stopping"

    workspace_requested = Signal(str, object)
    local_key = Signal(str)
    state_changed = Signal(str)
    failed = Signal(str)
    frame_ready = Signal(object)
    stats_ready = Signal(object)
    # The picture with the stats from the same moment, for what must stay in step with your hand.
    live_ready = Signal(object, object)

    def __init__(self, state: AppState) -> None:
        super().__init__()
        self.state = state
        self.status = self.STOPPED
        self.engine = None
        self.practice = False
        # A silent run only exists to watch your hand for a recording. It can't act.
        self.silent = False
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
        if self.workspace and purpose != self.workspace or purpose in LOCAL_MODES and self.workspace != purpose:
            return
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
        if self.engine and hasattr(self.engine, "router"):
            self.engine.router.cancel()
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _set_status(self, status: str) -> None:
        self.status = status
        self.state_changed.emit(status)

    def _push_profile(self) -> None:
        if self.is_active and not self.state.profile.permissions.get("camera"):
            self.stop()
            return
        if self.engine is not None:
            # The engine reads this from another thread, so it gets its own copy.
            if hasattr(self.engine, "router") and (
                self.engine.profile.permissions != self.state.profile.permissions
                or self.engine.profile.macros != self.state.profile.macros
                or self.engine.profile.wheel != self.state.profile.wheel
            ):
                self.engine.router.cancel()
            self.engine.set_profile(copy.deepcopy(self.state.profile))
            self.engine.preview_enabled = (
                self.state.profile.general.show_preview or self.silent or self.purpose in LOCAL_MODES
            )

    def _make_engine(self, profile: Profile):
        # Imported here because MediaPipe takes seconds to load, and the window shouldn't wait.
        from gesture_control.engine import GestureEngine
        from gesture_control.os_control import DryRunController, SystemController

        cfg = load_config(self.state.calibration_path)
        cfg.capture.camera_index = profile.general.camera_index
        if self.purpose in LOCAL_MODES:
            cfg.detection.num_hands = 2 if self.purpose in ("Spatial", "Arrange") else 1
        os_ctl = DryRunController() if self.practice else SystemController()
        if not self.practice:
            session = self._stop
            os_ctl.workspace_command = lambda cmd: self.workspace_requested.emit(cmd, session)
        engine = GestureEngine(cfg, os_ctl, profile)
        if self.purpose in LOCAL_MODES:
            engine.local_mode = self.purpose

        engine.tools.wheel_only = self.purpose == "wheel"
        if self.purpose.startswith("test:"):
            engine.tools.test = self.purpose[5:]
        engine.preview_enabled = profile.general.show_preview or self.silent or self.purpose in LOCAL_MODES
        engine.compact_preview = self.compact_preview or self.purpose in LOCAL_MODES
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
            if not self.silent:
                combo = self.engine.cfg.actions.pause_hotkey or _PAUSE_HOTKEY_FALLBACK
                hotkey = start_pause_hotkey(combo, self.engine.toggle_pause, self.engine.router.cancel)
            if self.purpose in LOCAL_MODES:
                try:
                    from pynput.keyboard import GlobalHotKeys

                    extra = GlobalHotKeys(
                        {
                            "<esc>": lambda: self.local_key.emit("cancel"),
                            "<ctrl>+<alt>+w": lambda: self.local_key.emit("wheel"),
                        }
                    )
                    extra.start()
                except Exception as exc:
                    log.warning("Local shortcuts unavailable: %s", exc)
            if not self.silent and self.purpose not in LOCAL_MODES:
                try:
                    from pynput.keyboard import GlobalHotKeys

                    tools = self.engine.tools

                    def escape():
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
        self._set_status(self.STOPPED)
        if error:
            self.failed.emit(error)

    def _on_engine_started(self, stop: threading.Event) -> None:
        if not stop.is_set():
            self._set_status(self.RUNNING)
