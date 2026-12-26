# Interaction upgrade · design and evaluation

See [the user guide](../README.md#try-the-new-controls) for defaults and [Connect](../web/README.md) for deployment and privacy.

## What runs where

- **Input.** The desktop controller in `gesture_control/gui/state.py` selects the existing CameraStream or the PhoneSource adapter in `phone.py`. WebRTC starts on a separate asyncio thread. The aiortc receiver accepts one video track and PyAV converts it to BGR. A condition protects one replaceable latest-frame slot. The adapter timestamps at receipt, drops frames older than 350 ms, rotates by quarter turns and uses the ordinary mirror, resize and RGB preprocessing. Timestamps do not measure network latency.
- **Tracking.** In `detection.py`, dual mode requests two hands. Candidate assignments penalize disagreement with mirrored handedness and recent wrist position. Low handedness scores are filtered. Separate One Euro filters and recognizers keep one hand's motion and pinch state out of the other. Hand crossings and occlusion can still confuse identity.
- **Routing.** `engine.py` coordinates pause, calibration, annotation, the interaction router in `controls.py`, existing wheel and sequence logic, and the original action mapper. Ink takes priority. Air recording consumes ordinary controls. For combined zoom, the change in palm distance must exceed 0.085 in normalized image coordinates. Secondary actions use a 320 ms hold. Permission and app checks still gate actions. Stopping closes capture and releases the pointer. Phone frame timeouts clear active interactions before the stream is declared stale.
- **Air.** `motion.py` smooths index movement, ignores displacements under 0.006 and interpolates 64 equally spaced arc-length positions. Centering and dividing by the largest extent remove location and scale. The algorithm keeps orientation and temporal order. Closed paths may shift their starting sample. The best mean point-distance score must pass the user threshold and lead the runner-up by more than 0.055. Scores indicate geometric similarity, not measured accuracy. Short traces and incomplete loops are rejected. A partial line can still resemble a shorter completed swipe.
- **Cursor.** `assist.py` queries the foreground window through Windows UI Automation on a worker. It checks control type, enabled and offscreen state, bounds and clickable points. It examines up to 450 enabled results per pass, at most once per 450 ms. Cached geometry expires after 1.3 s. Distance, a velocity projection, target size and an incumbent bonus guide selection. Precision reduces gain near small targets. Bubble selection uses nearest rectangle distance and bounds its displayed radius by the next target. No selection generates a click. `actions.py` handles confirmation, physical desktop coordinates and dragging. The overlay converts to Qt screen coordinates. Moving windows, custom canvases, overlapping targets and uneven monitor layouts can reduce precision.
- **Feedback.** `gui/features.py` renders paths, target boxes and bubbles with a transparent click-through Qt widget. Capture and test use the same recognition pipeline with desktop output disabled. Custom templates are normalized points stored with local settings. Profiles can also contain sensitive action text. Do not publish the user data folder.

The implementation uses original code informed by the [$1 recognizer](https://depts.washington.edu/acelab/proj/dollar/), [AirMouse](https://github.com/SessionGoblin/airmouse), [Bubble Cursor](https://www.tovigrossman.com/BubbleCursor/) and [Hunt and Peck](https://github.com/zsims/hunt-and-peck). Existing MIT credit is preserved in LICENSE. The Windows distribution includes third-party notices.

## Evaluation protocol

Obtain consent, use a non-sensitive test account and offer breaks. Record aggregate task events only. Use identical equipment, light and camera placement. Give practice trials and counterbalance condition order. Keep tasks short and offer single-hand alternatives. Report sample sizes, exclusions and incomplete trials.

| Comparison | Matched task | Measures |
| --- | --- | --- |
| Plain vs assisted pointer | Select randomly ordered near and far targets of several widths. Repeat with Bubble enabled. | Time, misclicks, distance from target at confirmation, overshoot and corrections. Compare by Fitts index log2(1 + distance / width). |
| One vs two hands | Select, scroll and select again. Repeat after deliberately lowering the second hand. | Completion time, unexpected actions, mode errors, comfort and fatigue. |
| Static vs air | Assign equivalent harmless actions. Prompt equal numbers of commands and include rest intervals. | Correct first attempts, confusion matrix, false triggers per idle minute, rejected attempts and recall. |
| Webcam vs phone | Match framing and repeat pointer tasks, camera switching, network loss and recovery. | Received FPS, inference time, successful trials and reconnect time. Use an external synchronized observation for motion-to-screen latency. |

Ask for effort and satisfaction ratings after each condition. Report per-person medians and error counts before aggregating. Do not convert software test passes into usability or recognition rates.

Before a demonstration, check a real phone's permission denial, front and rear orientation, a moving hand, loss of Wi-Fi while dragging, pause, annotation exit, scaling on each monitor and recovery to a local webcam. A fake camera can validate transport but cannot validate these physical behaviors.
