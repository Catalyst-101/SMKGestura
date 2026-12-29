"""Capture interface pages without camera hardware for manual visual review."""

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from gesture_control.gui import theme
from gesture_control.gui.main_window import MainWindow
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.workflows import Workflow
from gesture_control.interaction import Macro
from gesture_control.steps import Step


def main() -> None:
    app = QApplication([])
    output = Path(tempfile.mkdtemp(prefix="smkgestura_review_"))
    if "--evidence" in sys.argv:
        output = Path(__file__).resolve().parents[1] / "docs" / "presentation_evidence"
        output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="smkgestura_profile_") as profile_dir:
        profile = Path(profile_dir)
        state = AppState(profile / "settings.json", profile / "calibration.json")
        state.profile.general.gaze_enabled = True
        controller = EngineController(state)
        window = MainWindow(state, controller)
        for timer in window.dashboard.findChildren(QTimer):
            if timer.interval() == 1000:
                timer.stop()
        window.resize(1240, 820)
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        for mode in ("light", "dark"):
            state.profile.general.theme = mode
            state.save()
            theme.apply_theme(mode)
            for name, page in (
                ("workspace", window.dashboard),
                ("strings", window.strings),
                ("gaze", window.gaze),
                ("air", window.air),
                ("dual", window.dual),
                ("gestures", window.gestures),
                ("wheel", window.wheel),
                ("studio", window.studio),
                ("applications", window.apps),
                ("practice", window.practice),
                ("settings", window.settings),
                ("calibration", window.calibration),
                ("permissions", window.permissions),
                ("guide", window.guide),
            ):
                window._select_page(name, "", page)
                window.resize(1241, 820)
                app.processEvents()
                window.resize(1240, 820)
                for _ in range(4):
                    app.processEvents()
                window.grab().save(str(output / f"{mode}_{name}.png"))
            window._select_page("Workspace", "", window.dashboard)
            window.dashboard.views.setCurrentIndex(2)
            app.processEvents()
            window.grab().save(str(output / f"{mode}_split.png"))
            # Isolate the renderer. A recorded landmark fixture is never a live camera result.
            with np.load(Path(__file__).resolve().parents[1] / "tests/fixtures/real_hand_landmarks.npz") as data:
                key = next(k for k in data.files if "|assets_thumb_up|raw|0|" in k and k.endswith("|world"))
                hand = window.dashboard.spatial.hand
                hand.points = data[key]
                hand.grab().save(str(output / f"{mode}_recorded_thumb_fixture.png"))
                hand.points = None
            window.dashboard.views.setCurrentIndex(0)
            dialog = Workflow(
                window.studio,
                Macro(
                    "draft",
                    "Media break",
                    ["PEACE", "FIST"],
                    [Step("system", "play_pause"), Step("wait", "600"), Step("level", "30")],
                ),
            )
            dialog.setAttribute(Qt.WA_DontShowOnScreen)
            dialog.show()
            app.processEvents()
            dialog.grab().save(str(output / f"{mode}_unsaved_draft.png"))
            dialog.reject()
            window.dial.wheel = state.profile.wheel
            window.dial.resize(480, 480)
            window.dial.grab().save(str(output / f"{mode}_dial_preview.png"))
            window.resize(780, 620)
            window._select_page("gestures", "", window.gestures)
            app.processEvents()
            window.grab().save(str(output / f"{mode}_compact.png"))
            window.resize(1240, 820)
        print(output)
        window.really_quit = True
        window.close()


if __name__ == "__main__":
    main()
