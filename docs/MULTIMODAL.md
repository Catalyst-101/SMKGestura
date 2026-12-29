# SMKGestura multimodal interaction

See the [quick start](../README.md#eye-gaze-and-hybrid-mode) for the operating steps. Try the exercises before enabling desktop input.

## What changed and why

### Two hands

The detector already requested two results, corrected physical labels at the image boundary, tracked wrist history and used separate filters. It rejects duplicate labels, handedness scores below 0.70, wrist overlap and suspicious jumps onto the other track. The scores describe identity, not gesture accuracy. Changing dominant hand assigns roles independently of result order.

Several failures were possible downstream. In `gui/state.py` the old challenge granted mouse permission and removed app restrictions from its private profile. In `controls.py`, simulated success could be counted before checking an action. Live secondary volume needed both a volume check and the keyboard category of the media-key step. A shortcut worker could reset the secondary hold. These code paths explain how input could fail. The exact cause on a particular camera still needs live verification.

The second recognizer and pose history now feed a 320 ms hold and per-action cooldown. A brief unknown pose suspends dispatch without immediately rearming. Losing the hand ends the hold. Pointing and pinching continue during secondary scroll, volume and shortcuts. A peace sign moves the wheel after 0.04 frame heights. A thumb changes system level by five percentage points through the volume endpoint using volume permission. These actions also work without the primary hand. Freeze, alternate click, zoom and Air drawing need a primary hand. Tracking loss releases a held button.

The challenge preserves permissions and scope, enables detection on a private profile and sends actions to DryRunController. Test callbacks follow dispatch. The bars show relative changes. Successful dispatch cannot guarantee a foreground program accepted an action.

### Air Commands

The former matcher divided both axes by the largest dimension. Camera aspect correction could still leave a short, wide Z far from the square template. The old action also relied on a localized menu accelerator.

Both activation choices use the same state machine. Hold a palm in the configured upper corner or show the secondary activation pose for 550 ms by default. Only pointing samples from the selected hand enter the path. The first point anchors a relative trace. A large jump after brief loss cancels the trace. Three consecutive finish frames confirm. A fist, Esc, a ten-second timeout or prolonged loss cancels. Release and cooldown prevent repeats.

The matcher rejects short, tiny, invalid and excessively retraced paths. It uses light smoothing, a movement floor, 64 equal arc-length samples and translation and scale normalization. For shapes with substantial travel on both axes it also scores a slightly penalized aspect-normalized version. Straight swipes keep their orientation. Closed paths can start at different positions. The best match must meet the threshold and lead by more than 0.055. The display reports geometric similarity. A fragment can still resemble a different complete stroke.

The design draws on the [$1 recognizer](https://depts.washington.edu/acelab/proj/dollar/). Windows checks the foreground handle at activation and confirmation. The native minimize step checks it again before requesting ShowWindowAsync with SW_MINIMIZE. The exact built-in Z sequence migrates on load. A deliberately identical edit of that built-in is indistinguishable from the old default. Other remaps are kept. Keyboard permission is still required.

## Gaze pipeline

1. The GUI snapshots display geometry and starts EngineController. Trials copy the profile and use DryRunController. Hand Mode does not create a face model. Hand exercises select hand inference temporarily.
2. A single engine worker runs the selected MediaPipe VIDEO detectors on the same RGB frame. Local capture buffers at most two frames. The phone source supplies its latest frame. Qt receives preview frames separately. Camera FPS measures local acquisition before frame limiting. Processed FPS is shown when input rate is unavailable. Queue drops count local buffer overwrites.
3. Face reads one face. Iris centres 468 and 473 are projected onto axes derived from each eye's corners. Features include average relative iris coordinates, a nose displacement proxy for head position and eyelid opening ratios. The app checks size, roll, eye agreement, closure, missing faces, implausible predictions and stale input. It does not verify identity. Keep other faces outside the image.
4. Calibration waits 520 ms per target and collects 12 stable observations. Excess variance prevents advancement. The nine target medians fit an affine map with ridge regularization on standardized eye and head features. Leave-one-target-out residuals choose among three regularization levels. A separate five-point sequence measures prediction errors in physical pixels before clipping. Normalized error divides the mean by the display diagonal. The tracked percentage counts usable observations sampled by the exercise. A mean above 9.5% of the diagonal or tracking below 65% prompts a recommendation. These are engineering heuristics without clinical validation.
5. Coefficients, scaling, mean features, open-eye measurements, device context, date and a validation summary live in `gaze.calibration`. The screen, index, source, rotation, mirror flag, frame dimensions and scale must agree. A moved camera or another phone with the same reported properties may still require manual recalibration. The most recent map and up to 16 earlier contexts are retained. The lens also has to match for phone input. Reset disables the displayed mapping. Delete removes all maps from current settings. It cannot erase external sync history or backups.
6. Eye Gaze uses a speed-sensitive exponential filter, a small dead zone and screen boundaries. A single large jump suspends motion until a consistent sample arrives. Fixation Lock uses a 220 ms window and a larger exit radius. Smart Cursor checks eligible foreground controls and delays attraction to a stable candidate. Ambiguous candidates reset dwell. A long blink must start with a stable target and reopen near it. Click controls begin off. There is no wink binding. Optional scrolling requires the middle third of the top or bottom zone and a delay. Smart Cursor app exclusions are respected.
7. Hybrid follows the [MAGIC pointing concept](https://research.ibm.com/publications/manual-and-gaze-input-cascaded-magic-pointing). At pointer activation the cursor captures one stable gaze proposal and applies the offset to later hand coordinates. Smart Cursor can score nearby eligible UI Automation geometry. Direct look + pinch rechecks distance, foreground and candidate on confirmation. Gaze alone never confirms in Hybrid.
8. Pause and recording gates take priority. Air Strings bypasses the desktop dispatch path. Otherwise annotation takes the drawing channel. Air recording suspends the pointer. Hybrid can fall back to ordinary pointing. Stopping releases mouse input and closes initialized models. A single worker avoids competing motion commands at the cost of cumulative inference latency.

## Attribution and verification

The integrated Python implementation adapts eye-axis projection, both-eye averaging, stable calibration windows, least-squares mapping, smoothing, blink duration and dwell concepts from [Eye Control Mouse](https://github.com/sohaibbasharat1384/eye-control-mouse). See [its MIT notice](../EYE_CONTROL_MOUSE_LICENSE.txt) and the [original project MIT license](../LICENSE). Its GUI, installer and camera loop are not used.

Run from the project root in a fresh PowerShell session.

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest tests/test_gaze_integration.py tests/test_connect_controls.py -q
.\.venv\Scripts\python.exe -m pytest -q
```

The [Z fixture](../tests/fixtures/z_detected.json) contains 58 detector readings of time, x and y. It came from a translated [MediaPipe pointing still](https://storage.googleapis.com/mediapipe-assets/pointing_up.jpg) on a 640 × 480 canvas. This is detector-measured synthetic motion. No camera footage or human hand-drawn trace is bundled.

For manual verification use the same camera, resolution and seat for each comparison. Check each hand, swap dominance, cross the wrists, briefly hide each hand and release a drag. Try Z in a disposable window. Repeat with a different foreground window before confirmation to check refusal. Measure independent validation error. Alternate Hand and Hybrid trials and record hits, misses, incorrect selections and time. Test emergency pause in every mode. Check glasses, lighting, secondary displays and phone rotation separately. Real-user claims require actual trials.

## Change inventory

| Location | Purpose |
| --- | --- |
| New `gesture_control/gaze.py` | Face Landmarker, eye geometry, calibration, gaze and Hybrid input |
| New `gesture_control/gui/gaze_page.py` | Mode controls, full-screen tests, validation and heatmap |
| New `tests/fixtures/z_detected.json` and `tests/test_gaze_integration.py` | Measured detector trace and regression coverage |
| New `EYE_CONTROL_MOUSE_LICENSE.txt` and `docs/MULTIMODAL.md` | Reference attribution and implementation notes |
| `gesture_control/actions.py`, `controls.py`, `motion.py` | Relative hand steering, secondary hold and dispatch, Air recognition and migration |
| `gesture_control/os_control.py`, `steps.py` | Native minimize, step validation and safe simulation |
| `gesture_control/capture.py`, `engine.py`, `profile.py`, `self_test.py` | Timing, shared inference, local settings and packaged model checks |
| `gesture_control/gui/state.py`, `main_window.py`, `icons.py` | Display context, routing, dedicated navigation and icon |
| `gesture_control/gui/features.py`, `interaction_pages.py`, `page_practice.py` | Input-transparent feedback, diagnostics and hand exercise isolation |
| `scripts/download_model.py`, `scripts/build_exe.py` | Fetch and verify two models, include both and both license notices in packaging |
| `tests/test_smkgestura_redesign.py`, `README.md` | Check opt-in gaze in place of obsolete face-model prohibition, operating instructions |
| `SMKGestura.exe`, `_internal/` | Generated Windows application and supporting runtime. Keep the folders together. |

## Verification boundaries

A local Windows smoke check ran the installed MediaPipe models on a repeated 820 × 330 composite of public still images. It produced 478 face landmarks and left and right hand detections on the first and last frames. The median combined detector call took 81.8 ms for the final 20 of 25 iterations in that run. This excludes acquisition, Qt, rendering and OS input. It is not a webcam frame-rate or human accuracy result. A second run drove Hand, Eye and Hybrid through the shared engine using a simulated stream and emergency pause. The Qt exercise was also driven with synthetic features through nine training and five validation targets. The separate native minimize check used an explicitly supplied temporary Qt window handle because the desktop kept another window in front. Windows reported that test window minimized. Live capture, physical handedness, human validation error and foreground selection during a real Z remain field checks.

The Windows UI was exercised in both themes at narrow and wide sizes. Calibration opened and cancelled at 1280 × 720. Offscreen trial rendering at 150% scaling covered 920 × 620, 1280 × 720 and 1920 × 1080 logical sizes. Those checks do not measure comfort, gaze accuracy or operation across actual mixed-DPI monitors.
