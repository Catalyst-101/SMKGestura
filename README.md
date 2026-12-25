# SMKGestura

**Your hands. Your interface.**

SMKGestura is a desktop application for controlling common computer tasks with hand gestures in front of a webcam. It recognizes hand landmarks locally, then maps a pose or movement to actions such as moving the pointer, clicking, changing volume, controlling media, switching desktops, opening an app, or opening a website. You can change the built-in mappings, create your own gestures, and set different mappings for particular applications.

The main desktop interface uses Python and PySide6. It has a live Workspace, a searchable gesture library, application profiles, a safe Practice mode, and settings for camera, calibration, permissions, and appearance.

![SMKGestura Workspace in Light Mode, with tracking stopped](docs/presentation_evidence/light_workspace.png)

*Workspace with the camera intentionally off. The viewport shows live video and hand landmarks after tracking starts; no live feed is simulated in these screenshots.*

## What you can do

- **Control the pointer:** Point with your index finger to enter air-mouse mode. Pinch to click or drag; raise your middle finger to double-click.
- **Run gestures:** Use built-in hand poses and directional swipes for media, desktop, volume, app, and website actions.
- **Customize actions:** Assign built-in actions, keyboard shortcuts, text, applications, websites, and ordered action steps to gestures.
- **Create gestures:** Pick an available pose or record a hand shape with the camera, name it, set its action, and try it before saving.
- **Use application profiles:** Limit where gestures work and override mappings for individual apps.
- **Practice safely:** See recognition feedback and use the pointer target exercise without sending real mouse, keyboard, or launch actions.
- **Tune recognition:** Calibrate pinch range, choose a camera device, and adjust supported timing and swipe settings.
- **Stay in control:** Pause or resume with **Ctrl+Alt+G**, use explicit capability permissions, and optionally keep a compact preview pinned when the main window is minimized.

## Spatial View for Windows

Run `SMKGestura.exe` with its matching `_internal`, assets and model folders, or use `.\.venv\Scripts\python.exe app.pyw` from a configured checkout. The executable alone is insufficient. Earlier release downloads and screenshots can show the previous navigation.

| Goal | Where to start |
| --- | --- |
| Switch apps | Spatial View → choose a window → Activate. Drag a panel to position it in 3D. |
| Organize windows | Arrange → drop windows into regions → Apply layout. Undo layout restores the previous batch where supported. |
| Save a setup | Profiles → Capture → select apps → Save profile. Restore later. Local app-pair suggestions are opt-in. |
| Mark up slides | Select the presentation → Window actions → Annotate this window. Done exits. |
| Enter text | Select a destination → Tools → Keyboard for selected window. Refocus it if input pauses. |

Use the mouse first. Start hands enables pointing and pinch. A steady open palm opens local commands. Ctrl+Alt+G interrupts tracking. Window management requires separate permission. See [controls, privacy and limits](docs/SPATIAL_WORKSPACE.md), [test evidence](docs/TESTING.md), [contributions](docs/CONTRIBUTIONS.md) and the [Android handoff and repository map](docs/ANDROID_INTEGRATION_HANDOFF.md).

## Automation and desktop tools

Open Automation for Command Wheel and Macro Studio. Gesture Lab contains the existing gesture library.

- [Command Wheel](docs/COMMAND_WHEEL.md) starts disabled. Enable and save it, then select **Practice wheel**. From idle hold up index, middle and ring fingers or press **Ctrl+Alt+W** with the hand visible. Move your palm, then confirm with the volume pinch. Fist or Esc cancels.
- [Macro Studio](docs/GESTURE_MACROS.md) links an ordered pose sequence to one or more steps. Try Peace then Fist in Dry run. The first pose reserves control. Disable the macro to restore the original mapping. Stop any current camera session before starting a new rehearsal.
- [3D hand](docs/COMPUTER_GRAPHICS.md) is in the Workspace view selector. Choose Split view, drag to rotate, scroll to zoom and press R to reset. It uses the same detected hand as the preview.

![Wheel configuration](docs/presentation_evidence/light_wheel.png)

![Unsaved example workflow in Macro Studio](docs/presentation_evidence/dark_unsaved_draft.png)

**Privacy and recovery.** Settings store macros, shortcuts, typed content and wheel links in plain JSON. Avoid secrets. Check Tools > Permissions if a step is blocked. Exit pointer or volume mode before using the wheel. When a linked workflow disappears, edit its sector. Esc cancels remaining steps. **Ctrl+Alt+G** pauses or resumes. Completed steps cannot be reversed.

