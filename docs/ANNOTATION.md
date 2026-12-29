# Draw over your desktop

## First minute

1. Open SMKGestura. In **Gesture Lab**, find **Desktop annotation**. The picture and name show the pose assigned on this PC. On a new installation it is usually **Rock sign**. Raise your index and little fingers, curl your middle and ring fingers. If a custom action already uses that pose, the next free choice is **Call me**. Extend the thumb and little finger and curl the other three.
2. In **Workspace**, turn off Practice mode and press **Start tracking**. Leave tracking on. Switch to your PDF, browser or slides. You can minimize SMKGestura.
3. Hold the pictured pose for one second. Wait for the floating toolbar. Relax your hand and separate thumb and index. Point your index at the start of a line. Pinch thumb to index, move, then separate to finish. To click a toolbar icon, spread the index and middle fingers in a V and aim the index fingertip at the icon. When it highlights, join the fingertips briefly. Spread them again to reset. Mouse dragging works too.
4. Release the pose before repeating it. Hold the same pose for one second to close. Show an open palm briefly to resume ordinary gesture control. The underlying file has not been edited. Your ink reappears next time on that display until SMKGestura quits.
5. **Ctrl+Alt+A** toggles the overlay while the app is running. **Workspace → Annotate** also works. If the camera is stopped, these open mouse-only annotation. **Ctrl+Alt+G** interrupts annotation and pauses active tracking. Resume from Workspace. If shortcuts are unavailable, use the X at the right of the toolbar.

**Settings → Annotation → Configure annotation** changes the pose, hold, shortcut, default brush, color, size, opacity, toolbar dock and button size, display, close policy, laser fade, reach and smoothing. Use the small settings button beside Annotate for the same dialog. On Windows the app registers the shortcut with RegisterHotKey while running, including in the tray. If another application already reserved it, choose a different one. The shortcut accepts Ctrl+Alt or Ctrl+Shift plus one letter. The wheel combination and emergency pause are reserved. If every ready pose is taken, use the shortcut or free a gesture first. Recorded custom poses that closely resemble the toggle may take priority during desktop tracking.

## Toolbar, from left to right

![Light toolbar with geometry expanded](presentation_evidence/annotation_light.png)

![Dark toolbar with the color palette expanded](presentation_evidence/annotation_dark.png)

| Icon | Use |
| --- | --- |
| Six dots | Join the index and middle fingers over the grip, move, then spread to release. Mouse dragging also works. |
| Pointer | Pass normal mouse input through the transparent canvas while ink stays visible. Use a mouse or physical presentation keys to advance slides. Return to a brush to draw again. This mode keeps ordinary air-mouse injection suspended. |
| Selection | Touch the stroke or filled part. Drag to move. Shift-click to add or subtract objects. Drag the square to scale and the upper round handle to rotate. The second row offers duplicate, delete, text editing and rotation. |
| Pen nib | Open the brush row. Pen is round and solid, Pencil is thinner and lighter by default, Marker is broad with square ends, Highlighter starts translucent. Choose a variant in the second row. |
| Line | Pick a line, arrow, rectangle, rounded rectangle, circle, ellipse, triangle or hexagon. Pinch, move to preview and release. Tiny accidental shapes are discarded. |
| Eraser | Eraser cuts a strip, Object eraser removes touched objects and Area eraser clears a rectangle. Release to apply. |
| T | Choose a position, enter a label in the focused editor and choose Done. Select it to edit, move or delete it. Use size and Bold for typography, Fill for the background. |
| Laser | Point without pinching. The dot fades and is excluded from saved ink. |
| Colored disk | Select a swatch or custom color. For closed shapes and text, press Stroke to switch to Fill. Use No fill for outlines. The latest two custom colors are offered during the current overlay. |
| Sliders | Choose S, M or L, adjust size and opacity and inspect the preview. Fill has its own opacity. Select an existing object first to change it. Brush preferences are separate. |
| Curved arrows | Undo or redo completed changes, including clear, erasing and transformations. |
| Export | Open, Save or Save as editable JSON. PNG exports ink only. Screenshot and Copy screen include the desktop after explicit confirmation. |
| Three dots | Pan all ink, toggle visibility, clear, dock top/bottom, hide the toolbar for five seconds or open Settings. |
| Minus and X | Collapse and expand with plus, or exit the overlay. |

For a wheel shortcut, open **Automation → Command Wheel**, add or edit a sector, name it and set its action to **Annotate desktop**. Enable and save the wheel. The same action is available as the last step of a macro. Rehearsals produce no overlay command.

## Session and privacy

Keep is the default close policy. Clear discards that display's session on normal close. Ask prompts whether to discard ink. Emergency interruption preserves the current completed objects. To permanently end a session, save anything important, select Clear in the close policy and exit. Never rely on in-memory ink after quitting. Slides do not clear automatically. Use Clear between slides. No camera footage, ordinary desktop frames or ink files are saved automatically.

