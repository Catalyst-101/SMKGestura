# Macro Studio

Open **Automation → Macro Studio**. A final Workspace step may open a dedicated mode or restore a saved profile after confirmation. Configure the profile's layout to apply a named arrangement. Applications and permission rules remain in force. A successful profile restore can separately offer an enabled, unscoped follow-up macro. Workspace steps are excluded from follow-ups to prevent recursion. See [Spatial View](SPATIAL_WORKSPACE.md).

Choose **Create macro**. Set a unique name, optional description and lower-case executable name for scope, or leave scope blank. Append 1–12 poses in order. Remove last to revise the trigger. Use the step editor to add, move or remove up to 32 actions. **Cancel** discards the copy. Duplicate requires a distinct name and trigger or scope. Disable in Edit to free the first pose.

Example for rehearsal only — Peace → Fist, play/pause, wait 600 ms, set volume to 30%. A matching first pose takes precedence over its normal gesture, including pointer and volume entry. Choose deliberately. A practical presentation workflow is a trusted presentation executable, a bounded wait and a slideshow shortcut. The delay cannot guarantee readiness or focus. Review the foreground window before sending input.

**Dry run** starts from stopped tracking. Perform the sequence. The next pose appears above status. Return briefly to an unclassified relaxed hand between identical poses. Match the app scope if set. **Cancel run** stops the test. For real actions, start desktop tracking and perform the sequence, or use **Run macro** and confirm. Esc cancels remaining steps. Ctrl+Alt+G pauses. Completed input cannot be undone.

## Algorithm and safeguards

`Sequence.feed` maintains a prefix, compatible candidates and timestamps. Four identical readings emit a rising event. Continued holding emits no repeats. The inter-pose gap (0.3–10 s) and total window (up to 60 s) filter candidates. A shorter complete prefix waits while longer matches remain. Timeout selects that pending match. Another event commits to extending it, with a wrong event resetting the chain. An exact scoped match outranks a global tie. Hand loss and focus change cancel pending sequences. Cooldown is per ID (0.2–120 s).

Storage uses stable IDs and validated dataclasses in the profile. Missing custom poses prevent execution. A deleted or disabled macro leaves its wheel reference unavailable until reassigned. The editor rejects duplicate triggers in the same scope. A dry run checks permissions, too.

StepRunner checks all permissions before launching one worker, then checks each step. Supported types are built-in keyboard actions, validated keyboard chords, typing, local .exe launch, HTTP(S), wait (up to 30 seconds) and volume percent (0–100). Windows audio uses a thread-local COM endpoint. Cancel interrupts waits. Key chords release keys in reverse order. Failed steps stop the workflow and log errors. Already submitted OS calls may finish. App scope is checked at dispatch and can change after a launch. Treat saved automation like sensitive local data. Avoid secrets, untrusted executables and shortcuts that open command shells.