See [architecture](docs/SYSTEM_ARCHITECTURE.md), [HCI study form](docs/HCI_EVALUATION.md), [test record](docs/TESTING.md), [credits](docs/CONTRIBUTIONS.md), [evidence](docs/presentation_evidence/README.md) and [presentation notes](SMKGestura_Presentation_Information.md).

## Interface tour

### Gesture Lab

Search and filter the gesture library, inspect how each gesture is performed, enable or disable it, change its action, or open it directly in Practice. Each gesture has one full-width row; **Details** reveals extra instructions or timing.

![Full-width gesture rows and technical hand illustrations](docs/presentation_evidence/light_gestures.png)

### Practice

Choose a gesture, start the practice camera, and compare the live recognition result with the diagram and instructions. Practice uses a dry-run controller so desktop actions do not fire.

![Practice mode with a gesture demonstration and camera area](docs/presentation_evidence/light_practice.png)

### Applications

The Applications page controls global versus listed-app scope and holds app-specific gesture mappings. This image shows the initial empty state before any application profiles are added.

![Applications page before profiles are added](docs/presentation_evidence/light_applications.png)

### Light and Dark modes

Light Mode is the default. The theme switch in the header applies immediately, and the choice persists in the local profile.

![Workspace in Dark Mode](docs/presentation_evidence/dark_workspace.png)

![Settings in Dark Mode](docs/presentation_evidence/dark_settings.png)

## Quick start on Windows

### Requirements

- A webcam and permission for desktop applications to use it.
- Python and `pip` available through the Windows `py` launcher. The current development environment uses Python 3.14; dependencies are pinned in [requirements.txt](requirements.txt).
- Internet access **once** to download the MediaPipe hand landmark model. Tracking itself runs locally.

Open PowerShell in the `HandGestureSoftware` directory, then run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_model.py
.\.venv\Scripts\python.exe app.pyw
```

If the model is already present, the download script checks its SHA-256 hash and reports that it is verified. For a launch without a console window, use `.\.venv\Scripts\pythonw.exe app.pyw` after setup.

On first launch, use **Practice** to learn the poses. Then open **Workspace**, select **Start tracking**, and keep your whole hand visible in even light. The header and inspector show the current camera, hand, gesture, and operating states.

The **Tools** menu opens Calibration, Permissions, and the Gesture Guide. Closing the window may leave SMKGestura in the system tray, depending on the **Keep running in system tray on close** setting. Use the tray menu's **Quit SMKGestura** action to exit fully.

## Built-in gestures

These are the default behaviors. Assignments can be changed, disabled, or overridden for an application.

| Gesture | How to perform it | Default behavior |
|---|---|---|
| Pointer | Point with the index finger; curl the others | Enter air-mouse mode and move the cursor |
| Click / drag | While pointing, pinch thumb to index; hold the pinch to drag | Left click or drag |
| Double click | While pointing, raise the middle finger too | Double click |
| Fist | Close the fingers and tuck the thumb | Play or pause media |
| Peace sign | Raise index and middle fingers | Next virtual desktop |
| Peace sign, leaning left | Make a peace sign and tilt it left on screen | Previous virtual desktop |
| Swipe right / left | Move an open hand quickly across the frame | Next / previous media track |
| Volume pinch | Touch thumb to index with the other fingers up; spread or close them | Enter and adjust volume mode |
| Thumbs up | Fist with the thumb pointing up | Open File Explorer on Windows |
| Thumbs down | Fist with the thumb pointing down | Open the default website |

The gesture illustrations in the interface are scalable Qt vector drawings. They use distinct finger configurations, directional arrows for swipes, and the same pose system in the gesture library, Practice, Guide, and Calibration.

## How the system works

```mermaid
flowchart LR
    A[Webcam] --> B[OpenCV frame capture]
    B --> C[MediaPipe hand landmarks]
    C --> D[Filtering and gesture recognition]
    D --> E[Gesture and action mapper]
    E --> F[Profile, app scope, and permission checks]
    F --> G[Desktop actions]
    F --> H[Dry-run actions in Practice]
