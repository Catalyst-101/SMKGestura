"""Checks a built .exe, which has no console to show errors on. scripts/build_exe.py runs this.

Most of the app's libraries are only imported once you press Start, so a bundle missing one of
them would still open normally. This loads them all without using the camera or pressing anything.
"""

from __future__ import annotations

import traceback
from pathlib import Path


def _check() -> None:
    import aiortc  # noqa: F401
    import av  # noqa: F401
    import comtypes  # noqa: F401
    import comtypes.client
    import sounddevice  # noqa: F401

    from gesture_control.string_audio import Mixer

    mixer = Mixer()
    mixer.play(1, 220, 0.7)
    assert mixer.render(256).any()
    import qrcode

    comtypes.client.GetModule("UIAutomationCore.dll")
    qrcode.make("offline check")
    import cv2
    import numpy as np
    import pycaw.pycaw  # noqa: F401

    from config import load_config
    from gesture_control.detection import HandDetector
    from gesture_control.engine import GestureEngine, start_pause_hotkey  # noqa: F401
    from gesture_control.os_control import SystemController

    cfg = load_config()
    from gesture_control.gaze import Face

    face = Face()
    face.close()
    detector = HandDetector(cfg.detection, cfg.filters)
    try:
        detector.detect(np.zeros((cfg.capture.height, cfg.capture.width, 3), dtype=np.uint8), 0.0)
    finally:
        detector.close()
    if not cv2.videoio_registry.hasBackend(cv2.CAP_DSHOW):
        raise RuntimeError("OpenCV was bundled without DirectShow, so the camera can't open.")
    # Copes with having no audio device, as on a build server, so a release can be built on one.
    SystemController()


def run_self_test(report_path: str) -> int:
    try:
        _check()
    except Exception:
        Path(report_path).write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    Path(report_path).write_text("OK\n", encoding="utf-8")
    return 0
