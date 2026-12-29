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

## Try the new controls

Stop tracking before configuring a mode. Open **Two-Hand Mode** and **Air Commands** from the top navigation. Launch **Air Strings** from Workspace or the system tray. At narrow widths, hover over the two hands or the rising zigzag icon. **Smart Cursor** is in Settings. Start with **Practice** enabled in Workspace. **Ctrl+Alt+G** pauses gesture actions. Use **Stop tracking** to end a session.

### Air Strings

1. **Try it with a mouse.** Click **Air Strings** in Workspace, or right-click the tray icon and choose **Toggle Air Strings** over another app. Drag to create a string. Choose **Play** and move across it. Use the speaker and slider for mute and volume.
2. **Assign a gesture.** Go to **Settings → Configure Air Strings…** or **Gesture Lab → Air Strings → Configure**. Pick an available pose or an enabled custom gesture under **Open and close**. Save. The default is **Button only**, which keeps existing actions available.
3. **Use hands.** Select your webcam or connected phone and start normal tracking in Workspace with Practice mode off. Switch to your document or presentation. Hold the gesture for 900 ms by default, then open your hand. To click a toolbar button, spread your index and middle fingers in a V. Aim the index fingertip at the icon, briefly join the two fingertips, then spread them again.
4. **Create** by pinching both hands, stretching apart, then releasing either pinch. Open both hands before repeating. **Play** by sweeping an index fingertip across a string. **Eraser** deletes one string per pinch near a line or per click. Undo and Redo also work with Clear All.
5. **Exit** with the same held gesture, **Esc** or the toolbar **×**. Release the gesture so desktop controls can resume. Closing keeps the string layout until you quit and leaves your tracking session running.

[Instrument mechanics, exact limits and demo checks](docs/AIR_STRINGS.md)

### Pointer Mode

Check that **Permissions** allows Camera and Mouse, and that Point and Click are enabled in Gesture Lab. Go to **Workspace → Start tracking**. Raise only your index finger and hold until Pointer Mode Active appears. Move the tip, pinch and release to select, or keep pinching and move to drag. Raise index and middle fingers for a double click. Raise only the little finger for the default right click. Open the hand away from the Air activation corner to exit. If the pointer does not move, check the pause shortcut, app exclusions and which hand is primary. Turn off Workspace Practice when you want actual desktop control.

### Eye Gaze and Hybrid Mode (Testing)

Go to **Settings → Eye Gaze (Testing)** to show the Eye Gaze tab. It is off by default. Accuracy may vary. Turning it off stops active eye or hybrid tracking and returns to Hand Mode. Your calibration and preferences are kept. Enabling the tab does not start the camera.

**Hand Mode** is the default. It leaves face tracking off. Stop the current session before selecting a mode in **Eye Gaze**. At narrow widths, use the eye icon. To start safely, leave **Practice** on in Workspace. **Ctrl+Alt+G** pauses and resumes gesture input. **Stop tracking** releases a local webcam. A connected phone can keep streaming.

1. **Set up.** Select your camera in Settings. Enable Camera in Permissions. Use even light, keep both eyes visible and place the app on the monitor you want to control. Use the same camera, orientation and sitting position throughout. The hand calibration under Tools is separate.
2. **Calibrate.** Choose **Eye Gaze → Start calibration** and press **Enter**. Look at the small dot with your head still. The ring fills after a settling interval and twelve stable samples. Follow nine dots, then five separate checks. Press **R** to retry the current dot or **Esc** to cancel. A cancelled run leaves the previous mapping in place.
3. **Review.** Read the measured error in pixels and percentage of the display diagonal. The hollow circles indicate the requested positions and lime dots show the estimates. Use **Validate calibration** to measure again without refitting. For high errors, adjust lighting and camera angle, then recalibrate. A changed monitor, scale, image size or camera setup can invalidate the saved map. Recalibrate after moving the camera even if its identifier stays the same.
4. **Practise.** Select **Accuracy**, **Dwell**, **Hybrid** or **Hand**, then **Start Testing** and **Enter**. All four tests use simulated input. Accuracy compares five predictions with requested positions. Dwell requires a steady look. For Hybrid and Hand, point, steer and pinch each target, then open your palm before the next. Run both tests to compare times and errors on the same positions. A selection outside the circle is incorrect. A 16-second timeout is a miss.
5. **Go live.** Stop testing and switch off Practice in Workspace only when ready. Select the interaction mode and **Start tracking**. Mouse permission and the Pointer binding are needed for cursor control. Keep Click enabled for selections. Application restrictions still apply.

