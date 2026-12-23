# SMKGestura — verified presentation information

BS Computer Science, semester 5 | CS-337 Human-Computer Interaction and Computer Graphics | 22 December 2026

**Scope.** Local checkout [4f71dc3](https://github.com/Catalyst-101/SMKGestura/tree/4f71dc322bd161306fe1d1d49db1a3a06feda6f9), clean at inspection. Its configured origin is [Catalyst-101/SMKGestura](https://github.com/Catalyst-101/SMKGestura). Remote parity and the bundled EXE were not tested. The earlier ec71262 revision predates the wheel, pose sequences and spatial view. The current seven-tab interface has no assessment or recommendation page.

- **Implemented and verified** means a source path exists and was inspected. Specific execution evidence is identified separately.
- **Partially implemented** indicates a narrower capability or platform limitation.
- **Documented but not verified** marks an assertion without direct confirmation.
- **Proposed future enhancement** marks a design idea.
- **Not implemented** means absent from the integrated application.

Paths start at the repository root. Short names like `actions.py` resolve under `gesture_control/`. The abbreviation `gui/` means `gesture_control/gui/`. Unqualified UI filenames are in that folder. Screenshot names resolve under `docs/presentation_evidence/` in the bundle. Use the suggested lines on slides and reserve detailed notes for narration and questions.

## Slide 1 — Project Title and Team Contributions

**Suggested slide content.** **SMKGestura — Real-Time Hand Gesture Recognition and Control for Desktop Interaction.** Tagline: “Your hands. Your interface.” A webcam-based desktop utility translates hand poses and motion into pointer, media, volume, and user-configured actions. It aims to provide touchless control and another way to interact with a computer. Audience: desktop users seeking hands-free interaction, including some users with limited access to conventional mouse input. Repository: <https://github.com/Catalyst-101/SMKGestura>.

**Presenter detail.** `gesture_control/__init__.py` defines the product name, tagline, and version `1.0.0`. `app.pyw` launches the PySide6 application; `main.py` provides a separate command-line mode. The original MIT copyright belongs to Agni-glitch and must remain attributed. Suggested *unassigned* team responsibility slots: [Member A: computer vision and recognition], [Member B: action routing and OS integration], [Member C: desktop interface and graphics], [Member D: evaluation, testing, documentation and packaging]. These are possible divisions, **not verified individual contributions**. Insert real names and registration numbers after team confirmation.

**Evidence / visual.** `gesture_control/__init__.py` (`APP_NAME`, `APP_TAGLINE`); `assets/logo_light.png`, `assets/logo_dark.png`, `assets/icon.png`, `assets/icon.ico`; `LICENSE`. Use the logo and `docs/presentation_evidence/light_workspace.png` (camera off). **Viva:** *Is it a website?* No. The main product is a Python/PySide6 desktop application; its landing page is separate. **Status:** name, tagline, entry point, assets **Implemented and verified**; target-user benefit is a design aim, not a measured outcome; team credits require confirmation.

**Upgrade emphasis.** Present this as a BS Computer Science semester 5 CS-337 HCI and Computer Graphics project. The three engineering contributions are directional command selection, timed gesture sequences and interactive projection. Distinguish inherited action steps from the new pose-sequence recognizer. See [contribution boundaries](docs/CONTRIBUTIONS.md).

**Problem and scope.** A presenter away from the keyboard may want to change media, switch desktops or point without returning to the desk. A webcam can supply that control when the user can keep a hand visible and hold intentional poses. Treat independence, speed and reduced effort as goals to evaluate.

**Team fields per contributor** [Name] / [Registration number] / [Responsibility] / [Change and test they can explain]. Confirm roles before assigning credit. Preserve the upstream attribution separately.

## Slide 2 — Features and Constraints

**Suggested slide content.** Seven primary tabs (Workspace, Gesture Lab, Command Wheel, Macro Studio, Applications, Practice, Settings) plus Calibration, Permissions, and Gesture Guide under Tools. The webcam is required for live gestures. Built-in actions, custom poses, app-aware mappings, and a safety pause are available.

| Feature and user interaction | Benefit and implementation status | Source |
|---|---|---|
| Air mouse: hold pointing pose, move index finger | Touchless pointer; **Implemented and verified** in code | `actions.py` `CursorController`, `ActionMapper`; `profile.py` `BUILTINS` |
| Pinch click/drag; raise middle finger for double-click while in pointer mode | Direct selection/manipulation; **Implemented and verified** in code, hardware quality unmeasured | `actions.py` `CursorController._update_button`, `_update_pointer` |
| Scrolling | **Not implemented** as a gesture control; no scroll method in `OSController` or binding | `os_control.py` `OSController`; `profile.py` |
| Fist toggles playback. Quick open-palm right/left swipes select next/previous track. Upright peace selects next desktop and a peace tilted left more than 15 degrees selects previous. | Hands-free media and navigation; **Implemented and verified** in code | `profile.py` `default_bindings`; `steps.py` `SYSTEM_ACTIONS`; `stability.py` `SwipeDetector` |
| Pinch with other fingers up enters volume mode; pinch distance adjusts level | Continuous volume control; **Implemented and verified** in code | `actions.py` `VolumeSession`, `ActionMapper` |
| Ready-made or recorded custom poses, names, action steps, enabled state, hold/cooldown | User personalization; **Implemented and verified** | `custom_gestures.py`; `gui/wizard.py` `GestureWizard`; `profile.py` `CustomGesture` |
| Application list, scope selection, per-app overrides | Context-specific mappings; **Implemented and verified** | `app_watch.py`; `router.py` `ProfileRouter`; `gui/page_apps.py` |
| Two-phase pinch calibration | Adjusts pinch/volume thresholds; **Implemented and verified** | `gui/page_calibration.py` `CalibrationPage`; `calibrate.py` `compute_calibration`; `config.py` `load_config` |
| Practice camera, recognition feedback and pointer target drill | Rehearsal without OS actions via dry-run controller; **Implemented and verified** | `gui/page_practice.py`; `gui/state.py` `EngineController._make_engine`; `os_control.py` `DryRunController` |
| Gesture guide and geometric illustrations | Instructions at point of use; **Implemented and verified** | `gui/page_system.py` `GestureGuidePage`; `gui/illustrations.py` |
| Immediate light/dark switching saved in profile | Visual preference; **Implemented and verified** | `gui/theme.py`; `gui/main_window.py` `toggle_theme`; `profile.py` |
| Explicit capability switches; mini camera; global Ctrl+Alt+G pause and UI Pause | Limits actions and provides recovery; **Implemented and verified** in code, global hotkey availability depends on host | `profile.py` `PERMISSIONS`; `gui/page_system.py` `PermissionsPage`; `gui/mini_view.py`; `engine.py` `start_pause_hotkey` |

**Presenter detail / constraints.** Current first-party release and instructions target Windows. The source has macOS/Linux branches for shortcuts and volume, but cross-platform GUI operation and packaging were **not verified**. A working webcam, camera access, reasonably lit unobstructed hand, MediaPipe model file, and enough CPU for real-time inference are needed. `config.py` defaults to 640×480 camera and 30 target FPS; these are settings, **not measured performance**. A gesture may be delayed by hold frames, camera latency, and inference. Some controls require explicit permissions. The Gesture Guide in `gui/page_system.py` suggests about 30–80 cm from the camera as troubleshooting guidance, but this is not a measured supported range.

**Visual / viva.** Use `light_workspace.png`, `light_gestures.png`, `light_applications.png`, `light_practice.png`. *Does it scroll?* No dedicated gesture scrolling exists. *Can a gesture trigger an arbitrary sequence?* The editor supports typed action steps, with validation and permission checks. **Status.** The listed code paths are **Implemented and verified** where indicated. No live recognition accuracy is established.

**Three additions for the slide.** Implemented and verified in software. Human performance remains unmeasured.

| Interaction | Use and constraints | Evidence |
|---|---|---|
| Command Wheel | Opt in, raise index + middle + ring or use Ctrl+Alt+W with the hand visible. Move palm, confirm with volume pinch, cancel with fist or Esc. Four to eight editable sectors reduce menu traversal. | `interaction.py` sector, Interaction.update and `gui/spatial.py` Dial. Show light_wheel.png. |
| Macro Studio | Connect 1-12 pose events to 1-32 steps. A first pose reserves control. Scope, timing, dry run, cancellation and permission checks protect repeated workflows. | `gui/workflows.py` Workflow, Studio and `steps.py` StepRunner. Show dark_unsaved_draft.png. |
| Spatial view | Choose camera, 3D or split. Drag to orbit, scroll to zoom, reset and switch projection. It visualizes the pre-existing world sample. | `gui/spatial.py` Inspector, Hand and project. Show light_recorded_thumb_fixture.png with the recorded-data caption. |

**Viva. Why require confirmation?** Crossing a sector is common during movement. Only a new stable confirm pose after selection dispatches its action.

**Operating details for a demonstration**

| What to demonstrate | How it works and why it matters | Verification and source |
|---|---|---|
| Launchers | Thumbs up opens File Explorer on Windows. Thumbs down opens Google. Change the targets before a demonstration if needed. | Implemented and verified. `profile.default_bindings`, `custom_gestures.ready_pose_of` |
| Mode boundaries | Fist or open palm exits pointing. Fist, point or peace exits volume. Volume follows the pinch only after it reaches or crosses the current level, reducing jumps. | Implemented and verified. `ActionMapper._update_pointer`, `_update_volume`, `VolumeSession.update` |
| Rehearsal | Stop real tracking first. Start the Practice camera for simulated output and pointer targets. Switching to the page during active control displays a warning and leaves that existing session active. | Implemented and verified. `PracticePage._on_engine_state`, `EngineController.start` |
| Background use | Enable preview and pinning, then minimize. The corner widget uses the shared live signal, caption and screen map. Tray controls start, stop, pause and quit. Closing may keep tracking active. | Implemented and verified in `MainWindow._sync_mini_view`, `closeEvent`, `setup_tray` and `MiniCameraView.show_live`. Live placement remains untested. |
| Preferences | Select camera, swipe distance, theme, pinning and startup. Revoking camera permission stops tracking. Windows privacy settings still govern access. | Implemented and verified. `gui/page_system.py` SettingsPage, PermissionsPage.remove, `shell_integration.set_start_with_windows` |
| Scope and CLI | Connect an open program or browse to it, then override a gesture. The separate CLI constructs default bindings and supports dry run or calibration. It does not load the GUI mapping profile. | Implemented and verified. `gui/page_apps.py` AppsPage and AppOverridesDialog, `router.ProfileRouter.steps_for`, `main.run` |

**Constraints.** One configured hand and a primary-screen cursor. No minimum processor, GPU, RAM, guaranteed latency or validated lighting range was established. Windows is the single packaged and CI target. Other platforms have partial code paths.

## Slide 3 — Technology Stack, APIs and Libraries

**Suggested slide content.** NumPy and QPainter now provide interactive 3D projection. Python orchestrates local camera inference, geometric recognition, Qt desktop UI, and operating-system input. The model is pretrained; the application itself does not train a neural network.

**Presenter detail.** Exact direct version pins are in the stack table at the end. `mediapipe.tasks.vision.HandLandmarker` loads `models/hand_landmarker.task`; `scripts/download_model.py` fetches the model once from Google's model storage and checks its SHA-256. `cv2` acquires and preprocesses frames; NumPy handles landmark vectors, distances, angles, medians and thresholds. PySide6 Essentials provides Qt Widgets, signals/slots, palettes, QPainter and vector drawings. `pynput` generates keyboard/mouse input and listens for the pause shortcut. `psutil` assists process identification. On Windows, `pycaw` and `comtypes` support system volume; `ctypes`/Win32 calls support DPI, foreground-window and screen integration. Standard-library `threading`, `time`, `json`, `logging`, `pathlib`, `webbrowser`, and `subprocess` support concurrency, persistence, diagnostics, and OS launch. The source includes macOS/Linux OS-control branches, but the Windows build is the verified distribution target.

**Network boundary.** Normal tracking has no application cloud/API call in the processing loop. Internet is needed for first-time model download and for user-requested opening of websites; configured URLs and external applications can themselves communicate over a network. A webcam image is not intentionally uploaded by application code. This does **not** audit MediaPipe internals or third-party software.

**References / visual.** `requirements.txt`, `requirements-dev.txt`, `detection.py` `HandDetector`, `capture.py` `CameraStream`, `gui/theme.py` `ThemeManager`, `gui/illustrations.py`, `os_control.py` `SystemController`, `app_watch.py`. Diagram: technology layers from camera to model, rules, Qt and OS. **Viva:** *Is OpenCV the recognizer?* No; OpenCV captures/preprocesses images, MediaPipe estimates landmarks, and application rules classify gestures. **Status:** dependency names/versions and imports **Implemented and verified**; third-party internals **Documented but not verified**.

**Added techniques, same dependencies.** NumPy performs rotation and projection calculations. QPainter draws the overlay and hand. Python dataclasses, threading.Event and JSON support workflow state, cancellation and persistence. On Windows the volume worker obtains a COM endpoint on its own thread (`os_control.SystemController.workflow_volume`). The 3D widget uses QPainter without an added OpenGL dependency. Show the runtime diagram. **Viva. Why software projection?** Only 21 points and a small fixed edge list require transformation. Hardware performance still needs measurement.

**Viva. Can it run offline?** Yes for tracking once the dependencies and verified task file are present. The application loads a pretrained bundle. Its source does not document the model's internal training history or dataset. External application and browser commands have separate network behavior.

## Slide 4 — Project Pipeline and System Architecture

**Suggested slide content.** Webcam → OpenCV frames → MediaPipe 21-point hand → geometry and optional custom match → interaction arbitration and mode → active-app and permission routing → desktop action → visual feedback.

**Detailed pipeline (actual order).** `EngineController.start` checks camera permission and creates a daemon engine thread. `GestureEngine.run` initializes `HandDetector`, then `CameraStream` in a separate capture thread. `capture.preprocess` mirrors and optionally rescales camera frames and converts BGR to RGB. MediaPipe detects up to one hand and returns image/world landmarks, handedness and score (`HandDetector.detect`). One Euro filters smooth landmark coordinates. `GestureRecognizer.recognize` uses world joint angles and image cross-checks, palm-normalized distances, a pinch hysteresis threshold, and tilt to return a pose reading. In `GestureEngine._recognize`, ready-made rule poses or recorded custom vectors may replace an eligible base label. The engine consumes inhibited sampling, then arbitrates wheel and sequence events while idle. For ordinary readings, `ActionMapper.update` applies mode transitions, hold/stability, swipe detection, cooldown and no-hand exit. At firing time, `ProfileRouter` checks enabled binding, foreground application scope/override and permissions; `StepRunner` checks all required permissions before executing a sequence and again between worker steps. `SystemController` sends mouse/keyboard/volume/launch actions. `Overlay` draws landmarks/status on frame; `EngineController` emits throttled Qt signals for camera and inspector. In Practice, `DryRunController` receives actions instead. The order is **not** a single rigid chain: smoothing is before classification, while profile and permission checks occur during action routing, after candidate gesture recognition.

```mermaid
flowchart LR
  Camera[Webcam] --> Capture[OpenCV CameraStream capture thread]
  Capture --> Detector[MediaPipe HandLandmarker with 21 landmarks]
  Detector --> Rules[One Euro smoothing + geometry rules]
  Rules --> Custom[Ready pose rules / custom template matcher]
  Custom --> Gate{Interaction coordinator}
  Gate -->|Wheel or sequence| Router
  Detector --> Spatial[Latest XYZ snapshot and Qt projection]
  Gate -->|Ordinary input| Mapper[ActionMapper modes, hold, swipes, cooldown]
  Mapper --> Router[ProfileRouter foreground app + permissions]
  Router --> Steps[StepRunner]
  Steps --> OS[SystemController / DryRunController]
  Detector --> Overlay[OpenCV frame overlay]
  Mapper --> Overlay
  Overlay --> Signals[Qt signals]
  Signals --> UI[PySide6 workspace / practice / mini view]
  UI --> State[AppState / EngineController]
  State --> Detector
  State --> Gate
  Mapper -->|Authorized continuous control| OS
```

```mermaid
flowchart TD
  Frame[Frame received] --> Hand{Hand found?}
  Hand -- No --> Lost[Loss handling and mode release]
  Hand -- Yes --> Landmarks[World/image landmarks]
  Landmarks --> Fingers[Angles, lengths, pinch ratio, tilt]
  Fingers --> Builtin[Classify fist, palm, peace, pointer, pinch or NONE]
  Builtin --> Candidate{Eligible for custom/ready pose?}
  Candidate -- Yes --> Match[Rule pose or nearest template under threshold]
  Candidate -- No --> Gate{Exclusive interaction?}
  Match --> Gate
  Gate -- No --> Stable[Stability and mode logic]
  Gate -- Yes --> Tool[Wheel or macro FSM]
  Tool -->|Pending or cancelled| Feedback
  Tool -->|Confirmed or matched| Allowed
  Stable --> Allowed{Enabled, scope, permission, hold, cooldown?}
  Allowed -- Yes --> Execute[Action / dry run]
  Allowed -- No --> Feedback[Status or no action]
  Execute --> Feedback
  Lost --> Feedback
```

**Graphics and safety.** `overlay.py` draws points/lines and HUD on live OpenCV frames; `gui/illustrations.py` uses antialiased QPainter geometry on a shared 100×100 grid. `gui/icons.py` provides outline icons. `actions.screen_fraction` maps normalized camera fingertip position to the active screen region; `CursorController` applies One Euro smoothing. `gui/mini_view.py` renders a small screen map. Camera capture drops oldest frames rather than building lag; detection can skip frames; UI preview is capped near 15 FPS while stats are emitted every 0.2 s. On lost hand, mode exit or shutdown, mouse button is released. Invalid poses return `Gesture.NONE`; invalid steps are validated and rejected; engine errors are logged and emitted to UI. **References:** all classes named above. **Visual:** use a real camera overlay only after a live capture; static evidence folder contains no live hand. **Viva:** *Why use two threads?* Capture continues while processing/UI work proceeds. **Status:** pipeline and code paths **Implemented and verified**; latency/throughput under hardware **Documented but not verified**.

**Presenter walkthrough.** Use the [runtime diagram](docs/presentation_evidence/diagrams.md). One webcam feeds both controls and graphics. In `interaction.sector`, use atan2(aspect times horizontal displacement, negative vertical displacement) to count clockwise from twelve. Ignore the central radius. Hold the old choice within 0.58 sector widths. In `Sequence.feed`, compare a four-reading pose event against valid prefixes. Retain a shorter completed candidate while waiting for a longer one. A wrong continuation resets the chain. A timeout can select the shorter completion. Only one worker launches after checks.

**Graphics viva. What makes the display 3D?** The centered XYZ data undergoes Rz Ry Rx rotations, normalization, optional perspective 4/(4+z), zoom and viewport translation. Far-to-near line and joint painting approximates occlusion. Translation of the whole hand is removed. See [equations](docs/COMPUTER_GRAPHICS.md) and dark_split.png. The Qt timer consumes a single latest snapshot, so slow painting cannot create an unbounded 3D queue.

**Timing and rendering details**

1. `capture.CameraStream.start` opens the camera and launches the read loop. Windows auto mode selects DirectShow. Capture requests 640 by 480 at 30 FPS with five warm-up reads. The frame deque holds two and drops the oldest on overflow. After 30 consecutive read failures the capture loop attempts reopening with a one-second delay. `detect_every_n` defaults to 1.
2. `detection.HandDetector.detect` uses VIDEO mode with strictly increasing millisecond timestamps. `HandData` holds raw image coordinates, smoothed image landmarks and smoothed world XYZ. `GestureEngine._recognize` normally checks ready/custom poses only while idle and when the base label is NONE or disabled. User ready poses take priority, then recorded templates, then built-in thumb commands. The sampler collects observations separately.
3. `stability.GestureStabilizer` counts consecutive readings. Ordinary fist and peace default to six, point and volume to eight. Five NONE observations release a stable pose. At 30 readings per second, eight readings occupy roughly 0.27 seconds of frame budget. Actual response also depends on processing and movement. `SwipeDetector` uses a 0.35 s window, at least four samples, 60% open readings, horizontal travel of 22% frame width by default and vertical travel no more than 60% of horizontal. It suppresses the return stroke.
4. A mode exit blocks immediate ordinary re-entry for 0.8 s. Gaps longer than 0.4 s clear tracking state in the ordinary path. Wheel and pending sequences cancel on loss. A failed worker step stops later steps. Invalid recordings show guidance. Settings save via temporary replacement and unreadable profiles have a backup path.
5. `actions.screen_fraction` clips u = (x - 0.20)/0.60 and v = (y - 0.15)/0.55 into [0,1]. The raw index fingertip drives this path. Filtered fractions scale by screen width and height minus one. The One Euro cutoff rises with the magnitude of filtered velocity, smoothing slow motion while limiting lag during fast movement. The cursor dead zone is 1.5 pixels. A two-reading pinch can press the mouse. A freeze around the click and a 40-pixel drag threshold limit incidental motion.
6. `Overlay._draw_hand` uses image-scaled points, antialiased OpenCV lines and filled circles with fingertip feedback. `gui/illustrations.py` draws segmented poses and timed keyframes. The recorder can save an outline. The 3D renderer takes the latest copied world sample via a 40 ms Qt timer and clears stale input after 0.6 s. Polling frequency differs from camera throughput.
7. `EngineController` copies edited profiles for application between frames. Capture, recognition and Qt painting have distinct threads. `StepRunner` runs multi-step or explicitly background workflows in a cancellable worker. A single ordinary instant shortcut can run inline. Qt signals carry preview images and stats.

**Viva. Can the wheel confirm and click simultaneously?** Wheel input consumes its frames ahead of ordinary mapping. A neutral release guard follows dispatch. The worker rejects overlapping runs, although real OS focus can still change between ordered steps.

## Slide 5 — Intelligence Type and Extent of Intelligence

**Suggested slide content.** The system combines a pretrained hand-landmark model with explainable geometry rules and user-selected templates. Its app-aware mapping is contextual; it does not continuously learn from user history.

| Intelligence type | Evidence-based assessment |
|---|---|
| Predictive | **Partially implemented:** pretrained MediaPipe infers 21 hand landmarks from an image. The app then classifies with explicit geometric rules. It does not predict future actions. |
| Adaptive | **Partially implemented** through deliberate calibration and pose enrollment. There is no automatic learning. |
| Context-aware | **Implemented and verified:** `ForegroundWatcher` and `ProfileRouter` change allowed or mapped steps by active application, mode and permissions. |
| Emotional | **Not implemented:** no emotion model, affect sensing, or emotion-based decisions. `eye_tracking_test.py` is a separate experimental face/iris script and is not imported by the app. |

**Presenter detail.** MediaPipe supplies pretrained landmark estimates and a handedness category score; `detection.py` passes configured confidence thresholds. `recognizer.py` computes joint angles, finger states, palm-scaled distances, pinch hysteresis and hand tilt. `custom_gestures.py` builds a median vector from a short recording, rejects unstable or conflicting recordings, and picks the nearest saved vector only within its threshold. Ready-made poses are rules, not trained templates. `calibrate.compute_calibration` derives pinch/volume values from touch/spread samples and saves JSON; it does not update MediaPipe weights. There is no training loop.

**Three concrete examples.** (1) A pointing hand moves the cursor; a pinch in pointer mode becomes click/drag, but a pinch with other fingers raised enters volume mode (`recognizer.py`, `actions.py`). (2) The same peace sign can execute a different ordered action list when an application-specific override is active (`router.py`, `profile.py`). (3) A user-recorded unique pose is matched by distance to a stored vector; an overly similar recording is rejected (`custom_gestures.py`). **Visual:** light_custom_gesture.png and the rule table below. **Viva:** *Does it learn by itself?* No. Model inference is pretrained; personalization is explicit recording/calibration/configuration. **Status:** examples and code mechanisms **Implemented and verified**; automatic learning **Not implemented**.

**What the intelligence actually computes**

| Mechanism | Evidence and interpretation |
|---|---|
| Inference | `DetectionConfig` sets detection confidence to 0.60, presence to 0.50 and tracking to 0.50. `HandDetector.detect` takes `category.score` from `result.handedness[0][0]`. It does not measure gesture accuracy or certainty of user intent. There is no future-action forecast. |
| Geometry | `GestureRecognizer._finger_state` checks index through little fingers using 3D joint angles and tip position. PIP, DIP and MCP extension cutoffs default to 140, 125 and 125 degrees. A PIP angle at or below 115 supports a curled finger. A decisive aspect-corrected image test can override the 3D result. Ambiguity can yield UNCERTAIN. |
| Hysteresis | Thumb-tip to index-tip distance divided by wrist to middle-knuckle distance gives a dimensionless ratio. Pinch engages below 0.28 and stays active until the ratio reaches 0.42 by default. A tucked fist has priority in `classify`. The remaining fingers distinguish a volume pinch from a pointer pinch. |
| Template matching | `custom_gestures.pose_features` builds 13 numbers from four weighted finger states, one normalized thumb extension, four adjacent fingertip distances and two 2D direction vectors. `build_template` needs at least 20 samples. The template is the componentwise median. Spread is the 90th percentile of Euclidean distances to that median. Spread above 1.2 is rejected. The threshold is max(0.9, 1.5 times spread). Conflicts with enabled defaults or existing templates can reject a recording. `CustomMatcher.match` tests the closest vector against its own threshold. This is explicit enrollment. |
| Calibration | The user shows touch and spread poses with at least 20 readings each. In `calibrate.compute_calibration`, T is the 90th percentile touch ratio and S the median spread. Reject S below 2T. Set onset to 1.2T, release to the smaller of 1.5 times onset and (onset + S)/2, volume minimum to release and maximum to 0.95S. `config.load_config` reads these rounded values at startup. |
| Context | `ForegroundWatcher.current` identifies the Windows foreground executable. `ProfileRouter` can block disabled apps, restrict to connected apps or prefer an override. Program focus changes behavior without changing classification. The One Euro filter adjusts to speed within a session. Neither mechanism learns a persistent user model. |

**Viva. Which part gets better with use?** A user can deliberately improve the setup by recording a clearer template, adjusting a mapping or recalibrating. Ordinary use does not update the model, fit thresholds, save training labels or learn preferences. Manual personalization is **Implemented and verified**. Automatic learning is **Not implemented**. Use light_custom_gesture.png and light_calibration.png to show the distinction.

## Slide 6 — Accessibility, Inclusivity and HCI Principles

**Suggested slide content.** Radial targeting and illustrated sequence rehearsal add direct manipulation and recognition cues. The interface keeps live status visible, places a large camera viewport beside an inspector, teaches poses with diagrams, and offers Practice and Pause before real actions. These are implemented design choices; a validated accessibility outcome has not been measured.

**Nielsen's ten heuristics applied to SMKGestura**

| Heuristic | Concrete evidence | Limit to test |
|---|---|---|
| 1. Visibility of system status | `MainWindow._on_state` and `DashboardPage._on_stats` show camera state, pause, tracking and FPS. | Can users distinguish tracking from active desktop output? |
| 2. Match with the real world | `Dial.paintEvent` maps upward movement to the top sector. `GestureGuidePage` shows the pose beside its instructions. | Does mirroring confuse left and right? |
| 3. User control and freedom | Stop, pause, Esc cancellation and `GesturesPage._undo_delete` offer recovery. | Delivered keyboard input cannot be recalled. |
| 4. Consistency and standards | Shared `widgets.py`, `theme.py`, `icons.py` and `StepEditor` preserve labels and action controls. | Check icon recognition at narrow widths. |
| 5. Error prevention | `Interaction.update` requires a deliberate confirmation. `build_template` rejects unstable and overlapping recordings. | Count unintended confirmations and false rejections. |
| 6. Recognition rather than recall | Search, illustrated rows, ready-pose choices and the next expected macro pose remain visible. | Can a novice reproduce a gesture without memorizing it? |
| 7. Flexibility and efficiency | `AppOverridesDialog`, configurable timing and shortcuts support different workflows. | Check whether sequence prefixes conflict with familiar actions. |
| 8. Aesthetic and minimalist design | The camera dominates the Workspace. One row groups each gesture and optional Details. | Test scanning time on larger libraries. |
| 9. Error diagnosis and recovery | `CalibrationPage` describes poor measurements. `EngineController.failed` reports startup errors. Users can reset calibration. | Can people recover from a denied camera permission unaided? |
| 10. Help and documentation | `GestureGuidePage`, animated diagrams, Practice and README explain use. | Check how quickly users find help under Tools. |

**Design hypotheses.** Fitts's Law predicts that short travel and broad sectors may ease selection. The center dead zone and confirmation add time, so compare selection time and mistakes. Hick's Law motivates limiting the wheel to four through eight commands and keeping occasional tools outside the seven tabs. Gestalt proximity groups each pose with its action. Aligned rows, the dominant viewport and the narrow inspector establish hierarchy. The highlighted sector, action caption, toggle state and active tab signal available actions and results. Search and illustrated rehearsal reduce reliance on memory. Pose cards support Enter and Space. Keyboard orbit controls offer an alternative to dragging. Adjustable gaps can help slower movements. Holding three fingers or sustaining a pinch can still exclude some users. No evidence establishes that users participated in the design process.

**Measured interface evidence.** At 1240 by 820 logical pixels in a temporary Windows Qt profile, Start tracking measured 129 by 36 and Pause measured 83 by 36 in both themes. The theme prefers Inter and falls back to Segoe UI, with 13 px body and 20 px page-title tokens. The following ratios use linearized sRGB relative luminance and (lighter + 0.05)/(darker + 0.05) from `gui/theme.py`. They describe token pairs, not every rendered state.

| Pair | Light | Dark |
|---|---|---|
| Main ink on surface | #171717 on #FFFFFF, 17.93 to 1 | #F5F5F5 on #222222, 14.59 to 1 |
| Secondary ink on surface | #5F5F5F on #FFFFFF, 6.39 to 1 | #CFCFCF on #222222, 10.21 to 1 |
| Dark ink on Cyber Lime | #171717 on #B8F34B, 13.63 to 1 | Same pair, 13.63 to 1 |

Inspect focus, disabled states, text scaling, glare and screen-reader navigation with users before making accessibility claims.

**Evaluation.** `docs/HCI_EVALUATION.md` records a code review and explicitly says human usability and live camera evaluation remain pending. No verified SUS score, participant count, task time, error rate or recognition accuracy is present. Proposed study: recruit users with varied hand sizes, skin tones, motor abilities and experience; obtain consent; complete pointer, volume, custom-gesture and app-profile tasks under varied lighting; record task completion/time, false activations, gesture recognition precision/recall, fatigue rating and SUS; report sample size and confidence intervals. **References / visuals:** `docs/HCI_EVALUATION.md`, `docs/presentation_evidence/light_gestures.png`, `dark_settings.png`, `light_practice.png`. **Viva:** *Is it accessible to everyone?* No such claim is supported; design provisions exist, but inclusive user testing remains. **Status:** interface features **Implemented and verified**; effectiveness **Documented but not verified**; proposed study **Proposed future enhancement**.

**Study design.** Compare four and eight sectors under counterbalanced order. Time from wheel appearance to selection, count wrong activations, record completed macro sequences per start and allow breaks. Hysteresis limits boundary changes. A larger angular target is a Fitts hypothesis and fewer alternatives a Hick hypothesis. Measure both. [Participant form and SUS](docs/HCI_EVALUATION.md) supplies nine tasks. Show dark_wheel.png and light_practice.png.

**How to measure.** Counterbalance order, keep practice duration constant, record camera, lighting and scaling, and provide breaks or withdrawal. For each attempted task record unassisted completion, assistance, errors, elapsed seconds and discomfort. Separate wrong labels from false activations during rest. Pair intended labels with observed outputs under consent, count misses and report sample sizes. Score complete SUS questionnaires by subtracting 1 from odd items and subtracting even items from 5, then multiply the sum by 2.5. Report that score separately from task accuracy. This is a proposed evaluation and has no participant results.

## Slide 7 — Ethical and Privacy Concerns

**Suggested slide content.** Automation can act on the wrong window. Camera processing is local in the app’s normal pipeline, but the software can control the desktop and stores settings, templates and diagnostics. Permissions, Practice, cooldowns and Pause reduce risk; users still need to trust the camera environment and action mappings.

| Concern | Current mitigation and remaining concern |
|---|---|
| Webcam and bystanders | `CameraStream` reads frames into memory, `HandDetector` processes locally, and normal code has no frame-upload or recording call. Preview may expose surroundings on the screen; third-party library internals were not audited. |
| Local data | `profile.py` writes `user_data/settings.json` with preferences, permissions, custom feature templates/landmark outlines and app overrides; calibration writes `calibration.json`; `main_window.py` writes `user_data/app.log`. Local files still need OS account protection. |
| Diagnostic privacy | `steps.describe_outcome` replaces typed text with “Type text” in logs. Other action names, failures and foreground-app context may still reveal activity; review logs before sharing. |
| Accidental actions | Recognition errors can send keys, click or launch apps. Hold/cooldown, app scope, all-or-nothing step permission checks, Practice dry run, UI pause and global shortcut reduce risk. Global shortcut can fail to register (`engine.start_pause_hotkey`); visual pause remains. |
| Consent and permissions | Capability switches exist, with camera/mouse/keyboard/volume/app/web permissions on by default and typing/startup off by default (`profile.py` `PERMISSIONS`). The in-app switch is an application policy, not the operating system’s webcam consent dialog. |
| Bias and fatigue | Landmark quality can vary by lighting, occlusion, camera, hands and mobility. No demographic fairness study or fatigue study was found. Offer alternate input and breaks. |
| Third-party/license | `requirements.txt` pins libraries; model is downloaded from Google storage; `LICENSE` is MIT, Copyright (c) 2026 Agni-glitch. Preserve notices in distribution (`scripts/third_party_notices.py`). |

**Presenter detail.** A user-configured URL action opens a website, which may transmit data through the browser; the app itself does not upload camera frames as part of that action. `eye_tracking_test.py` is standalone and does not establish gaze processing in SMKGestura. **References:** `capture.py`, `detection.py`, `profile.py` `save_profile`, `steps.py` `describe_outcome`/`StepRunner`, `router.py`, `engine.py`, `gui/state.py`, `LICENSE`. **Visual:** permissions screenshot and privacy data-flow diagram. **Viva:** *Are frames recorded?* No normal recording path was found; recorded custom gestures store numeric shape features and a representative outline, not a video. **Status:** inspected code paths **Implemented and verified**; full third-party privacy assurance **Documented but not verified**.

**Specific risk.** New profile fields may include plaintext typed actions, URLs, executable names and macro sequences. A local synchronized folder may have its own backup policy. Stop remaining steps with Esc or pause. Already delivered input may persist. **Viva. Is permission enough?** No. A target can lose focus during a delay. Prefer simulation and trusted actions. Show light_permissions.png.

**Implementation boundaries for the ethics discussion**

- `gui/main_window._setup_logging` rotates `user_data/app.log` at 500,000 bytes with one backup. `DryRunController` can log full URLs, paths and key names. Typed content is reduced to a length in its dry-run log, but configured text remains in the profile. The UI's activity filter does not remove information already written by the file logger.
- `AppState.save` and `profile.save_profile` persist readable JSON with settings, bindings, application names and executable identifiers. `CaptureDialog` samples feature vectors and landmark outlines. `ForegroundWatcher` looks up the foreground process. No general timeline of every foreground change was identified. Information can still leak through screen sharing, logs, device backups and sync.
- `ProfileRouter.scope_block` allows the application's own window and an unresolved foreground identity. `ActionMapper._enter_mode` checks continuous-mode permission on entry. One-shot steps and worker steps have separate checks. Do not describe these controls as a system-wide security boundary or promise every frame rechecks access. The CLI uses its own defaults.
- Ctrl+Alt+G inhibits controls. Stop tracking or quit to stop video capture. Pausing and minimizing alone are not camera-off controls. The screenshot keyboard action is separate from webcam video recording. A network traffic audit of third-party binaries has not been performed.

**Viva. What does local processing protect?** The inspected recognition path has no application video upload. Local stored data, the visible preview and user-configured external actions need their own safeguards.

## Slide 8 — Future Evolution and Learning

**Suggested slide content.** Future work could explore user-corrected labels, additional hand poses and sensitivity suggestions. Eye gaze, voice and multimodal input are ideas, not current capabilities.

**Technical proposal.** `GestureEngine` could collect a small local, opt-in history of feature vectors, predicted label, user correction and context. A candidate personalization service could compare this history to `custom_gestures.py` templates, suggest a threshold change or new gesture, and require user approval before changing `Profile`. A conflict detector could reuse `build_template` checks. `CursorController` could tune One Euro cutoff/active region from observed aiming performance, with reset and bounds. `ProfileRouter` could suggest app overrides after repeated explicit remaps. A future face/eye model or speech recognizer could feed separate consented signals into `ActionMapper`; `eye_tracking_test.py` is an isolated experiment, not an integrated feature. Always keep local storage, retention controls, opt-out and dry-run testing.

```mermaid
flowchart LR
  Use[Opt-in use and correction] --> Local[Local feature/error log]
  Local --> Analyze[Compute confusion and candidate thresholds]
  Analyze --> Suggest[Show explanation and preview]
  Suggest --> Approve{User approves?}
  Approve -- Yes --> Profile[Versioned profile update]
  Approve -- No --> Discard[Discard candidate]
  Profile --> Practice[Safe practice validation]
  Practice --> Use
```

**References / visual.** Existing extension points: `custom_gestures.py` `pose_features`, `build_template`; `profile.py` `Profile`; `actions.py` `CursorController`; `router.py` `ProfileRouter`; `gui/page_practice.py`. Visual: this diagram, clearly marked future. **Viva:** *Would a model need to be retrained?* A modest personalized template/threshold system could be added without neural retraining; gaze/voice would need separate models and consent. **Status:** all proposals **Proposed future enhancement**; automatic history-based learning, eye gaze and voice **Not implemented** today.

**Possible evaluation.** Future work could compare held-out sessions before proposing a custom matcher threshold, adapt pointer smoothing from controlled stationary trials, or suggest per-app bindings after explicit opt-in. Do not imply that continuous background monitoring, automatic retraining or another input modality is present. **Viva. What would justify a change?** Fewer errors on fresh comparable trials without more unintended activations or unacceptable delay.

**Specific proposed extensions.** Compare repeatable errors across separate sessions before suggesting a replacement for an often-confused pose. Let the user preview the alternate gesture from the unused ready-pose list. Limit changes in cursor gain and measure overshoot and unintended clicks on fresh targets. Offer an optional smaller interaction region and rest reminders to reduce reach. Require explicit approval, a prior-settings snapshot and rollback. A future multimodal controller could use gaze for target selection, a hand pose for confirmation and speech for navigation. It would need separate sensor consent, a conflict-resolution rule and an accessible cancel control. No such fusion is present.

## Slide 9 — Limitations of Our Work

**Suggested slide content.** Current limits are camera visibility, rule-based ambiguity, latency/fatigue, Windows-first release, and lack of human evaluation data. The app does not self-train or combine gaze/voice inputs.

| Category | Verified or defensible limitation | Possible next step |
|---|---|---|
| Technical | HandLandmarker depends on a visible hand; lighting, occlusion, field of view and camera quality can degrade landmarks. 640×480 and 30 FPS are defaults, not guarantees. Inference and hold frames add latency. | Benchmark multiple webcams/light levels; report frame latency and recognition metrics; tune sampling. |
| Technical | One hand is configured; similar finger states and world/image disagreement can cause ambiguity. | Better confidence handling, richer pose features and user-tested thresholds. |
| Platform | Windows EXE is the packaged target. macOS/Linux control branches exist but are not demonstrated here. | Test and package per platform, including permission behavior. |
| Usability | Midair movement can fatigue arm/hand; no observed task-time or SUS study is available. | Short gestures, rest prompts and study sessions measuring fatigue. |
| Accessibility | Gestures may be unusable for people unable to hold required poses; a full contrast and screen-reader audit is pending. | Alternative input and adaptable gestures; test with diverse participants. |
| Intelligence | Built-in recognition uses fixed geometry rules; custom templates are static after recording. No online learning, gaze or voice integration. | Opt-in local adaptation and multimodal research. |
| Safety | False positives can trigger desktop actions; shortcut registration can fail. | Improve confirmation for high-impact user-defined actions; test pause recovery across environments. |

**Presenter detail.** These are engineering and evaluation limits, not measured failure rates. The current checkout contains no verified recognition accuracy percentage. Do not claim eye gaze: `eye_tracking_test.py` is a standalone test script and is not imported from `app.pyw` or `GestureEngine`. **References / visual:** `detection.py`, `recognizer.py`, `actions.py`, `custom_gestures.py`, `docs/HCI_EVALUATION.md`, `requirements.txt`, `scripts/build_exe.py`. Visual: a table separating technical, usability, accessibility, intelligence and platform risks. **Viva:** *What is the largest research gap?* Live, diverse user evaluation with objective recognition and usability measures. **Status:** architectural constraints **Implemented and verified**; their real-world severity **Documented but not verified**.

**Evidence boundary.** The Windows entry self-test passed. An earlier dry camera check documented in `docs/TESTING.md` processed 26 frames with zero hand frames and released the latest snapshot. This verifies acquisition and cleanup only. A dry replay of the recorded victory and fist poses dispatched one simulated workflow. All 38 recorded world arrays projected at three angles. This exercises geometry on known inputs. The 437 tests include 24 cases in `tests/test_interaction_upgrade.py`. Physical confirmation while minimized, real application handoffs, scaled displays, human fatigue, and recognition performance remain open. Show the hardware checklist in `docs/TESTING.md`. **Viva. Does a successful unit test prove accuracy?** No. It verifies specified behavior on controlled inputs.

**What was measured in this audit.** `.venv/Scripts/python.exe -m pytest -q --tb=short` passed all 437 tests in 29.13 s. The entry-point self-test returned OK using a blank image and local model. No live camera session was started for this audit. `tests/test_recognizer.py::test_real_hand_photos` checks all 38 stored hand cases against expected labels. They include 20 open palm, 6 pointer, 6 NONE, 4 peace and 2 fist. They contain mirrored or related views, not 38 independent participants. Pinch tests also manipulate coordinates synthetically. Do not present these assertions as a webcam accuracy percentage.

The audit separately replayed the recorded victory and fist landmarks through the engine recognizer and sequence coordinator. The dry controller received one simulated mute, a 100 ms wait and a 30% simulated volume setting. Projection returned finite coordinates for all 38 arrays at three orientations. These checks establish software behavior on those inputs. They do not estimate generalization, real OS execution or natural hand motion quality.

## Complete technology stack table

| Technology | Required version / role | Directness and code location |
|---|---|---|
| Python | 3.14.6, 64-bit Windows in this audit. CI uses 3.14. | Runtime, `app.pyw`, `config.py`, `gesture_control/` |
| MediaPipe | `1.2.0`; pretrained HandLandmarker inference | Direct; `detection.py`, `scripts/download_model.py` |
| OpenCV contrib | `5.0.0.93` except macOS `4.10.0.84`; capture/color conversion/overlay | Direct; `capture.py`, `overlay.py`, `calibrate.py` |
| NumPy | `2.2.6` <3.11; `2.4.6` on 3.11; `2.5.4` ≥3.12 | Direct; `recognizer.py`, `filters.py`, `custom_gestures.py` |
| PySide6 Essentials / Qt | 6.12.0, Qt runtime 6.12.0. Qt Widgets, signals, styles, tray, QPainter and local single-instance sockets. | Direct binding with bundled Qt. `gui/main_window.py`, `gui/spatial.py`, `gui/illustrations.py` |
| Shiboken6 | 6.12.0, Python to Qt binding support | Indirect through PySide6 Essentials. No project-specific API calls required. |
| Qt Network local IPC | Qt 6.12.0, QLocalServer and QLocalSocket signal an existing window | Bundled Qt service, `gui/main_window._claim_single_instance`. This is local communication. |
| pynput | `1.8.2`; global hotkey, keyboard and mouse | Direct; `engine.py`, `os_control.py` |
| psutil | `7.2.2`; process/app context | Direct; `app_watch.py` |
| pycaw / comtypes | `20260927` / `1.4.17`; Windows audio/COM | Direct Windows only; `os_control.py`, `gui/state.py` |
| Win32 via ctypes | Python standard library; window/screen/DPI access | Standard-library API; `app_watch.py`, `os_control.py` |
| threading, JSON, logging | Python standard library; capture/engine/step threads, profile persistence, diagnostics | Standard-library API; `capture.py`, `engine.py`, `profile.py`, `main_window.py` |
| MediaPipe model | Hand Landmarker float16 artifact revision 1. Local SHA-256 matched the pinned value. | Required pretrained asset. `models/hand_landmarker.task`, `scripts/download_model.py`, `detection.HandDetector` |
| pytest / ruff | `9.2.0` / `0.17.3`; testing/linting | Direct development-only; `requirements-dev.txt` |
| PyInstaller / Pillow | `6.22.3` / `13.0.0`; packaging/icon generation | Direct development-only; `scripts/build_exe.py`, `scripts/make_icon.py` |

The installed Windows package versions were read from the active virtual environment, including NumPy 2.5.4 and OpenCV contrib 5.0.0.93. Other platform pins are alternatives in `requirements.txt`. Qt's runtime version was checked with `qVersion()`. `requirements-dev.txt` supplies the developer tools. The table covers direct dependencies and material runtime layers. It is not a complete software bill of materials.

**Other APIs and algorithms.** Python 3.14 standard-library `time.monotonic` provides durations, `pathlib` handles paths, `logging.handlers` rotates diagnostics, `subprocess` and `webbrowser` support OS operations. Windows uses `GetForegroundWindow`, process IDs, screen metrics and system consent/shortcut utilities in `app_watch.py`, `os_control.py` and `shell_integration.py`. The arithmetic in `filters.py`, `recognizer.py`, `custom_gestures.py`, `calibrate.py`, `interaction.py` and `gui/spatial.py` runs in Python/NumPy. It has no external inference-service dependency.

**Action vocabulary.** `steps.SYSTEM_ACTIONS` lists play/pause, mute, next/previous track, volume up/down, next/previous desktop, next/previous tab, show desktop, switch app, screenshot, copy, paste and close window. `STEP_TYPES` offers system action, shortcut, executable, URL, typed text, wait and volume level. Wait has a 30-second upper bound. Typed text needs its own permission. Percentage volume uses the volume capability. Built-in volume keys are keyboard commands.

## System architecture summary

The shared engine coordinates ordinary mappings, wheel and sequence dispatch, practice simulation and one latest 3D snapshot. See [architecture](docs/SYSTEM_ARCHITECTURE.md).

| Repository area | Responsibility and evidence |
|---|---|
| Root | `app.pyw` launches the Qt shell or self-test. `main.py` is the CLI. `config.py` defines the runtime groups. `eye_tracking_test.py` is a standalone experiment. Existing EXE and shortcut are separate build artifacts. |
| `gesture_control/` | Capture, filtering, inference, recognition, calibration, stability, routing, workflows, OS interaction and overlay. `__init__.py` provides branding and version. |
| `gesture_control/gui/` | Qt shell, pages, reusable widgets, illustrations, wizard, capture dialogs, action editors, spatial painter, mini view, controller and themes. |
| `assets/` and `models/` | Logo and icon variants plus a separately downloaded hand model. |
| `user_data/` and `calibration.json` | Runtime data. Neither user profiles nor diagnostic files are included in the presentation evidence. |
| `scripts/` and `.github/` | Model retrieval, icon and shortcut creation, screenshot review, release packaging, notices, Windows CI and tag-driven releases. |
| `tests/` | Action, filter, GUI, recognition, profile/router, timing, redesign and integration suites with `fixtures/real_hand_landmarks.npz`. |
| `docs/` | Technical explanations, HCI protocol, testing notes, provenance, diagrams and UI images. |
| Local generated folders | `.venv/` holds dependencies. `build/` and `_internal/` are packaging outputs. Cache folders are excluded from the technical evidence. |

The accompanying `tracked-files.txt` inventories all 132 Git-tracked paths at inspection. Earlier history includes 4415ecb for application updates, 7695c8a for UI work, afe3108 for README work, ec71262 and the current 4f71dc3 revision. Commit subjects alone cannot establish individual team contributions.

`app.pyw` → `MainWindow` / `AppState` / `EngineController` → engine thread (`GestureEngine`) → capture thread (`CameraStream`) + MediaPipe detector → geometric recognizer/custom matcher and interaction arbitration → `ActionMapper` → `ProfileRouter` / `StepRunner` → `SystemController` or `DryRunController`. Qt signals return frames and measured status to the GUI. Profiles and calibration are local JSON; logs are local text.

## Visual assets inventory

**Original assets:** `HandGestureSoftware/assets/logo_light.png`, `logo_dark.png`, `icon.png`, `icon.ico`; `HandGestureSoftware/docs/images/readme/light_workspace.png`, `light_gestures.png`, `light_practice.png`, `light_applications.png`, `dark_workspace.png`, `dark_settings.png`; `HandGestureSoftware/docs/images/home.png`. Gesture diagrams are painted at runtime by `gui/illustrations.py`, so there is no separate SVG collection.

**Current capture set.** The separate workspace directory `presentation_evidence/4f71dc3/` contains 34 paired PNGs, plus copies of the four brand assets. Inside the ZIP, these 34 PNGs are under `docs/presentation_evidence/` and the logos are under `assets/`. Qt rendered the current widgets on Windows using a temporary profile and no webcam. The two recorded-thumb PNGs were reused from the tracked fixture renders. Each filename below is exact relative to the image folder. The original repository contains 30 of these PNGs. Custom-gesture and mini-view images were captured separately for this audit.

| Best use | Light | Dark | Caption guidance |
|---|---|---|---|
| Opening | light_workspace.png | dark_workspace.png | Workspace, tracking off |
| Comparison | light_split.png | dark_split.png | Split view awaiting live input |
| Gesture management | light_gestures.png | dark_gestures.png | Full-width gesture rows |
| Enrollment | light_custom_gesture.png | dark_custom_gesture.png | Actual wizard, choose a pose |
| Help | light_guide.png | dark_guide.png | Illustrated Gesture Guide |
| Training | light_practice.png | dark_practice.png | Practice camera off |
| Calibration | light_calibration.png | dark_calibration.png | Setup before measurement |
| Ethics | light_permissions.png | dark_permissions.png | Capability controls |
| Context | light_applications.png | dark_applications.png | Profile management with a fresh profile |
| Preferences | light_settings.png | dark_settings.png | Theme and device settings |
| HCI | light_wheel.png | dark_wheel.png | Command Wheel configuration |
| Graphics | light_dial_preview.png | dark_dial_preview.png | Resting wheel widget, no real dispatch |
| Automation | light_studio.png | dark_studio.png | Macro library |
| Sequence | light_unsaved_draft.png | dark_unsaved_draft.png | Illustrative unsaved editor draft |
| Hand landmarks | light_recorded_thumb_fixture.png | dark_recorded_thumb_fixture.png | Projected stored XYZ from a thumb-up photo, no live feed |
| Background use | light_mini_initial.png | dark_mini_initial.png | Initial mini widget. Its opening message is default text. No camera was opened. |
| Responsive design | light_compact.png | dark_compact.png | Compact navigation at narrow width |

Use [the two implementation diagrams](docs/presentation_evidence/diagrams.md) and the three Mermaid blocks in this document. For live tracking evidence, obtain consent before capturing a hand or surroundings. No live camera, participant photos or populated private app mappings are included.

## Verified numbers and important technical terminology

**MCP, PIP and DIP** are the knuckle, middle and distal joints of a finger. **Inference** estimates the current hand from a frame. **Classification** assigns a label from features. **Projection** maps 3D coordinates into a 2D viewport. A **finite state machine** maintains an interaction state across readings. A **false activation** is an unintended action, distinct from a wrong label that the safety logic blocks.

- **11 built-in binding keys** in `profile.BUILTINS`: pointer, click, double-click, app, website, fist, peace, leaning peace, two swipes and volume mode. These are action/mode bindings, **not 11 independent static pose classes**. `recognizer.Gesture` has five named hand classes plus `NONE`; `READY_POSES` has **6** optional rule poses. User-created gestures have no fixed maximum shown in the inspected code.
- **16 named built-in system actions** in `steps.SYSTEM_ACTIONS`; **7 action-step types including percentage volume** in `steps.STEP_TYPES`. Arbitrary valid shortcut, text, app and URL values are additional configurations; do not count them as fixed actions.
- **21 hand landmarks and 21 connection pairs** per detected hand (`detection.HandData`, `recognizer.HAND_CONNECTIONS`), matching MediaPipe's hand representation. Current detector config supports **one hand** (`config.DetectionConfig`).
- **7 primary tabs + 3 Tools pages = 10 UI pages** instantiated in `MainWindow`. **8 application permission categories** in `profile.PERMISSIONS`.
- **Configuration counts.** 10 declared GeneralSettings fields and 8 Wheel fields including its sector list. The number of user mappings varies. Counting declared direct fields in the ten `config.AppConfig` groups gives 62 entries (capture 9, detection 6, filters 5, recognizer 10, stability 5, swipe 7, volume 6, pointer 6, actions 4 and UI 4). A dictionary counts once. These are not 62 visible controls. Do not add profile counts to this total because some overlap.
- **One Euro filter:** adaptive low-pass smoothing for landmark/cursor jitter; **hysteresis:** different pinch-on/off thresholds; **hold frames:** repeated recognition before action; **cooldown:** minimum interval before an action repeats; **dry run:** action simulation without OS input; **template matching:** distance from an extracted feature vector to a stored user sample; **context-aware routing:** active app changes the binding; **Qt signal:** thread-safe event delivery to UI.

## Potential instructor questions

1. **What part is machine learning?** MediaPipe’s pretrained hand landmark inference. Built-in gesture labels are geometric rules; custom recordings use vector distance.
2. **Is the model trained by your team?** No training code was found. The team integrates a pretrained model and implements interaction logic.
3. **How is a pinch distinguished from a fist?** `classify` checks folded fingers/thumb state before pinch, then considers the other fingers for volume versus pointer behavior.
4. **How are accidental triggers reduced?** Hold frames, cooldown, stable swipe detection, modes, explicit permissions, app scope, practice and pause.
5. **What happens if tracking disappears while dragging?** The mapper exits/release path ensures the mouse button is released; engine cleanup also closes it.
6. **Does it send camera video to a server?** No upload path in the normal application pipeline; third-party internals and the wider OS were not audited.
7. **Does it scroll or use eye gaze?** Neither is integrated into the normal app. `eye_tracking_test.py` is a standalone experiment.
8. **What evidence proves usability?** Current code and static UI screenshots show design features; no completed human usability study or SUS score is present.

## README versus implementation: cautions and unresolved information

- The README describes configurable app mappings broadly. `AppOverridesDialog._gesture_ids` includes action-kind built-ins and custom gestures. Continuous pointer and volume modes do not appear as ordinary app-override steps.
- The README describes local pose recording accurately. The UI calls the feature recording, which means derived template data and outlines rather than saved webcam footage.
- The guide recommends roughly 30-80 cm. That advice comes from `GestureGuidePage`. No source establishes a validated working-distance interval.
- Older project material describing a dedicated Intelligence tab, saved performance trials or automatic pinch suggestions is obsolete. The current source includes manual calibration and template enrollment. The name of academic Slide 5 describes an analytical question, not a UI page.
- The README says the shortcut can activate the wheel. It also requires an enabled wheel, an active idle tracking session and visible hand input. Shortcuts are registered at session start.
- The README's broad description of “desktop switching” and “media control” is backed by bindings and OS shortcut mappings, but actual shortcut success was **not tested on all operating systems**.
- README language about local processing is supported by inspected application paths, but should be phrased as “no app upload path found,” not an absolute guarantee about all dependencies or connected applications.
- The README and HCI document describe a safe Practice mode; `EngineController._make_engine` confirms `DryRunController`. The actual camera and recognition quality remain unmeasured.
- README screenshot captions correctly state the camera is off. Do not present these images as a working hand-tracking demonstration.
- README lists no scroll gesture; it must not be inferred from the presence of mouse control.
## Information requiring team confirmation

- Member names, registration numbers and actual ownership of code, testing, documentation and demonstration.
- Which source revision and packaged build will be shown. `__version__` is 1.0.0 and does not prove the existing EXE contains every current feature.
- Hardware, lighting, camera distance, OS, external applications, consent and whether any separate user-study data exists. Request original measurements and study conditions before presenting scores.
- Whether upstream attribution and dependency notices accompany the copy being distributed. Keep the original MIT notice and license intact.

- **Automated tests:** `.venv/Scripts/python.exe -m pytest -q --tb=short` completed on 22 December 2026 with **437 passed**. These tests do not establish live recognition accuracy, user task success, fatigue, display scaling or accessibility outcomes.
