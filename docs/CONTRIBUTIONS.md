# Provenance and responsibilities

The desktop annotation revision adds hold and release arbitration, an independent toolbar, transparent drawing and pointer modes, editable vector geometry, object history, local files and tests. It reuses the existing landmark detector, filter, wheel, themes and profile storage. Original attribution is unchanged.

The upstream HandGestureSoftware foundation retains its [MIT license](../LICENSE) and **Copyright (c) 2026 Agni-glitch**. Keep that notice with distributed copies. Dependencies and the MediaPipe task retain their own terms.

| Layer | Work already present or added |
|---|---|
| Foundation | The existing desktop project supplied camera acquisition, landmark detection, pose classification, filtering, desktop actions and settings. The pre-upgrade code already supported ordered steps, permissions, custom gestures, calibration, per-app routing, practice and emergency pause. |
| Earlier SMKGestura work | Branding, geometric logo, Cyber Lime themes, horizontal navigation, camera Workspace and inspector, illustrated one-per-row gesture library, guide, practice UI and application profiles were present at checkpoint ec71262. See also 4415ecb and 7695c8a for earlier integration and UI changes. |
| This working tree | Interaction arbitration, configurable cursor wheel, ordered pose recognition, macro editor and rehearsal, interruptible worker improvements, percentage volume step, live world projection, tests, screenshots and technical notes. |

These are functional boundaries. The checkpoint alone cannot establish individual authorship or exactly which earlier revision introduced each inherited feature. Confirm roles, names and registration numbers with the team. Suggested evidence for each member is a change, a design decision and a test they can explain. The team did not train the MediaPipe landmark model.
