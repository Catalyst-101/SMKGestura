# Air Strings and tracking improvements

## Quick demonstration

Run `SMKGestura.exe` from the extracted folder or launch the desktop UI from this repository in PowerShell. A fresh checkout needs both models. The download script skips models whose hashes already match.

```powershell
cd C:\Users\skyis\OneDrive\Documents\HCI_Project\HandGestureSoftware
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_model.py
.\.venv\Scripts\python.exe app.pyw
```

If the virtual environment already exists, skip its creation. The additional direct dependency is `sounddevice==0.5.6`, already installed here through MediaPipe. It uses PortAudio for playback. The instrument never requests microphone input.

1. **Open over the desktop.** Click **Air Strings** in Workspace or right-click the tray icon and select **Toggle Air Strings**. The overlay uses the display under the mouse. An active SMKGestura window minimizes while you play. The toolbar and strings sit above your document. Mouse gestures go to the instrument, so close it to interact with the document again.
2. **Try the mouse first.** Select the three-lines icon and drag two strings of different lengths. Click the triangle and move across both strings. The shorter string should sound higher. Start at low volume. The speaker mutes the instrument and the slider sets its volume. Press **Esc** to close.
3. **Choose your shortcut.** In **Settings → Configure Air Strings…**, select **Open and close**. Choose a free pose such as **Call me** (thumb and little finger extended) or an enabled custom gesture from Gesture Lab. Save. Assigning an existing custom gesture reserves it for Air Strings during live use. Its old action is preserved and becomes available again when you choose **Button only**. This is the default. The dialog also controls damping, additional fingertips, optional hand landmarks and performance details.
4. **Start hands.** Enable Camera permission and select the webcam or pair and select the phone. Start normal tracking in Workspace with Practice mode off. Switch to the app you want to play over. Hold the assigned pose with your primary hand. The default hold is 900 ms, adjustable from 500 to 3500 ms. A new hold requires four tracked frames with the pose released and a 1.2-second cooldown. Losing the hand interrupts a hold and does not count as release. App restrictions still apply to gesture activation.
5. **Aim at the toolbar.** Hold your index and middle fingers up in a V. Aim the index fingertip at a tool until it highlights. Bring those two fingertips together briefly to click once. Spread them again before selecting another tool. For volume, join the fingers over the slider and move sideways while they are together. A thumb pinch alone does not click tools.
6. **Create strings.** Start with both hands open, then pinch thumb to index on each. Stretch the dashed line into position, watch the pitch and release either pinch. Open both hands before repeating. A red line is invalid. Losing a hand cancels the draft.
7. **Play strings.** Sweep either index fingertip across the line between its endpoints. Try different speeds. Enable **Play with all fingertips** for other fingers. Switch tools without losing placed strings.
8. **Correct a mistake.** Select the eraser and pinch near one string or click it. Release before erasing another. Use Undo, Redo or Clear All. Undo restores a cleared layout.
9. **Leave safely.** Repeat your assigned hold, press **Esc** or select **×**. Relax your hands as desktop controls resume. **Ctrl+Alt+G** pauses an active tracking session and closes the overlay. The layout lasts until the app quits. Closing the instrument leaves the camera session alone. Use **Stop tracking** to stop the tracker and **Stop Phone Camera** or **Disconnect Phone** to end phone video.

## How the instrument works

- **One camera and one hand tracker.** The engine sends only the latest hand pair and timestamp to the overlay. It hides the pinned camera preview. It clears old input state on a source or role change. The instrument skips normal gesture dispatch, including shortcuts, cursor movement, gaze selection and ink. It cancels automation on entry. Calibration and specialized test sessions retain priority. Stop those first to use the instrument.
- **Pinch.** Landmarks 4 and 8 mark thumb and index. Divide their aspect-corrected distance by the larger of wrist-to-middle-base and index-base-to-little-base distances. Each hand separately closes below or at 0.30 for 105 ms and releases at or above 0.48 for 55 ms. In between, keep the previous state. Reject small, invalid or low-confidence observations. Store the midpoint of each pinch and commit the last fully closed line. Hand loss cancels a draft.
- **Pitch.** Divide the line length by the stage diagonal, accounting for aspect ratio. The minimum length is 5.5% of that diagonal. The 24 discrete pitches run from C2 to G6 by repeating C, D, E-flat, G and A-flat. For MIDI pitch m the frequency is 440 × 2^((m−69)/12) Hz. A band around the prior index reduces note changes during small movements. The committed note stays fixed. The limit is 24 strings.
- **Collision.** For each fingertip and string, project the fingertip onto the line. Store signed perpendicular distance d and along-line position u. When d changes sign, interpolate u at the zero crossing using d_previous / (d_previous − d_current). Pluck only when that crossing falls in [0,1]. This catches fast strokes and rejects crossings beyond either endpoint. A dead zone, speed floor, rearming distance and separate per-string and per-finger cooldowns suppress chatter. Missing fingers lose their contact history.
- **Sound.** Each string has one independent Karplus–Strong voice. A velocity-dependent noise burst enters a delay loop. The period is sample rate divided by frequency, with a fractional delay correction for the loop filter. A faster crossing injects more energy and retains more high frequencies. Feedback attenuation and averaging decay the tone. Up to 24 voices mix on a separate worker with a bounded event queue, a persistent mono stream, 256-frame writes, gain ramps and a tanh limiter. A re-pluck replaces that string's voice. No sound samples or online synthesis service are used.
- **Rendering.** QPainter maps normalized endpoints to the display. A centred 1.2× reach adjustment lets fingertips reach screen edges. A struck string combines a triangular displacement at the contact point with a sinusoidal component and exponential decay. The stationary endpoints stay attached. Elapsed time controls the animation. The display oscillation is slowed for visibility. The graphics timer never synthesizes audio.
- **Diagnostics.** Settings → Configure Air Strings → Show performance details shows stage repaint rate, audio underruns and voices. Engine timing and rates appear when tracking supplies them. Camera capture rate and processed rate are different. The local camera reports buffer drops. A phone timestamp begins at receipt, excluding capture and network latency. A pixel-level webcam feed and a speaker are still needed to measure real motion-to-sound delay.

