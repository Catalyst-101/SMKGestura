# SMKGestura upgrade delivery

The working tree is based on ec71262. A local branch checkpoint/gestura-before-upgrade-ec71262 preserves that revision. No commit, remote push, branch switch or dependency installation was needed. Run the source with `.\.venv\Scripts\python.exe app.pyw` from HandGestureSoftware. Existing release packages have not been rebuilt.

## Implemented

- [Interaction architecture](SYSTEM_ARCHITECTURE.md) preserves one capture and inference pipeline. Existing gestures, app routing, practice, permissions, emergency pause, theme and calibration remain. The header now exposes Gesture Lab and the two new pages alongside Applications and Practice.
- [Command Wheel](COMMAND_WHEEL.md) combines a nonactivating overlay, relative polar selection, hysteresis, arming, release, cancellation and profile persistence.
- [Macro Studio](GESTURE_MACROS.md) adds a timed pose-prefix machine, illustrated editor, isolated test mode, linked sectors, preflight and interruptible background steps.
- [3D rendering](COMPUTER_GRAPHICS.md) uses actual world data, matrix transforms, projection, depth sorting and QPainter with interactive controls.

## Verification and remaining limits

[Testing](TESTING.md) records 437 passing tests including 24 new cases. The entry point self-test and dry camera check succeeded, with no hand in view. Physical gestures, global shortcuts across apps and monitors, uninterrupted live mouse use, and real workflow side effects need an operator. No real participant metrics or live-hand screenshots were supplied. Compare the [evidence index](presentation_evidence/README.md), [HCI protocol](HCI_EVALUATION.md) and [presentation brief](../SMKGestura_Presentation_Information.md).

Macro triggers use static pose labels. Swipes, pointer clicks and drag remain normal controls. Workflows can change focus after an action and cannot undo delivered input. MIT attribution remains in LICENSE and [contributions](CONTRIBUTIONS.md).

## Modified files

- `README.md`
- `docs/HCI_EVALUATION.md`
- `gesture_control/engine.py`
- `gesture_control/gui/capture_dialog.py`
- `gesture_control/gui/editors.py`
- `gesture_control/gui/icons.py`
- `gesture_control/gui/main_window.py`
- `gesture_control/gui/page_calibration.py`
- `gesture_control/gui/page_dashboard.py`
- `gesture_control/gui/state.py`
- `gesture_control/gui/theme.py`
- `gesture_control/os_control.py`
- `gesture_control/profile.py`
- `gesture_control/steps.py`
- `scripts/visual_review.py`

## New files

- `SMKGestura_Presentation_Information.md`
- `docs/COMMAND_WHEEL.md`
- `docs/COMPUTER_GRAPHICS.md`
- `docs/CONTRIBUTIONS.md`
- `docs/GESTURE_MACROS.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/TESTING.md`
- `docs/UPGRADE_REPORT.md`
- `docs/presentation_evidence/README.md`
- `docs/presentation_evidence/dark_applications.png`
- `docs/presentation_evidence/dark_calibration.png`
- `docs/presentation_evidence/dark_compact.png`
- `docs/presentation_evidence/dark_dial_preview.png`
- `docs/presentation_evidence/dark_gestures.png`
- `docs/presentation_evidence/dark_guide.png`
- `docs/presentation_evidence/dark_permissions.png`
- `docs/presentation_evidence/dark_practice.png`
- `docs/presentation_evidence/dark_recorded_thumb_fixture.png`
- `docs/presentation_evidence/dark_settings.png`
- `docs/presentation_evidence/dark_split.png`
- `docs/presentation_evidence/dark_studio.png`
- `docs/presentation_evidence/dark_unsaved_draft.png`
- `docs/presentation_evidence/dark_wheel.png`
- `docs/presentation_evidence/dark_workspace.png`
- `docs/presentation_evidence/diagrams.md`
- `docs/presentation_evidence/light_applications.png`
- `docs/presentation_evidence/light_calibration.png`
- `docs/presentation_evidence/light_compact.png`
- `docs/presentation_evidence/light_dial_preview.png`
- `docs/presentation_evidence/light_gestures.png`
- `docs/presentation_evidence/light_guide.png`
- `docs/presentation_evidence/light_permissions.png`
- `docs/presentation_evidence/light_practice.png`
- `docs/presentation_evidence/light_recorded_thumb_fixture.png`
- `docs/presentation_evidence/light_settings.png`
- `docs/presentation_evidence/light_split.png`
- `docs/presentation_evidence/light_studio.png`
- `docs/presentation_evidence/light_unsaved_draft.png`
- `docs/presentation_evidence/light_wheel.png`
- `docs/presentation_evidence/light_workspace.png`
- `gesture_control/gui/spatial.py`
- `gesture_control/gui/workflows.py`
- `gesture_control/interaction.py`
- `tests/test_interaction_upgrade.py`
