# Verification and hardware checklist

## Spatial upgrade verification

After cleanup, 437 existing tests passed. The integrated Windows offscreen run passed **461 tests** in 34.31 seconds, including 24 workspace cases. Run `.\.venv\Scripts\python.exe -m pytest -q --tb=short` with QT_QPA_PLATFORM set to offscreen. The new tests use synthetic events, temporary storage and mocked window operations. They cover discovery filters, work-area math, perspective selection, restore and undo, counts, ink, keyboard guards, legacy settings, pause, lost hands, two-hand scaling, swipes, exclusive routing and step permissions. Ruff checked the changed Python files. Both the isolated PyInstaller bundle and the repository executable returned OK from --self-test.

Windows probes used an independently launched disposable editor. Discovery, DWM registration, activation, minimize, maximize, restore, half-width placement, profile application, undo to original bounds, a programmatically supplied annotation stroke, one virtual letter received by the intended editor and a confirmed close request were exercised. A live camera session in spatial dry-run mode emitted samples, stopped emitting on pause, resumed and shut down. Theme and size checks used fixture windows. These checks do not measure physical gesture accuracy or prove thumbnail content for every app.

Still test actual hands across the full flow, multiple physical monitors and mixed DPI, busy and elevated apps, delayed relaunch, long sessions, live presentations, secure content and the packaged app on a clean PC. Use non-sensitive windows and confirm focus before typing. Prior test records below are historical.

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