## What changed in the shared pipeline

**Hand identity.** The old path passed one global swap flag to the detector for every source. It compensated for a processing flip, but had no independent correction for the reversed phone setup. Browser CSS mirrors only the displayed preview. WebRTC transmits the track, PyAV decodes it, and the adapter rotates before the optional processing flip. The detector now combines the processing mirror flag with the selected source correction once. The phone defaults to the opposite assignment from the previous default. Webcam index and reported phone lens have independent overrides. Changing the primary role is separate. The exact pixel orientation produced by a specific phone still requires a physical check. Phones with identical lens identifiers share the same override.

**Phone lifetime.** The old PhoneSource.stop closed the WebRTC peer when the tracking engine cleaned up. Changing the source and dismissing a panel before live video could also close it. EngineController now owns the peer independently. Stopping the consumer clears its frame backlog. Explicit disconnect, camera permission revocation, shutdown, permanent failure or prolonged interruption end the session. A temporary stall clears input, releases held controls and waits for fresh data. The browser and session route must both be updated for the optional camera-control channel. Without it, desktop video stop closes the peer. Keep the phone tab visible and verify the camera indicator. See [Connect](../web/README.md).

**3D.** Each filtered 21-point world skeleton is scaled to its image footprint and placed at its own projected centre. Both share rotation, zoom and projection. Depth sorting, independent fade-out, a role legend and a visibility selector keep them legible. Relative hand depth is approximate. See [graphics notes](COMPUTER_GRAPHICS.md).

**Air Commands.** A drawing hand owns each stroke. Its fingertip feeds a separate One Euro filter, independent of the OS cursor and Smart Cursor. The first point anchors the stroke inside a central square. Deliberate movement starts recording. The movement threshold is higher at the start to suppress activation shake. The recognizer receives filtered, aspect-adjusted points in drawing order. The finish pose stays outside the path. A distant return after a tracking gap cancels the stroke. The live area size controls the overlay. Sensitivity controls movement gain. The matcher resamples by arc length and checks both the best score and its lead over the runner-up.

**Eye Gaze.** Both eyes must agree on usable geometry. Eye-relative iris features and a nose-based head offset feed the calibrated map. Small motions receive stronger smoothing, persistent changes move faster, and isolated large jumps are withheld. Fixation Lock uses a recent cluster and a larger release radius. Camera, lens and display geometry select a saved map. Nine calibration targets and five separate validation targets provide measured pixel errors, accepted samples, interruptions and fixation spread. A moved camera can still require recalibration. See [multimodal notes](MULTIMODAL.md).

**Smart Cursor.** The shared Windows UI Automation worker filters foreground controls by type, visibility, enabled state, size and valid clickable point. Gaze ranks rectangles and clickable points with a stability delay, current-target preference and uncertainty margin. Ambiguous targets cancel dwell. Highlighting alone cannot select anything. A deliberate long blink must reacquire the same assisted target. Hybrid lets the hand take over after the first gaze-assisted jump. Direct look-and-pinch rechecks the foreground and target. Custom-rendered apps may expose no usable controls. A cached target can move between scans.

## Physical verification checklist

