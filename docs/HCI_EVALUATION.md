# SMKGestura — HCI design and evaluation

**Product:** SMKGestura

**Context:** Human-Computer Interaction and Computer Graphics
**Status:** Interface implementation reviewed in code. Human usability and live camera hardware evaluation remain pending.

## Interface structure

The application uses a compact brand and status header, horizontal Workspace / Gestures / Applications / Practice / Settings tabs, a contextual Tools menu for Calibration, Permissions, and Gesture Guide, and a bottom desktop status bar. The window retains native dragging, resizing, minimize, maximize, close, and system tray behavior. At narrower widths, navigation tabs retain icons and tooltips while hiding text.

Workspace gives most of its width to the live camera viewport. Tracking, hand presence, recognized gesture, operating mode, and measured frame rate appear as labeled inspector rows. The action toolbar provides Start/Stop, Pause/Resume, Practice mode, and Calibration. Practice mode continues to use the safe dry-run controller, and the emergency pause shortcut remains visible in the status bar.

Gestures uses a single vertical list. Each built-in or custom gesture has its own horizontal row with a shared technical hand diagram, instructions, action summary, enable control, and relevant actions. Practice opens the safe training page with that gesture selected. Secondary instructions and timing are hidden behind Details. Search and category filters reduce scanning effort. The available pose library and the gesture creation pose picker also use one item per row.

Applications uses a compact list with executable icons when a full executable path is available, a monogram fallback, current status, mapping summary, and actions. Settings groups appearance, camera, tracking, calibration, permissions, startup, and advanced preferences. There is no visible About interface. The repository LICENSE retains the original MIT copyright attribution.

## HCI reasoning

| Principle | Implemented behavior |
|---|---|
| Visibility of status | Camera and tracking states stay in the header; current recognition and measured FPS appear in the inspector. |
| Recognition over recall | Navigation tabs include icons and labels; tooltips name compact tabs; diagrams accompany gesture instructions. |
| Error prevention | Practice mode blocks real desktop actions; permissions remain explicit; custom gesture deletion retains confirmation and Undo. |
| Progressive disclosure | Gesture Details and the custom action editor reveal advanced information when requested. |
| Control and freedom | Start/Stop, Pause/Resume, Calibration, theme switching, and emergency pause remain available. |
| Gestalt grouping | A continuous viewport and inspector replace independent dashboard statistics; list rows use consistent columns and separators. |
| Keyboard access | Navigation buttons, controls, and pose selection can receive focus; pose choices support Enter and Space. |
| Air-mouse usability | Primary controls retain comfortable desktop hit areas and compact but selectable navigation targets. |

## Illustration system

Qt vector drawing now constructs the palm from an angular polygon and fingers from segmented straight bars. The same pose geometry powers stills and animated demonstrations, so a pose is not contradicted between pages. Gesture-specific highlights use Cyber Lime; arrows depict swipe direction; thumb orientation distinguishes up from down. Drawings render from a shared 100 by 100 coordinate system and adapt ink and substrate colors to Light and Dark themes. Pose geometry and captions should be checked against `recognizer.py`, `custom_gestures.py`, and `profile.py` when recognition behavior changes.

## Verification record

Automated tests can verify state wiring, theme persistence, navigation routes, list filtering, and safe practice behavior. They cannot establish webcam accuracy, display scaling quality, or usability scores. Live camera tests, multiple DPI settings, air-mouse pointing, and user observation should be conducted on supported Windows hardware before claiming those outcomes.
