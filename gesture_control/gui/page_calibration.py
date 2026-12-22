"""Guided hand calibration page for adapting pinch & volume thresholds."""

from __future__ import annotations

import json

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
)

from config import load_config
from gesture_control.calibrate import compute_calibration
from gesture_control.gui import widgets as ui
from gesture_control.gui.illustrations import GestureStill, frame_at
from gesture_control.gui.state import AppState, EngineController
from gesture_control.gui.widgets import (
    Banner,
    Page,
    StatusBadge,
    bgr_to_pixmap,
    button,
    card,
    label,
)


class CalibrationPage(Page):
    """Structured multi-step hand calibration workflow inside the workspace."""

    PREPARE_S = 2.0
    MEASURE_S = 3.0
    _TICK_MS = 50
    _PHASES = (
        (
            "Step 1 of 2 · Closed Pinch",
            "Touch your thumb and index fingertips together with your other three fingers extended.",
        ),
        ("Step 2 of 2 · Wide Spread", "Spread your thumb and index finger apart as wide as is comfortable."),
    )

    def __init__(self, state: AppState, controller: EngineController) -> None:
        super().__init__(
            "Calibration",
            "Fit pinch-click and volume spread ranges to your hand geometry and camera distance.",
        )
        self.state = state
        self.controller = controller
        self._phase = -1
        self._elapsed = 0.0
        self._measuring = False
        self._owns_engine = False
        self._samplers = []

        self.start_btn = button("Begin Calibration", self.begin, "primary", icon_name="calibration")
        self.header.addWidget(self.start_btn, alignment=Qt.AlignTop)
        self.reset_btn = button("Reset to Defaults", self.reset_calibration, "danger")
        self.header.addWidget(self.reset_btn, alignment=Qt.AlignTop)

        self.feedback_banner = Banner("", "info")
        self.feedback_banner.hide()
        self.body.addWidget(self.feedback_banner)

        main = QHBoxLayout()
        main.setSpacing(12)

        # Left: instructions, step progress, and current calibration telemetry
        left_col = QVBoxLayout()
        left_col.setSpacing(12)

        guide_card = card()
        guide_layout = QVBoxLayout(guide_card)
        guide_layout.setContentsMargins(16, 14, 16, 14)
        guide_layout.setSpacing(8)
        hdr = QHBoxLayout()
        hdr.addWidget(label("Guided Calibration Flow", "componentTitle"))
        hdr.addStretch(1)
        self.step_badge = StatusBadge("Ready", "neutral")
        hdr.addWidget(self.step_badge)
        guide_layout.addLayout(hdr)

        self.phase_title = label("Before you begin", "rowTitle")
        self.phase_desc = label(
            "Calibration takes about 10 seconds and adapts pinch sensitivity for air-mouse clicks and volume control. "
            "Hold your hand 30–80 cm from the webcam in even front lighting.",
            "muted",
            wrap=True,
        )
        guide_layout.addWidget(self.phase_title)
        guide_layout.addWidget(self.phase_desc)
        self.cal_diagram = GestureStill("volume_mode", side=92)
        guide_layout.addWidget(self.cal_diagram, alignment=Qt.AlignLeft)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        guide_layout.addWidget(self.progress)
        self.countdown_label = label("Press Begin Calibration when ready.", "subtitle", wrap=True)
        guide_layout.addWidget(self.countdown_label)
        left_col.addWidget(guide_card)

        status_card = card()
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(16, 14, 16, 14)
        status_layout.setSpacing(6)
        st_hdr = QHBoxLayout()
        st_hdr.addWidget(label("Current Calibration Profile", "componentTitle"))
        st_hdr.addStretch(1)
        self.cal_status_badge = StatusBadge("Default", "neutral")
        st_hdr.addWidget(self.cal_status_badge)
        status_layout.addLayout(st_hdr)
        self.values_label = label("", "muted", wrap=True)
        status_layout.addWidget(self.values_label)
        left_col.addWidget(status_card)
        left_col.addStretch(1)
        main.addLayout(left_col, 2)

        # Right: live camera preview
        cam_card = card()
        cam_layout = QVBoxLayout(cam_card)
        cam_layout.setContentsMargins(14, 12, 14, 14)
        cam_layout.setSpacing(8)
        cam_hdr = QHBoxLayout()
        cam_hdr.addWidget(label("Calibration Camera Preview", "componentTitle"))
        cam_hdr.addStretch(1)
        self.cam_badge = StatusBadge("Camera Off", "neutral", "camera_off")
        cam_hdr.addWidget(self.cam_badge)
        cam_layout.addLayout(cam_hdr)
        self.preview = label("Camera preview starts automatically when calibration begins.", "preview", wrap=True)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(340, 260)
        self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        cam_layout.addWidget(self.preview, 1)
        main.addWidget(cam_card, 3)

        self.body.addLayout(main, 1)

        self._timer = QTimer(self)
        self._timer.setInterval(self._TICK_MS)
        self._timer.timeout.connect(lambda: self.advance(self._TICK_MS / 1000))
        controller.frame_ready.connect(self._show_frame)
        controller.failed.connect(self._on_failed)
        controller.state_changed.connect(self._on_state)

        self.refresh_status()

    def refresh_status(self) -> None:
        calibrated = self.state.calibration_path.exists()
        cfg = load_config(self.state.calibration_path)
        self.reset_btn.setEnabled(calibrated)
        if calibrated:
            self.cal_status_badge.set_status("Calibrated", "success", "check")
        else:
            self.cal_status_badge.set_status("Factory Defaults", "neutral")
        self.values_label.setText(
            f"Pinch Click On: {cfg.recognizer.pinch_on_ratio:.2f} · Pinch Off: {cfg.recognizer.pinch_off_ratio:.2f}\n"
            f"Volume Min Ratio: {cfg.volume.min_ratio:.2f} · Volume Max Ratio: {cfg.volume.max_ratio:.2f}"
        )

    def reset_calibration(self) -> None:
        if not ui.confirm(self, "Reset calibration", "Remove saved hand calibration and restore factory defaults?"):
            return
        self.state.calibration_path.unlink(missing_ok=True)
        self.refresh_status()
        self.feedback_banner.set_banner(
            "Calibration reset to factory defaults. Applies on next tracking start.", "info"
        )

    def begin(self) -> None:
        self._samplers = []
        self.feedback_banner.hide()
        self.start_btn.setEnabled(False)
        status = self.controller.status
        if status == EngineController.RUNNING:
            self._begin_phase(0)
        elif status == EngineController.STOPPED:
            self._owns_engine = True
            self.step_badge.set_status("Connecting", "info")
            self.countdown_label.setText("Starting camera for calibration...")
            self.controller.start(silent=True)
        else:
            self.start_btn.setEnabled(True)
            self.feedback_banner.set_banner("Camera is busy. Wait a moment and try again.", "warning")

    def _on_state(self, status: str) -> None:
        if status == EngineController.RUNNING and self._phase < 0 and not self.start_btn.isEnabled():
            self._begin_phase(0)
        elif status == EngineController.STOPPED and self._phase < 0:
            self.cam_badge.set_status("Camera Off", "neutral", "camera_off")
            self.preview.clear()
            self.preview.setText("Camera preview starts automatically when calibration begins.")

    def _on_failed(self, error: str) -> None:
        self._timer.stop()
        self._phase = -1
        self._owns_engine = False
        self.start_btn.setEnabled(True)
        self.step_badge.set_status("Error", "error", "warning")
        self.feedback_banner.set_banner(error, "error")

    def _begin_phase(self, index: int) -> None:
        if self.controller.engine is not None:
            self.controller.engine.inhibit = True
            if hasattr(self.controller.engine, "router"):
                self.controller.engine.router.cancel()
        self._phase = index
        self._elapsed = 0.0
        self._measuring = False
        self.progress.setValue(0)
        title, desc = self._PHASES[index]
        self.phase_title.setText(title)
        self.phase_desc.setText(desc)
        self.cal_diagram.frame = frame_at(self.cal_diagram.scene, 1.5 if index == 0 else 3.0)
        self.cal_diagram.update()
        self.step_badge.set_status(f"Step {index + 1}/2", "accent")
        self.cam_badge.set_status("Camera Live", "success", "camera")
        self._timer.start()

    def advance(self, seconds: float) -> None:
        self._elapsed += seconds
        if not self._measuring:
            self.countdown_label.setText(f"Get into position... {max(self.PREPARE_S - self._elapsed, 0):.1f}s")
            if self._elapsed >= self.PREPARE_S:
                self._measuring = True
                self._elapsed = 0.0
                from gesture_control.engine import Sampler

                if self.controller.engine is not None:
                    self.controller.engine.sampler = Sampler()
            return
        self.countdown_label.setText("Hold steady — sampling hand landmarks...")
        self.progress.setValue(int(min(self._elapsed / self.MEASURE_S, 1.0) * 100))
        if self._elapsed >= self.MEASURE_S:
            self._finish_phase()

    def _finish_phase(self) -> None:
        engine = self.controller.engine
        if engine is None:
            return
        self._samplers.append(engine.sampler)
        engine.sampler = None
        if self._phase + 1 < len(self._PHASES):
            self._begin_phase(self._phase + 1)
            return
        self._timer.stop()
        self._phase = -1
        try:
            touch, spread = self._samplers
            if len(touch.pinch_ratios) < 20 or len(spread.pinch_ratios) < 20:
                raise ValueError("Your hand wasn't visible long enough. Keep it centered in good light and try again.")
            values = compute_calibration(touch.pinch_ratios, spread.pinch_ratios)
            self.state.calibration_path.write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
        except ValueError as exc:
            self.step_badge.set_status("Retry Needed", "warning", "warning")
            self.feedback_banner.set_banner(str(exc), "warning")
            self.countdown_label.setText("Calibration incomplete. Adjust lighting or distance and try again.")
        else:
            self.step_badge.set_status("Complete", "success", "check")
            self.progress.setValue(100)
            self.countdown_label.setText("Calibration saved! New thresholds apply the next time tracking starts.")
            self.feedback_banner.set_banner("Calibration complete and saved to calibration.json.", "success")
            self.refresh_status()
        finally:
            engine.inhibit = False
            self.start_btn.setText("Recalibrate")
            self.start_btn.setEnabled(True)
            if self._owns_engine:
                self._owns_engine = False
                self.controller.stop()

    def _show_frame(self, image) -> None:
        if not self.preview.isVisible():
            return
        self.preview.setPixmap(
            bgr_to_pixmap(image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def hideEvent(self, event) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self._phase = -1
            if self.controller.engine is not None:
                self.controller.engine.inhibit = False
                self.controller.engine.sampler = None
            if self._owns_engine:
                self._owns_engine = False
                self.controller.stop()
            self.start_btn.setEnabled(True)
        super().hideEvent(event)
