# Android integration handoff

The shipped product is a Windows desktop app. There is no phone client, network listener, pairing service, remote execution endpoint or Android permission flow. The protocol below is a design proposal.

## Current repository map

| Path | Boundary and owner |
| --- | --- |
| `app.pyw`, `gesture_control/gui/main_window.py` | GUI entry, MainWindow, navigation, tray, local single-instance handling and status |
| `config.py`, `gesture_control/profile.py`, `gesture_control/calibrate.py` | Runtime configuration, permissions, user mappings and calibration |
| `gesture_control/capture.py`, `gesture_control/inputs.py` | CameraStream, Frame, FrameSource, LandmarkEvent, press and swipe gates |
| `gesture_control/detection.py`, `gesture_control/filters.py` | Local MediaPipe HandDetector, HandData, PairTracker, One Euro smoothing |
| `gesture_control/engine.py` | GestureEngine.run, capture and classification loop, latest sample, interrupt and cleanup |
| `gesture_control/recognizer.py`, `gesture_control/custom_gestures.py`, `gesture_control/stability.py` | Pose geometry, templates, held and motion evidence |
| `gesture_control/actions.py`, `gesture_control/interaction.py` | Desktop ActionMapper, command wheel and macro arbitration |
| `gesture_control/router.py`, `gesture_control/app_watch.py`, `gesture_control/steps.py`, `gesture_control/os_control.py` | Foreground rules, step permissions, cancellation, dry run and real OS output |
| `gesture_control/gui/state.py`, `gesture_control/gui/page_spatial.py` | EngineController session ownership, SpatialPage.tick and route, contextual commands |
| `gesture_control/windows.py`, `gesture_control/workspaces.py` | Win32 and DWM boundary, geometry, profile matching and counts |
| `gesture_control/geometry.py`, `gesture_control/gui/overview.py`, `gesture_control/gui/desks.py` | Camera transforms, panel interaction, profile editor and asynchronous Restore |
| `gesture_control/gui/screen_tools.py` | Ink, Annotate, Keyboard, dwell and target checks |
| `gesture_control/gui/spatial.py`, `gesture_control/gui/workflows.py`, `gesture_control/gui/editors.py` | Existing hand viewer, dial, macro and action editors |
| `gesture_control/gui/page_dashboard.py`, `page_apps.py`, `page_gestures.py`, `page_practice.py`, `page_calibration.py`, `page_system.py` (same directory) | Camera, application rules, library, practice, calibration and preferences |
| `gesture_control/gui/theme.py`, `icons.py`, `illustrations.py`, `widgets.py` (same directory) | Design tokens and reusable graphics |
| `models/hand_landmarker.task`, `scripts/download_model.py` | Local model and download helper |
| `tests/test_desktop_workspace.py`, `tests/test_interaction_upgrade.py` | Input isolation, geometry, storage, permissions and regression fixtures |
| `scripts/SMKGestura.spec`, `scripts/build_exe.py`, `gesture_control/self_test.py` | Windows distribution and smoke check |

## Desktop data flow

A single EngineController starts the engine thread. CameraStream owns capture. A FrameSource implements start returning itself, read(timeout) returning a Frame or None, and stop. Frame carries full BGR preview, RGB detection input and monotonic acquisition seconds. The default source uses the selected Windows camera index, including an external webcam. A future decoded-video adapter could supply GestureEngine.source_factory before run. Preserve increasing timestamps, mirroring, aspect ratio and color order.

HandData carries 21 × 3 image, raw_image and world arrays, aspect ratio, handedness label and score. Image x and y are frame fractions from the top left, x right and y down after configured mirroring. Image z is relative depth. World points are hand-centered metric estimates. Use image coordinates for pointing and inter-wrist distance. World coordinates from separate hands do not provide a shared origin. Index tip is 8, thumb tip 4 and wrist 0. Check finite values, hand count and order. PairTracker uses wrist continuity and handedness. The single-hand path uses One Euro filters.

LandmarkEvent is the latest local-mode sample. It contains source identity, timestamp, tuple of hands, coordinate convention and a GestureReading or None. GestureReading includes a pose, pinch_active, palm_center and index_tip. It is internal Python data. Desktop temporal recognition and local press gates decide which events become commands. Do not treat a label from a remote device as authorization.

EngineController.enter stops incompatible sessions. Normal tracking uses desktop actions, foreground rules, macros and wheel. Practice and calibration use their existing isolated workflows. Spatial, Arrange, Annotate and Keyboard use dry-run desktop output and a dedicated Qt handler. A local wheel takes precedence while open. Each operation still needs its permission. A workspace step is terminal and carries Spatial, Arrange, Annotate, Keyboard or profile plus a saved ID. Queued transitions check the current session. Actions include pointer, click, media, volume, desktop shortcuts, local app and URL launch, configured text and key steps. Dedicated UI commands include activate, place, snap, minimize, maximize, restore, request close, restore profile, draw and send a selected key. These are local capabilities only.

## Proposed transport for a later project

Prefer phone-side landmark extraction. Use Kotlin, CameraX, MediaPipe Tasks Vision, coroutines with a bounded latest-frame channel and Jetpack Compose. A future desktop adapter should accept an authenticated stream at the detector boundary before local classification. Separate classification from preview drawing for a landmark-only source. The present engine still expects frames. Do not fabricate a live camera feed. Support only one selected source, initially in Practice. Raw video would require explicit separate opt-in and a bounded decoder.

1. Pair through local confirmation on both devices with a short-lived QR challenge and authenticated encrypted transport using established libraries. Bind device identity and capabilities, store keys in Android Keystore and protected Windows storage. Provide visible connection status, expiry, revocation, disconnect and a local kill switch.
2. Negotiate protocol version, coordinate convention, landmark schema, model version, mirror, orientation, source, clock offset and limits. Reject unsupported combinations. A proposed envelope contains v=1, type, session, source, seq, captureUs and payload. Types are hello, consent, landmarks, heartbeat, error and stop. Landmark payload has width, height, rotation, mirrored and up to two hands with side, score and exactly 21 image and world triples each. Use finite bounded numbers and size limits. No file paths, arbitrary commands, code, keys or executable actions in messages.
3. Verify session, sequence and age, translate capture time to local monotonic time and drop duplicates, late samples and backlog. Normalize rotation and mirror once. Validate against desktop landmark fixtures. Keep profile selection, gesture recognition, emergency pause, foreground policy, destructive confirmations and all OS permissions on Windows. Require fresh authorization before real actions. Do not retain frames or typed text.
4. On timeout, pause, disconnection or source switch, invalidate the session, cancel macros and drags, release held input, close overlays, reset gates and demand a neutral sample before resuming. Test jitter, stale packets, orientation changes, malformed hands, revoked permissions and loss during a drag.

Reuse geometry, interaction principles, templates and filter math conceptually. User32, DWM, foreground HWND checks, COM audio, Win32 placement, pynput desktop injection, Windows process identities, tray behavior and Qt widgets require platform-specific implementations. Android capture, background restrictions, battery cost and network latency need their own evaluation. No cross-device accuracy or latency figures have been measured.