| Mode | How to use it |
| --- | --- |
| Hand Mode | Point and hold to move. Pinch for click or drag. Use this for Two-Hand Mode and Air Commands alone. |
| Eye Gaze Mode | Look to move. Optional dwell clicks once after a stable hold (initially one second). Move away to rearm. Optional long blink clicks after both eyes reopen near the same point. Short blinks cancel dwell. Optional scrolling requires holding the middle third of the top or bottom strip. Return to the centre to stop. All three options start off. |
| Hybrid Mode | Look, then hold a point. A stable gaze supplies the initial position once. Move the hand for fine adjustments and pinch to click. Open the palm to finish. With unreliable gaze, pointing uses the ordinary hand cursor. Optional **Direct look + pinch** reserves idle pinching for a highlighted target. Show an unpinched hand first, then pinch while the proposal is steady. Turn this option off to use idle volume pinch. |

**Fixation Lock** holds a steady estimate through small eye movements. Enable **Smart Cursor for Eye Gaze** on Windows to approach foreground controls with valid clickable points. Adjust pull, distance, highlight and target lock. A lime outline indicates a candidate. Confirm through an enabled dwell or deliberate selection. Practice and calibration runs use simulated input and skip live window targeting. Hybrid captures one gaze-assisted starting position when pointing begins and then follows the hand.

**Diagnostics and calibration data** contains eye landmarks, current tracking rates and local calibration controls. A blue ring marks the unsmoothed estimate and the light ring marks the filtered proposal. Reset disables the displayed map. Delete removes all saved gaze maps from the active settings file. Profiles are matched to camera and display geometry, including the phone lens when reported. The mapping contains coefficients, feature averages, eye-opening measurements, device context and a validation summary. It contains no frames. Treat it as private. Keep the computer and any synced settings folders secure.

The optional heatmap uses time spent looking at each region during an Accuracy, Dwell or Hybrid exercise. Show or hide it on the results screen, clear it with **Reset heatmap**, or export a PNG. Closing the exercise discards it. There is no automatic export or continuous gaze history. Webcam gaze is approximate. It cannot identify the user or guarantee the correct target. Do not test near destructive controls.

### Air Commands

1. Open **Air Commands** and turn on **Enable**. Changes save automatically. Hold an open palm in the upper-left third of the preview for just over half a second. You can change corners.
2. When **Ready** appears, point near where you want to start. Move deliberately to begin one continuous stroke in the central square. Use **Drawing hand**, **Sensitivity**, **Stabilization**, **Area**, **Min. movement**, **Hold** and **Min. match** to tune it. **Reset drawing** restores those defaults. Try the trace in **Start Testing** before enabling live actions.
3. Show an open palm to finish, or select Peace in the Finish menu. A fist or Esc cancels. Lower the confirmation pose and point again to resume pointer control.
4. For a custom command choose **New command → Test / Record**. Repeat the above steps. Check the preview, choose **Add trace** and repeat for variations. Give it a name and choose an app, shortcut or action. Choose **Done**, then **Save**. The test never runs the assigned action. Use **Edit** to change a mapping or the switch next to it to disable it.

| Stroke | Default result |
| --- | --- |
| Clockwise / anticlockwise circle | Refresh / undo |
| Z, starting top left | Minimize the same foreground window through Windows, with Keyboard shortcuts permission |
| S, starting top right | Open screen capture |
| V | Clipboard history |
| Left / right line | Previous / next desktop |
| Up / down arrow | Maximize / restore or minimize |
| X | Escape |
| Triangle | Open desktop annotation |
| Swipe up / down | Page Up / Page Down, initially disabled |

For **Z**, keep the intended window in front. Draw right, diagonally down-left, then right. Hold the finish pose for three frames. If the foreground changes during capture the live command is blocked. After confirmation release the pose before drawing again. The original built-in Alt+Space then N sequence migrates to native minimize. Other mappings are preserved. **Trace diagnostics** in testing shows the raw, filtered and normalized paths, top similarities and threshold.

