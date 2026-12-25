# Provenance and responsibilities

## Desktop workspace revision

- **Original upstream** — Agni-glitch's MIT foundation is retained. The original notice remains in LICENSE. The table below records the earlier development boundary.
- **Earlier SMKGestura** — the branded shell, gesture configuration, app rules, command wheel, macro rehearsal, desktop permissions and live 3D hand inspector preceded this revision. Calibration and custom gestures remain. The previously removed Intelligence assessment was absent and has not been reintroduced.
- **This revision** — real-window spatial projection, placement drafts and undo, profile storage and opt-in co-occurrence counts, transparent annotations, target-checked keyboard, local event routing, two-hand resize and Windows integration tests. Shared transform and hand-ordering logic was retained from the experimental work.
- **Removed from the uncommitted experiment** — standalone drawing and modelling, sketch extrusion, sign interpretation and its speech, training, model assets, dedicated UI, tests and notes. No upstream license or original attribution was removed. See [delivery inventory](DESKTOP_DELIVERY.md).

### Earlier checkpoint

The upstream HandGestureSoftware foundation retains its [MIT license](../LICENSE) and **Copyright (c) 2026 Agni-glitch**. Keep that notice with distributed copies. Dependencies and the MediaPipe task retain their own terms.

| Layer | Work already present or added |
|---|---|
| Foundation | The existing desktop project supplied camera acquisition, landmark detection, pose classification, filtering, desktop actions and settings. The pre-upgrade code already supported ordered steps, permissions, custom gestures, calibration, per-app routing, practice and emergency pause. |
| Earlier SMKGestura work | Branding, geometric logo, Cyber Lime themes, horizontal navigation, camera Workspace and inspector, illustrated one-per-row gesture library, guide, practice UI and application profiles were present at checkpoint ec71262. See also 4415ecb and 7695c8a for earlier integration and UI changes. |
| This working tree | Interaction arbitration, configurable cursor wheel, ordered pose recognition, macro editor and rehearsal, interruptible worker improvements, percentage volume step, live world projection, tests, screenshots and technical notes. |

These are functional boundaries. The checkpoint alone cannot establish individual authorship or exactly which earlier revision introduced each inherited feature. Confirm roles, names and registration numbers with the team. Suggested evidence for each member is a change, a design decision and a test they can explain. The team did not train the MediaPipe landmark model.
