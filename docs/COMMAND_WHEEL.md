# Command Wheel

Open **Automation** for the desktop wheel. Choose a Workspace step in the ordered action editor to enter Spatial View, Arrange, Annotate, Keyboard or request a named profile. Put this step last. Window management permission is required. Rehearsals do not launch tools. The [local wheel](SPATIAL_WORKSPACE.md) in Spatial View has its own context, open-palm hold and F8 shortcut.

1. Stop tracking. Open Command Wheel, enable it and save. The three-finger activator raises index, middle and ring while folding the little finger. It has no default desktop binding. A ready pose assigned to a custom gesture is reserved. Alternative poses are rock, call and little finger.
2. Start **Practice wheel** for simulation or start desktop tracking from Workspace. With a visible hand in idle mode, hold the pose for four processed readings or press **Ctrl+Alt+W**. Shortcut syntax is `<ctrl>+<alt>+w` or Ctrl+Shift plus a letter. Restart tracking for hotkey changes. Ctrl+Alt+G is reserved.
3. Move the palm relative to the activation position. Wait for a highlighted sector, then form the volume pinch with the other three fingers extended. A held pinch carried into a new sector cannot confirm it. Return to neutral afterward.
4. Use a fist or Esc to cancel. Hand loss, foreground change, inactivity, pausing and stopping also dismiss the wheel. Practice wheel again stops rehearsal.

Select a sector on the preview or use the list. Edit its label, icon, steps or linked enabled macro. Earlier/Later reorder. Add and Remove keep 4–8 sectors. Reset restores a draft. **Save wheel** commits. Default media commands use existing keyboard actions. The **Set volume** step needs volume permission. Assign desktop switching, an HTTP(S) URL, local executable, text or shortcut through the same editor. Check Tools → Permissions.

## Geometry and HCI

Activation stores palm origin and foreground identity. The nonactivating Qt overlay appears at the cursor, clamped to that screen's available rectangle. Displacement is `(aspect × Δx, Δy)` in image-height units. Inside radius 0.075 by default no sector is selected. Outside, `atan2(dx, −dy)` starts at twelve o'clock and increases clockwise. Round to the nearest sector modulo N. Retain the previous selection within 0.58 sector widths of its center to reduce boundary flicker. Changes reset inactivity time (default 8 s). A new four-reading confirmation dispatches exactly one workflow.

These are logical phases in `Interaction.update`, including activation, navigation, arming, confirmation or cancellation and a 650 ms block plus release. The active sector, central text and practice option support recognition and error prevention. Screen edges can shift the visual center. Physical multi-monitor placement and aim times need testing.