Choose **Test** next to one command for a reference trace, or **Start Testing → Free practice** for any enabled command. Follow the arrow from the lime start dot. The practice canvas displays your trace. Similarity compares geometry. Practice accuracy counts matches to the selected goal, or any recognized command in free practice. Cancellations are excluded. **Restart Test** clears the measurements. **Exit Testing** stops recognition. A paired phone can keep streaming.

For arrows, draw the shaft to the tip, go to the left wing, return to the tip and draw the right wing. For X, draw from top left to bottom right, backtrack to the center, then go to top right and finish at bottom left. Draw a triangle clockwise from the top. Select any entry and open **Edit / Test** to see the path.

### Smart Cursor

Choose **Settings → Configure Smart Cursor**. Enable it, point to enter pointer mode, then approach a small Windows button. Slow movements get finer control. The outline marks the proposed target. Bubble mode snaps to the nearest eligible target within a limited range. You still pinch to click. Dragging suspends attraction. Enter executable names separated by commas to exclude apps. Programs with inaccessible controls may have no assistance.

### Two-Hand Mode

Select your physical primary hand from the top bar of this page. Turn on Enable for live control. Raise one hand at a time in **Start Testing**. If an unusual camera reverses both labels, exit testing, change **Swap Left and Right Hands**, and test again. Point to move, pinch to click or hold and move to drag. In pointer mode raise the little finger alone for right click. Keep the primary hand in view. The second hand uses a different landmark color. Hold a secondary pose for about a third of a second.

| Other hand | Default behavior |
| --- | --- |
| Open palm / fist | Fine movement / freeze |
| Two raised fingers moving vertically | Scroll |
| Thumb up / down | Volume up / down |
| Thumb and little finger | Arm Air Commands if enabled |
| Index and little finger | Hold while pinching with primary for alternate action, initially Copy |

Remap these controls in Two-Hand Mode. Optional zoom requires both open palms held still first, then moving apart or closer. The shortcuts depend on the foreground app. Losing the secondary hand restores primary operation. Losing the pointer hand releases a drag. Secondary scroll, volume and shortcuts can still work alone. Volume changes by five percentage points per deliberate hold. Use **Action diagnostics** to check missing permissions, holds and cooldowns. Testing respects the same permissions as live input. Annotation has priority over drawing commands and pointer assistance.

**Try the two-hand challenge.** Start Testing simulates controls even when live Two-Hand Mode is off. Pinch the large target, then hold your secondary palm open until Precision Mode Active appears and pinch the smaller target. Keep pointing and move your secondary peace sign vertically. Pinch the final target. Try thumbs up or down to change simulated volume. Hits require the requested modifier or scroll step as well as a pinch on target. Time starts with the first cursor position. The mean pinch time measures the hold until selection, excluding camera and network transit. Press Restart Test for another run. Stop the test before changing assignments.

### Use a phone instead of a webcam

1. Connect the devices to the same private Wi-Fi and allow Camera under Permissions.
2. Choose **Settings → Camera source → Phone Camera → Connect Phone → Generate QR code**.
3. Scan the code with your phone. Confirm that the six digits match before approving on the computer.
4. Choose a camera and quality, allow the preview and tap **Start streaming**. Keep the tab visible. Once the computer reports live video, choose **Done** and start tracking in Workspace.
5. **Stop tracking** stops desktop processing while the phone may still be streaming. Check the phone badge. To turn video off, use **Stop Phone Camera**, then **Resume camera** on the phone when ready. Use **Disconnect Phone** in the Connect panel or **Disconnect** on the phone to end pairing. A new pairing needs a fresh QR code. Switch back to Built-in Webcam or External Webcam explicitly. Local device indices default to 0 and 1 when selected and can be adjusted.

The separate video stop, resume and lens reporting require the updated [Connect site](web/README.md). With an older site, stopping phone video from the desktop closes the peer. Only approve a trusted camera. Video can cause desktop actions. A phone interruption suspends control, with no webcam fallback. See [Connect setup, privacy and network limits](web/README.md) and the [engineering and evaluation notes](docs/interaction-upgrade.md).

## Draw over your desktop

