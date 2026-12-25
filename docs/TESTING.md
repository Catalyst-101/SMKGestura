# Verification and hardware checklist

## Desktop annotation revision

The starting suite passed 461 tests. Removing the 24 cases dedicated to the retired tools left 437. The first regression run identified a missing ready-pose label in the gesture library. Restoring the pose name on the annotation row fixed it. The Windows offscreen run passed **464 tests** (437 retained plus 27 annotation cases). Run `.\.venv\Scripts\python.exe -m pytest -q --tb=short` or target `tests/test_annotation.py`. Ruff checked the changed Python files. The isolated PyInstaller build passed --self-test.

The tests exercise release, hold, cooldown, action isolation, configuration migration, stroke boundaries, selection and transforms, erasure, alpha, editable file loading, PNG, toolbar hit testing, themes and pause. Hand samples in these tests are synthetic. A separate recognizer probe assembled Rock sign and Call me from stored landmark fixtures. Both opened and closed the annotation gate. This is not a measured physical success rate.

Windows integration probes at 150% scaling used Chrome, VS Code, a test PDF in Edge and a blank PowerPoint presentation. With a programmatically drawn arrow on the overlay, Win32 foreground checks confirmed that the original app kept focus. Windows hit testing returned the overlay in pen mode and passed through the canvas in Pointer mode while the toolbar remained visible. The label dialog gained focus and accepted a test label. A packaged shortcut probe initially missed injected key events through the Python hook. Windows native hotkey registration replaced that path. In the rebuilt executable, two injected Ctrl+Alt+A chords opened and closed the overlay with foreground focus preserved. The application exited normally. A real camera session using dry-run desktop output entered the annotation branch and exited on controller pause, then resumed. No footage or desktop images were retained. The two images in the annotation guide capture the toolbar widgets only.

Remaining manual checks include sustained hand use and accuracy, physical shortcut conflicts, mixed-DPI displays, actual slide show and screen-sharing capture behavior, end-to-end clipboard and screenshot output and protected content. Earlier records follow.

Use PowerShell at the repository root with the existing virtual environment.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_interaction_upgrade.py -q
.\.venv\Scripts\python.exe app.pyw --self-test "$env:TEMP\smkgestura-check.txt"
.\.venv\Scripts\python.exe scripts\visual_review.py --evidence
```

The last command overwrites the generated PNGs using a temporary profile. Windows Qt supplies the fonts. The visual check uses no camera. See [evidence notes](presentation_evidence/README.md). The self-test runs blank-frame inference, checks the DirectShow backend and constructs the OS adapter. It cannot prove a gesture was recognized.

## Run record

- Before editing, 413 tests passed. After first integration the same 413 passed. The current suite passed 437 tests in 55.22 seconds, including 24 additional cases.
- The entry point self-test returned OK. A dry-run shared-engine check on the configured camera received 26 frames, detected a hand in zero frames and cleared the snapshot on exit. No pictures were saved. No live pose, accuracy, latency or user satisfaction claim follows.
- New tests cover sector math and hysteresis, confirmation consumption, loss, focus, cancellation, permissions, sequence ambiguity, worker ordering and interruption, projection, settings, dry controllers and a simulated engine pause/shutdown.

## Additional offline checks

- Replayed the existing assets_victory and assets_fist world/image landmarks through GestureEngine._recognize and Interaction.update, five readings each. A Peace to Fist test dispatched one simulated mute, a 100 ms wait and simulated 30% volume. All 38 recorded world arrays produced finite projected coordinates at three orientations. This exercises known inputs, without measuring recognition accuracy.
- A Windows Qt hidden-window review navigated the tabs at 760 and 1240 logical pixels, switching theme. With QT_SCALE_FACTOR=1.5 Qt reported device pixel ratio 2.25. Checked the right bounds of visible buttons in Workspace, Command Wheel and Macro Studio. No right overflow was detected in those cases. Real monitor transitions and mouse hit testing remain pending.
- All 32 evidence PNGs decoded, relative Markdown links resolved, and Ruff and Git whitespace checks passed on the changed sources.

## Pending manual checks

Use a consenting operator in a clear space with a non-sensitive foreground app. Start with practice. For each row record Windows version, camera, scaling, theme, observed result, pass/fail and issue reference. Stop immediately on unintended input.

- [ ] Start via app.pyw. Verify camera permission denial, unplug/reconnect, stop and shutdown, old profile and theme persistence.
- [ ] In practice check pointing, pinch click and release, drag, double-click, volume exit, fist, peace, swipes, custom poses, per-app scope and calibration.
- [ ] Open the saved wheel from an idle hand by pose and keyboard. Test a minimized window, tray, screen edges, multiple monitors, focus retention and 100%, 125%, 150% and 200% scaling.
- [ ] Check every direction, boundary jitter and central dead zone. Confirm once with pinch. Verify no click. Test cancellation by pose, Esc, inactivity, focus change, hand loss, stop and emergency pause.
- [ ] Create, duplicate, change and delete scoped macros. Test wrong, repeated, slow and shared-prefix triggers. Verify dry run has no effects. With consent use a harmless real shortcut in an empty editor. Cancel during wait and revoke permission. Check no stuck keys.
- [ ] Compare live camera and 3D articulation, all five fingertips, missing-hand clearing, drag, zoom, reset, perspective, grid and numbering. Check CPU load and UI latency on target hardware.
- [ ] Check keyboard focus, narrow windows, both themes, readability, fatigue breaks and accessibility. Complete [the participant protocol](HCI_EVALUATION.md).
