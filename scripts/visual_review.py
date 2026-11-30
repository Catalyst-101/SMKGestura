"""Capture interface pages without camera hardware for manual visual review."""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication

from gesture_control.gui import theme
from gesture_control.gui.main_window import MainWindow
from gesture_control.gui.state import AppState, EngineController


def main() -> None:
    app = QApplication([])
    output = Path(tempfile.mkdtemp(prefix="smkgestura_review_"))
    with tempfile.TemporaryDirectory(prefix="smkgestura_profile_") as profile_dir:
        profile = Path(profile_dir)
        state = AppState(profile / "settings.json", profile / "calibration.json")
        controller = EngineController(state)
        window = MainWindow(state, controller)
        window.resize(1240, 820)
        window.show()
        for mode in ("light", "dark"):
            state.profile.general.theme = mode
            state.save()
            theme.apply_theme(mode)
            for name, page in (
                ("workspace", window.dashboard),
                ("gestures", window.gestures),
                ("applications", window.apps),
                ("practice", window.practice),
                ("settings", window.settings),
                ("calibration", window.calibration),
                ("permissions", window.permissions),
                ("guide", window.guide),
            ):
                window._select_page(name, "", page)
                app.processEvents()
                window.grab().save(str(output / f"{mode}_{name}.png"))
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