Screen export hides the overlay and toolbar, requests a single monitor image from Qt, then composites the ink. Check for sensitive notifications and other visible windows first. Clipboard images can be available to other applications. Protected windows can appear blank and secure desktops or exclusive full screen may prevent overlays. Prefer normal or borderless presentation windows. Ink is screen-relative and does not scroll with documents. One display is active at a time. Screen-sharing software capturing only one app may omit the separate overlay.

## Engineering notes

- **Input.** The existing MediaPipe pipeline provides indexed hand data and its calibrated pinch decision. `annotation.Input` runs before normal desktop dispatch. A continuous hold, a 1.2 second cooldown and four nonmatching readings gate reactivation. A missing hand interrupts a hold and cannot rearm it. Entering and leaving cancel queued commands and release cursor drags. A neutral hand is required before normal actions resume. The wheel and its sequences have their own arbitration. Only the live desktop engine attaches annotation input. The overlay itself has no camera.
- **Mapping.** The latest timestamped tip at index 8 passes through a One Euro filter. Reach scales the displacement from frame center. Clamped fractions map to the selected display's logical width and height. Two pinched samples after release start a stroke. Tracking loss, an interrupted sample sequence or stale input discards an incomplete stroke and resets smoothing. The toolbar uses the distance between extended index and middle tips (8 and 12) relative to palm size. Hold a V over the target for at least 45 ms and join the tips for at least 75 ms. The last aimed tool stays selected during the closing motion. Spread the fingers again to rearm. A separate top-level toolbar stays clickable in pass-through mode.
- **Graphics.** Qt paths use quadratic midpoint interpolation, line segments, vector arrowheads, closed geometry and font outlines. Path stroking creates a region filled in one pass so a highlighter does not repeatedly darken each sampled segment. Compositing uses alpha on a transparent premultiplied raster. The display device pixel ratio controls raster resolution. The image bounds clip rendering. Pan, move, uniform scale and rotation use affine transforms. Hit testing intersects a small probe with painted regions. Erasers transform masks into object-local coordinates and subtract them from stroke and fill. Ink stays editable after moving or rotating. Selection and the laser are separate transient paint passes.
- **Data.** A cached canvas reuses completed ink. Undo shares unchanged vector objects across up to 50 earlier states. There are limits of 2,500 objects and 250,000 combined points including cuts per drawing. Large erasure histories may slow rendering. Version 2 JSON contains display dimensions, object points, style, text, transforms and cut masks. Loading fits coordinates uniformly to the destination. The earlier version 1 line format can be imported. PNG is flat. Preferences live under annotation in the existing local settings file.

## Revision inventory

The original camera pipeline, mouse and media controls, custom gestures, application overrides, wheel, macros, practice, calibration, hand landmark inspector, permissions, tray and themes remain. See [test results and boundaries](TESTING.md). The existing MIT license and notice remain in the repository and Windows distribution.

**Created**

`docs/ANNOTATION.md`, `docs/presentation_evidence/annotation_dark.png`, `docs/presentation_evidence/annotation_light.png`, `gesture_control/annotation.py`, `gesture_control/gui/annotation_controller.py`, `gesture_control/gui/annotation_settings.py`, `gesture_control/gui/ink.py`, `gesture_control/gui/ink_toolbar.py`, `tests/test_annotation.py`

**Modified**

`README.md`, `SMKGestura.exe`, `docs/COMMAND_WHEEL.md`, `docs/COMPUTER_GRAPHICS.md`, `docs/CONTRIBUTIONS.md`, `docs/GESTURE_MACROS.md`, `docs/HCI_EVALUATION.md`, `docs/SYSTEM_ARCHITECTURE.md`, `docs/TESTING.md`, `docs/presentation_evidence/README.md`, `gesture_control/detection.py`, `gesture_control/engine.py`, `gesture_control/gui/editors.py`, `gesture_control/gui/icons.py`, `gesture_control/gui/main_window.py`, `gesture_control/gui/page_dashboard.py`, `gesture_control/gui/page_gestures.py`, `gesture_control/gui/page_system.py`, `gesture_control/gui/screen_tools.py`, `gesture_control/gui/state.py`, `gesture_control/gui/workflows.py`, `gesture_control/interaction.py`, `gesture_control/profile.py`, `gesture_control/steps.py`

**Removed**

`docs/ANDROID_INTEGRATION_HANDOFF.md`, `docs/DESKTOP_DELIVERY.md`, `docs/SPATIAL_WORKSPACE.md`, `gesture_control/geometry.py`, `gesture_control/gui/desks.py`, `gesture_control/gui/overview.py`, `gesture_control/gui/page_spatial.py`, `gesture_control/inputs.py`, `gesture_control/windows.py`, `gesture_control/workspaces.py`, `tests/test_desktop_workspace.py`
