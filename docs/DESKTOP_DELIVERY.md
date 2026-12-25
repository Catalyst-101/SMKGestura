# Windows desktop delivery

Start SMKGestura.exe in its project folder or run `.\.venv\Scripts\python.exe app.pyw`. Use Spatial View. Keep the matching runtime, model, assets and licenses with the executable. For another PC extract the complete bundle to a writable directory.

One additional navigation tab houses the 3D overview, draft layout editor, workspace profiles, transparent annotation and virtual keyboard. The existing Automation area groups Command Wheel and Macro Studio. Live desktop controls, custom poses, calibration, application rules, practice, emergency pause, tray, themes and the hand inspector remain. Settings and calibration files are excluded from the distribution.

See [instructions, platform APIs, storage and limitations](SPATIAL_WORKSPACE.md), [architecture](SYSTEM_ARCHITECTURE.md), [graphics](COMPUTER_GRAPHICS.md), [interaction design](HCI_EVALUATION.md), [tests and remaining manual checks](TESTING.md), [provenance](CONTRIBUTIONS.md) and [Android handoff](ANDROID_INTEGRATION_HANDOFF.md). A separate packaged startup probe opened the main window with a temporary first-run profile and closed normally with exit code 0.

The following inventory distinguishes Git changes from the earlier uncommitted studio experiment. Shared geometry and two-hand ordering were adapted. The experimental edits to scripts/build_exe.py, gesture_control/self_test.py and SMKGestura_Presentation_Information.md were restored to the pre-experiment version. No tracked files were deleted. Removed experimental files remain in the local backup. No Android implementation or network service was added.

## Added relative to the Git checkpoint

- `docs/ANDROID_INTEGRATION_HANDOFF.md`
- `docs/DESKTOP_DELIVERY.md`
- `docs/SPATIAL_WORKSPACE.md`
- `gesture_control/geometry.py`
- `gesture_control/gui/desks.py`
- `gesture_control/gui/overview.py`
- `gesture_control/gui/page_spatial.py`
- `gesture_control/gui/screen_tools.py`
- `gesture_control/inputs.py`
- `gesture_control/windows.py`
- `gesture_control/workspaces.py`
- `tests/test_desktop_workspace.py`

## Modified relative to the Git checkpoint

- `README.md`
- `SMKGestura.exe`
- `docs/COMMAND_WHEEL.md`
- `docs/COMPUTER_GRAPHICS.md`
- `docs/CONTRIBUTIONS.md`
- `docs/GESTURE_MACROS.md`
- `docs/HCI_EVALUATION.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/TESTING.md`
- `docs/presentation_evidence/README.md`
- `gesture_control/detection.py`
- `gesture_control/engine.py`
- `gesture_control/gui/editors.py`
- `gesture_control/gui/icons.py`
- `gesture_control/gui/main_window.py`
- `gesture_control/gui/page_system.py`
- `gesture_control/gui/state.py`
- `gesture_control/profile.py`
- `gesture_control/steps.py`

## Removed from the pre-upgrade working folder

- `docs/3D_STUDIO.md`
- `docs/DRAWING_STUDIO.md`
- `docs/MODEL_TRAINING.md`
- `docs/PRE_STUDIO_PRESENTATION.md`
- `docs/SIGN_LANGUAGE_RECOGNITION.md`
- `docs/SKETCH_TO_3D.md`
- `docs/STUDIO_DELIVERY.md`
- `docs/presentation_evidence/studios/README.md`
- `docs/presentation_evidence/studios/confusion.png`
- `docs/presentation_evidence/studios/dark_compact.png`
- `docs/presentation_evidence/studios/dark_compact_2d.png`
- `docs/presentation_evidence/studios/dark_compact_3d.png`
- `docs/presentation_evidence/studios/dark_drawing.png`
- `docs/presentation_evidence/studios/dark_extruded.png`
- `docs/presentation_evidence/studios/dark_front.png`
- `docs/presentation_evidence/studios/dark_modelling.png`
- `docs/presentation_evidence/studios/dark_original.png`
- `docs/presentation_evidence/studios/dark_practice_replay.png`
- `docs/presentation_evidence/studios/dark_proposal.png`
- `docs/presentation_evidence/studios/dark_reference_replay.png`
- `docs/presentation_evidence/studios/dark_signs.png`
- `docs/presentation_evidence/studios/dark_wireframe.png`
- `docs/presentation_evidence/studios/dark_workspace.png`
- `docs/presentation_evidence/studios/light_compact.png`
- `docs/presentation_evidence/studios/light_compact_2d.png`
- `docs/presentation_evidence/studios/light_compact_3d.png`
- `docs/presentation_evidence/studios/light_drawing.png`
- `docs/presentation_evidence/studios/light_extruded.png`
- `docs/presentation_evidence/studios/light_front.png`
- `docs/presentation_evidence/studios/light_modelling.png`
- `docs/presentation_evidence/studios/light_original.png`
- `docs/presentation_evidence/studios/light_practice_replay.png`
- `docs/presentation_evidence/studios/light_proposal.png`
- `docs/presentation_evidence/studios/light_reference_replay.png`
- `docs/presentation_evidence/studios/light_signs.png`
- `docs/presentation_evidence/studios/light_wireframe.png`
- `docs/presentation_evidence/studios/light_workspace.png`
- `gesture_control/asl.py`
- `gesture_control/gui/creative.py`
- `gesture_control/gui/drawing.py`
- `gesture_control/gui/modelling.py`
- `gesture_control/gui/signs.py`
- `gesture_control/gui/studios.py`
- `models/ASL_LICENSE.txt`
- `models/asl_metrics.json`
- `models/asl_static.npz`
- `scripts/studio_review.py`
- `scripts/train_asl.py`
- `tests/test_studios.py`
