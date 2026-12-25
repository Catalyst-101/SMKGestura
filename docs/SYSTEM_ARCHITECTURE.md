# SMKGestura interaction architecture

## Desktop annotation

The desktop engine shares its detector with the overlay. The control path is `engine.py → annotation.Input.route → gui/annotation_controller.py → gui/screen_tools.py`. The GUI polls a latest-sample slot and drops stale data. `gui/ink_toolbar.py` renders the independent control surface, `gui/ink.py` holds vector objects, undo and serialization, and `gui/annotation_settings.py` edits preferences. The wheel and macro path uses the permission-aware StepRunner with a live-only callback. See [mode arbitration and safety](ANNOTATION.md).

Run `app.pyw` for the profile-backed desktop UI. `main.py` creates its own default bindings. See [diagrams](presentation_evidence/diagrams.md) for the system and interaction paths.

## Data flow and ownership

1. `gui/state.py` owns the saved profile and one EngineController. Start checks camera permission and creates a worker with its own profile copy. Practice, capture, wheel rehearsal and macro tests use DryRunController. Desktop control uses SystemController. The CLI has separate startup options.
2. `capture.py` reads and mirrors frames on the capture thread. The engine thread calls HandDetector once per sampled frame. Image coordinates drive the HUD, palm navigation and cursor. Filtered world coordinates drive angles, normalized distances and the 3D view. Hand detection and recognition remain shared.
3. `engine.py` checks the stop and pause events, applies queued profile changes and guards calibration/recording. `recognizer.py` supplies a GestureReading. In idle mode a free label may be replaced by a ready pose or recorded custom match.
4. `interaction.py` consumes exclusive interactions before ActionMapper. A consumed frame resets ordinary gesture stabilization and swipe accumulation. Pointer and volume retain their existing exit rules. Finish either mode before using the wheel or starting a macro.
5. `router.py` selects enabled bindings, checks application scope and permissions. Macros use their own ordered steps, with an optional foreground executable constraint. They obey the scope block and share the same permission-aware StepRunner. A connected app override changes ordinary bindings, not macro contents.
6. `gui/main_window.py` reads the latest immutable-by-convention tuple on a 40 ms Qt timer. The engine replaces that tuple, including a copy of 21 world points. Slow rendering drops intermediate samples. Existing camera and stats signals remain throttled. Qt owns painting. The desktop overlay accepts neither focus nor mouse input.

## Priority and failure paths

Stop and emergency pause cancel the runner, reset pending tools and release the pointer through ActionMapper. Sampling inhibits control across preparation and measurements. A busy worker, wheel navigation and sequence prefixes reserve input before ordinary dispatch. A held pose must be released after completion. Esc cancels pending work, while Ctrl+Alt+G pauses or resumes tracking. Camera loss clears the model and abandons incomplete commands. Failure to register global keys is logged. Use Workspace or tray controls if shortcuts are unavailable.

Settings save by temporary file replacement. Older settings omit the new keys and load a disabled wheel and empty macros. Invalid macro entries are skipped and an invalid wheel falls back to disabled defaults. Back up settings before hand editing. No new runtime packages or second camera are needed.