**Workspace → Annotate** opens a transparent toolbar. **Ctrl+Alt+A** opens or closes it from another application. With normal tracking running, hold the pose shown in **Gesture Lab → Desktop annotation** for one second. The usual pose is index and little fingers up. A conflicting custom binding can make the app choose another free pose. Release before repeating the same hold to exit.

To click a toolbar icon, aim with your index and middle fingers in a V, then bring those fingertips together. Spread them to reset. To draw, pinch thumb and index together, move and release. The pointer icon lets mouse clicks reach the application underneath. **Ctrl+Alt+G** interrupts gesture input. Save editable JSON or transparent PNG from the export icon. Unsaved ink stays in memory until you quit by default. See the [tool descriptions, controls and privacy notes](docs/ANNOTATION.md).

![Desktop annotation toolbar and colors](docs/presentation_evidence/annotation_dark.png)

## Automation and desktop tools

Use Automation to reach Command Wheel and Macro Studio. Historical screenshots and older release downloads can show earlier navigation.

- [Command Wheel](docs/COMMAND_WHEEL.md) starts disabled. Enable and save it, then select **Practice wheel**. From idle hold up index, middle and ring fingers or press **Ctrl+Alt+W** with the hand visible. Move your palm, then confirm with the volume pinch. Fist or Esc cancels.
- [Macro Studio](docs/GESTURE_MACROS.md) links an ordered pose sequence to one or more steps. Try Peace then Fist in Dry run. The first pose reserves control. Disable the macro to restore the original mapping. Stop any current camera session before starting a new rehearsal.
- [3D hand](docs/COMPUTER_GRAPHICS.md) is in the Workspace view selector. Choose Split view, drag to rotate, scroll to zoom and press R to reset. The inspector shows the primary hand in lime and the secondary in blue, independent of enabling secondary shortcuts. Filter by role and use View to toggle hand labels.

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
- Internet access for the initial MediaPipe model download and for optional Connect pairing. Recognition runs on the desktop.

Open PowerShell in the `HandGestureSoftware` directory, then run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_model.py
.\.venv\Scripts\python.exe app.pyw
```

The download script checks the SHA-256 hashes of both models and skips verified files. For a launch without a console window, use `.\.venv\Scripts\pythonw.exe app.pyw` after setup.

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

The engine runs separately from the Qt interface. Camera frames and recognition statistics are delivered to the UI through signals. Hand Mode uses `models/hand_landmarker.task`. Eye Gaze uses `models/face_landmarker.task`. Hybrid shares the same input frame between both models. See [multimodal implementation and test notes](docs/MULTIMODAL.md).

### Technology stack

| Part | Tools used |
|---|---|
| Desktop interface | Python, PySide6 Essentials / Qt Widgets, Qt Style Sheets, QPainter vector illustrations |
| Camera and image handling | OpenCV contrib, NumPy |
| Landmark detection | MediaPipe Hand Landmarker and Face Landmarker |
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
- Webcam frames and hand and eye inference are processed locally. A recorded custom pose saves hand-shape data in the profile; the application does not save a video recording as part of that workflow.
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

For a GitHub Release ZIP, run `.\.venv\Scripts\python.exe scripts\build_exe.py --package`. If the existing EXE and `_internal` folder are already built, `--package-existing` rechecks that build and creates `build/SMKGestura-1.0.0-windows-x64.zip` without rebuilding it. The ZIP contains the app, both models, assets, README, MIT licenses, changelog, and a generated inventory of installed runtime dependency notices and license files. Extract the whole folder before starting the EXE; do not run it from inside the ZIP.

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
| `models/` | Hand and face landmark models used by the application |
| `tests/` | Automated tests |
| `docs/HCI_EVALUATION.md` | HCI design and evaluation notes |

## License

SMKGestura preserves the original HandGestureSoftware MIT attribution: **Copyright (c) 2026 Agni-glitch**. See [LICENSE](LICENSE) for the full license text.


Eye-relative geometry, calibration and interaction design draw on [Eye Control Mouse](https://github.com/sohaibbasharat1384/eye-control-mouse) by Eye Control Mouse Contributors, © 2025. Its [MIT notice](EYE_CONTROL_MOUSE_LICENSE.txt) accompanies the original SMKGestura [license](LICENSE). No sibling repository is required.