| Feature | Test on the demonstration computer | Observe |
|---|---|---|
| Phone identity | In Two-Hand Mode → Start Testing, raise right then left. Repeat with both lenses, mirror settings, quarter turns and the webcam. Change primary role. | Physical labels stay consistent. Use Swap Left and Right Hands for unusual sources. Check after restarting. |
| Phone lifetime | Pair once. Change pages and theme, enter Practice, calibration and the instrument, minimize, stop tracking and start again. Briefly interrupt Wi-Fi during a safe test. | No new QR for ordinary transitions. No stale input. A short stall may recover. Verify both stop-video and disconnect using the phone camera indicator. Test revoking Camera permission. |
| 3D | In Workspace choose Split view. Raise both hands, rotate, zoom, change role, projection and filters. Lower one hand. | Lime follows the primary, blue the secondary. Only the missing hand fades. |
| Air Commands | Choose Start Testing. Hold an open palm in the selected upper corner until Ready. Point and draw Z from top left to top right, down-left, then right. Finish with an open palm for three frames. Repeat with circles, triangle, swipes and a saved custom trace. | Compare raw and filtered paths in Trace diagnostics. A fist or Esc cancels. Cover a hand mid-stroke. Try live dispatch only with a harmless assignment in a disposable window. |
| Gaze | Enable Settings → Eye Gaze (Testing). Calibrate in even light, keep the same seat and monitor, then validate. Use R to retry a dot. Compare Fixation Lock on and off while looking steadily and then shifting targets. Blink and move out of view. | Record the actual error and interruptions. The cursor should suspend on tracking loss. Use Hand Mode if the estimate is unreliable. |
| Smart Cursor | After safe gaze testing, use a harmless Windows control with Mouse permission. Enable Smart Cursor for Eye Gaze. First leave click options off. Test dwell and intentional long blink separately. In Hybrid, point and fine-adjust while looking away. | An outline alone causes no click. Ambiguous neighbours should suppress selection. The hand retains control during adjustment. |
| Strings | Try the quick demonstration, including fast strokes, stationary fingers, simultaneous notes, loss during creation, mute, emergency pause and overlay exit. | Check actual sound, delay, brightness, physical comfort and absence of desktop actions. Check underruns with the intended output device. |

## Checks from the original instrument release

These are software checks. They provide no human accuracy or usability score.

- **556 Python tests passed** in 209.51 seconds on the final full run. Both local signaling tests passed. Python lint, dependency checks, TypeScript, ESLint, the Connect production build and Windows executable self-tests passed. Qt review used both themes and a temporary profile.
- The Python suite includes recorded hand coordinates, simulated pinches, vertical, diagonal and horizontal crossings, a mock audio stream, synthetic gaze noise, target changes during a blink, a camera timeout and actual Qt navigation. Run `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` and `.\.venv\Scripts\python.exe -m pytest -q`.
- The 13 built-in Air Command templates each dispatched the assigned steps once under three synthetic size, position and timing combinations. The 39 replays used templates as input. These checks do not predict how a person will draw.
- On this Windows machine, a repeated 820 × 330 composite of existing hand and face stills was processed 40 times. After five warm-up iterations, median / 95th percentile inference times were 17.09 / 18.47 ms for hands and 7.69 / 8.96 ms for face. Both hand roles were returned in 27 of 35 measured frames and a face in 35. This is a repeated-image diagnostic with no live camera.
- A 48 kHz, 24-voice offline mixer test over 100 blocks of 256 samples after one warm-up block measured 0.37 ms median and 0.46 ms at the 95th percentile per block. It cannot verify actual audio device latency or sound quality.
- Local Chrome testing used generated video with the updated Connect service. It exercised approval, WebRTC decoding, camera switching, tracking detach, video stop, retained peer, resume and disconnect. No hosted deployment or real phone was used.

## Original instrument release inventory

Paths are relative to the repository. The instrument UI has since moved to `gesture_control/gui/strings_overlay.py`. Its floating toolbar shares code with annotation in `gesture_control/gui/ink_toolbar.py`. Settings are saved through `gesture_control/profile.py`.

| Work | Files |
|---|---|
| New | `gesture_control/strings.py`, `gesture_control/string_audio.py`, `tests/test_air_strings.py`, `docs/AIR_STRINGS.md` |
| Modified engine and input | `gesture_control/engine.py`, `gesture_control/controls.py`, `gesture_control/motion.py`, `gesture_control/phone.py`, `gesture_control/assist.py`, `gesture_control/gaze.py` |
| Modified desktop UI | `gesture_control/gui/main_window.py`, `gesture_control/gui/state.py`, `gesture_control/gui/icons.py`, `gesture_control/gui/features.py`, `gesture_control/gui/interaction_pages.py`, `gesture_control/gui/spatial.py`, `gesture_control/gui/gaze_page.py`, `gesture_control/gui/annotation_controller.py` |
| Modified browser and transport checks | `web/app/page.tsx`, `web/app/api/session/route.ts`, `web/check.cjs`, `web/stream_check.py` |
| Modified packaging and checks | `requirements.txt`, `gesture_control/self_test.py`, `scripts/build_exe.py`, `scripts/third_party_notices.py`, `scripts/visual_review.py`, `SMKGestura.exe` |
| Modified guides | `README.md`, `web/README.md`, `docs/COMPUTER_GRAPHICS.md`, `docs/MULTIMODAL.md`, `docs/interaction-upgrade.md` |
