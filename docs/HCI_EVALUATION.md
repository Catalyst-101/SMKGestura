# SMKGestura — HCI design and evaluation

## Spatial View evaluation tasks

Use a disposable editor and a sample PDF. Compare mouse and gesture input in counterbalanced order after one practice round. Test both themes, small windows and different monitor scales. Ask participants to select an app, place two apps and undo, restore a profile, mark a paragraph and erase it, then type a short non-sensitive phrase. Switch foreground apps mid-entry and interrupt a drag. Record success, time, corrections, wrong-target actions, accidental activations, recovery and discomfort. Offer breaks and keyboard alternatives. Obtain consent before collecting results. No new participant scores are claimed.

The large viewport supports direct manipulation. Selected outlines, camera labels, draft and paused text communicate state. Icons and menu names support recognition. Large keys and adjustable reach target pointing difficulty (Fitts). One spatial tab with contextual menus limits simultaneous choices (Hick). Proximity groups window actions with the selection (Gestalt). Preview, explicit Apply, confirmation, undo, permission checks and focus-loss blocking support error recovery. Test whether these choices actually help users, including people unable to sustain a pinch or show two hands.

**Product:** SMKGestura

**Context:** Human-Computer Interaction and Computer Graphics
**Status:** Interface implementation reviewed in code. Human usability and live camera hardware evaluation remain pending.

## Interface structure

The application uses a compact brand and status header, horizontal Workspace / Gesture Lab / Command Wheel / Macro Studio / Applications / Practice / Settings tabs, a contextual Tools menu for Calibration, Permissions, and Gesture Guide, and a bottom desktop status bar. The window retains native dragging, resizing, minimize, maximize, close, and system tray behavior. At narrower widths, navigation tabs retain icons and tooltips while hiding text.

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


## Upgrade review against Nielsen's heuristics

1. **Status.** The selected sector and its name, expected next pose, and step number communicate state.
2. **Real-world match.** Moving up selects the upper sector. The 3D model follows the observed pose.
3. **Control.** Cancel pending actions or disable macros. Previously delivered keystrokes cannot be withdrawn.
4. **Consistency.** Wheel and sequence dialogs reuse the action editor, icon family and theme. Keep permission names consistent with Settings.
5. **Prevention.** Dead zone, deliberate confirmation, hysteresis and preflight address distinct errors. Test accidental activation separately.
6. **Recognition.** Illustrated sequences and a labeled preview reduce memorization. Users still need to remember the global shortcut outside the app.
7. **Flexibility.** App scopes, repeated poses, adjustable gaps, cooldowns and keyboard view controls support varied workflows.
8. **Minimalism.** One viewport, optional split, and grouped editor fields limit simultaneous information.
9. **Recovery.** Missing pose, disabled link and permission messages direct users to edit or authorize a specific action.
10. **Help.** Pose demonstrations, practice and feature guides explain prerequisites. Test whether a novice finds them without help.

**Design hypotheses.** Fitts's Law motivates short relative movements and large sectors. Hick's Law motivates a small configurable command set. Gestalt proximity groups each pose with its label, and a common region groups steps. Direct orbit manipulation gives fast visual feedback. These are hypotheses for evaluation. Compare four versus eight sectors and keyboard versus hand under counterbalanced order. Offer rest breaks and conventional input. A user who cannot comfortably sustain a pinch may prefer Peace confirmation or a keyboard. Do not assume universal motor accessibility.

## Participant form (blank)

Participant code ____  Date ____  Consent to observation ____
Experience ____  Preferred hand or input ____  Accommodation requested ____  OS / camera / display scaling ____  Lighting ____
Explain camera processing, storage and deletion. Use a disposable profile and harmless practice commands. No video recording. Allow withdrawal without penalty. Separate assisted trials and skipped tasks. Stop if the participant feels discomfort.

| Task and success condition | Unassisted / assisted / failed / skipped | Seconds | Errors / unintended actions | Notes |
|---|---|---|---|---|
| 1 Start tracking and see a tracked hand | | | | |
| 2 Open the wheel in rehearsal | | | | |
| 3 Select the requested sector and confirm once | | | | |
| 4 Cancel a different selection without dispatch | | | | |
| 5 Save a two-pose macro and verify order | | | | |
| 6 Match the sequence once in dry run | | | | |
| 7 Rotate, zoom and reset the live 3D hand | | | | |
| 8 Switch both themes and verify persistence | | | | |
| 9 Pause pending work with Ctrl+Alt+G and verify cancellation | | | | |

Time from instruction to success or stop. For radial selection start at wheel appearance. Count incorrect commands, retries and unintended activations separately. Report unassisted completions / eligible tasks, sequence completions / starts, unintended activations / controlled opportunities and median task times. Report sample sizes, missing data and fatigue. Satisfaction (1-5) ____  Discomfort before / after ____  Hardest step ____  Suggested change ____.

## System Usability Scale response sheet

Rate each statement from 1 (strongly disagree) to 5 (strongly agree) after the tasks. Use the standard SUS wording for a formal study. Reference: John Brooke, SUS: A quick and dirty usability scale (1996).

1. I think that I would like to use this system frequently. ____
2. I found the system unnecessarily complex. ____
3. I thought the system was easy to use. ____
4. I think that I would need the support of a technical person to be able to use this system. ____
5. I found the various functions in this system were well integrated. ____
6. I thought there was too much inconsistency in this system. ____
7. I would imagine that most people would learn to use this system very quickly. ____
8. I found the system very cumbersome to use. ____
9. I felt very confident using the system. ____
10. I needed to learn a lot of things before I could get going with this system. ____

For complete responses subtract 1 from each odd answer and subtract each even answer from 5. Multiply the sum by 2.5. Report a 0-100 score separately from accuracy. No responses or scores have been collected here.