```

The engine runs separately from the Qt interface. Camera frames and recognition statistics are delivered to the UI through signals. The desktop application uses the MediaPipe **hand** landmark model at `models/hand_landmarker.task`.

### Technology stack

| Part | Tools used |
|---|---|
| Desktop interface | Python, PySide6 Essentials / Qt Widgets, Qt Style Sheets, QPainter vector illustrations |
| Camera and image handling | OpenCV contrib, NumPy |
| Hand detection | MediaPipe Hand Landmarker model |
| Recognition stability | Finger-state geometry, One Euro filtering, hold and cooldown logic |
| Desktop input | `pynput`; Windows volume integration uses `pycaw` and `comtypes` |
| Application context | `psutil` and foreground-window detection |
| Testing and packaging | `pytest`, `ruff`, and PyInstaller via development dependencies |

## Command-line mode

The desktop UI starts from `app.pyw`. The separate `main.py` entry point runs the camera engine with an OpenCV preview and command-line options:

```powershell
.\.venv\Scripts\python.exe main.py --help
.\.venv\Scripts\python.exe main.py --dry-run
.\.venv\Scripts\python.exe main.py --dry-run --camera 1 --seconds 30
```

`--dry-run` logs actions instead of executing them. Useful options include `--camera`, `--calibrate`, `--no-preview`, `--max-fps`, and `--debug`. In the OpenCV preview, press **Q** or **Esc** to quit and **P** to pause.

## Settings, privacy, and permissions

- The application profile is saved at `user_data/settings.json`. It contains preferences, permissions, gesture bindings, custom gesture templates, and application profiles.
- Calibration values are saved to `calibration.json` in the project directory.
- Diagnostics are written to `user_data/app.log`.
- Webcam frames and hand inference are processed locally. A recorded custom pose saves hand-shape data in the profile; the application does not save a video recording as part of that workflow.
- The Permissions page controls capabilities such as camera, mouse, keyboard shortcuts, volume, app launching, websites, text typing, and startup. Some capabilities are off by default and must be enabled when needed.

## Troubleshooting

| Problem | What to check |
|---|---|
| Model file missing | Run `scripts\download_model.py` again. It verifies the downloaded file. |
| Camera will not start | Check Windows camera privacy settings, close other programs using the webcam, and try another **Camera device index** in Settings. |
| Hand is not recognized | Keep the full hand in frame, use even front lighting, and try Calibration for pinch and volume behavior. |
| Gesture appears but no desktop action runs | Check Practice mode, pause state, permissions, application scope, whether the gesture is enabled, and its assigned action. |
| Window closes but the app remains active | Open the system tray menu and choose **Quit SMKGestura**, or change the close-to-tray setting. |
| Need error details | Read `user_data/app.log`. |

## Development

Install the development dependencies, run tests, and check the Python code:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

To build the Windows executable, run `.\.venv\Scripts\python.exe scripts\build_exe.py`. The build script runs a self-test and places `SMKGestura.exe` beside the required `_internal`, `assets`, and `models` folders. Keep those folders with the executable.

For a GitHub Release ZIP, run `.\.venv\Scripts\python.exe scripts\build_exe.py --package`. If the existing EXE and `_internal` folder are already built, `--package-existing` rechecks that build and creates `build/SMKGestura-1.0.0-windows-x64.zip` without rebuilding it. The ZIP contains the app, model, assets, README, MIT license, changelog, and a generated inventory of installed runtime dependency notices and license files. Extract the whole folder before starting the EXE; do not run it from inside the ZIP.

To capture UI review images without starting the camera, run `.\.venv\Scripts\python.exe scripts\visual_review.py`. It creates a temporary profile and prints the directory containing screenshots of each page in both themes.

### Repository map

| Path | Purpose |
|---|---|
| `app.pyw` | PySide6 desktop entry point |
| `main.py` | Command-line camera and engine entry point |
| `gesture_control/gui/` | Window shell, pages, dialogs, themes, and illustrations |
| `gesture_control/engine.py` | Camera-to-action processing loop |
| `gesture_control/detection.py`, `recognizer.py`, `filters.py` | Hand landmarks, gesture classification, and smoothing |
| `gesture_control/actions.py`, `router.py`, `steps.py` | Modes, mappings, permission-aware action routing |
| `gesture_control/profile.py` | Persistent settings and gesture/application profiles |
| `models/` | Hand landmark model used by the application |
| `tests/` | Automated tests |
| `docs/HCI_EVALUATION.md` | HCI design and evaluation notes |

## License

SMKGestura preserves the original HandGestureSoftware MIT attribution: **Copyright (c) 2026 Agni-glitch**. See [LICENSE](LICENSE) for the full license text.
