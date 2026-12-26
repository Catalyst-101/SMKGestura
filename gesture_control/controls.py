"""Exclusive interaction routing, downstream of pause and desktop ink."""

import ctypes
import math
import sys
from collections import deque

import cv2

from .assist import Assist
from .custom_gestures import ready_pose_of
from .motion import Air
from .recognizer import HAND_CONNECTIONS, GestureRecognizer
from .steps import Step, validate_step


class Controls:
    def __init__(self, e):
        self.e = e
        self.air = Air()
        self.assist = e.mapper.assist = Assist()
        self.assist.settings = e.profile.features
        self.other = GestureRecognizer(e.cfg.recognizer)
        self.secondary = None
        self.status = "Waiting for hands"
        self.practice = False
        self.lab = ""
        self.events = deque(maxlen=80)
        self.monitor = ()
        self.cooldowns = {}
        self.uncertain = False
        self.cursor_state = "Tracking Lost"
        self.secondary_pose = ""
        self.secondary_progress = 0
        self.pinch_start = None
        self.was_down = False
        self.skip = False
        self.reset()

    def reset(self):
        self.assist.reset()
        self.assist.precise = False
        self.assist.allowed = False
        self.other.reset()
        self.key = None
        self.secondary_pose = ""
        self.secondary_progress = 0
        self.was_down = False
        self.distance = None
        self.scroll = None
        self.latched = False
        if self.air.since is not None and not self.air.active:
            self.air.state = "Idle"
            self.air.view = ((), "", 0)
        self.air.since = None
        if self.air.active:
            self.air.finish(self.t)

    def event(self, action, elapsed=0, position=None):
        if self.lab == "dual":
            self.events.append((action, elapsed, position))

    def report(self, hand, r, status, t):
        e = self.e
        pose = (e.ready or r.gesture.value) if r else ""
        if not getattr(r, "pinch_active", False):
            self.pinch_start = None
        elif self.pinch_start is None:
            self.pinch_start = t
        if status.mouse_down and not self.was_down:
            self.event(
                "Select",
                (t - (self.pinch_start if self.pinch_start is not None else t), self.assist.precise),
                status.cursor,
            )

        self.was_down = status.mouse_down
        if e.mapper.paused or self.key == "Freeze":
            state = "Cursor Paused"
        elif self.air.active or self.air.since is not None:
            state = "Air Commands"
        elif not hand:
            state = "Tracking Lost"
        elif status.mode.value == "POINTER":
            state = "Precision Mode Active" if self.assist.precise else "Pointer Mode Active"
        elif not e.router.is_enabled("pointer_mode"):
            state = "Pointer disabled in Gestures"
        elif not e.router.has_permission("mouse") and not self.practice:
            state = "Mouse permission required"
        elif pose == "POINTER":
            state = f"Hold point {status.hold_progress:.0%}"
        else:
            state = "Pointer Mode Inactive"
        self.cursor_state = state
        if self.e.profile.features.dual:
            self.status = state + "  /  Secondary · " + (self.secondary_pose or "absent")
        self.monitor = (
            (pose, getattr(hand, "score", None), state, status.hold_progress),
            (
                self.secondary_pose,
                self.secondary.score if self.secondary else None,
                self.key or "Off",
                self.secondary_progress,
            ),
            status.cursor,
            self.uncertain,
        )

    def execute(self, items):
        e = self.e
        if e.toggle_pause.is_set() or e.mapper.paused or e.inhibit or e.sampler or (e.ink and e.ink.active):
            return
        steps = [Step(**s) for s in items]
        error = e.router.scope_block() or next((validate_step(s) for s in steps if validate_step(s)), None)
        if not error and not self.practice:
            error = e.router.runner.run(steps)
        if error:
            self.air.view = ((), "Blocked · " + error, self.t)
        elif self.practice:
            path, message, at = self.air.view
            self.air.view = (
                (path, "Practice · " + message, self.t)
                if at == self.t
                else ((), "Practice · " + steps[0].value, self.t)
            )

    def route(self, r, h, t):
        self.t = t
        e = self.e
        f = e.profile.features
        m = e.mapper
        a = self.assist
        a.settings = f
        a.precise = False
        a.allowed = False
        a.virtual = None
        if not f.smart and a.cache:
            a.close()
        if m.mode.value == "POINTER" and sys.platform == "win32" and not self.practice and hasattr(e.os, "_mouse"):
            a.virtual = tuple(ctypes.windll.user32.GetSystemMetrics(i) for i in range(76, 80))
        right_enabled = f.right != "Off" and m.mode.value == "POINTER"
        if self.skip or not (f.air or f.smart or f.dual or self.air.training or right_enabled):
            return False
        if m.mode.value == "POINTER" and not self.practice and e.router.mode_block("pointer_mode"):
            m.set_paused(False, t)
            self.reset()
            return True
        if not self.lab and (e.tools.active or e.tools.sequence.path or (e.router.runner.busy and not self.air.block)):
            self.reset()
            return False
        pose = r.gesture.value if r else ""
        sec = ""
        s = self.secondary
        if f.dual:
            if s:
                rr = self.other.recognize(s.world, s.raw_image, s.aspect)
                sec = (
                    ready_pose_of(rr, s.world, s.raw_image, s.aspect, e.cfg.recognizer.fist_thumb_max_ratio)
                    or rr.gesture.value
                )
            else:
                self.other.reset()
            self.status = f"{f.dominant} · {e.ready or pose or 'absent'}    /    Other · {sec or 'absent'}"
        self.secondary_pose = sec
        action = f.secondary.get(sec, "Off") if f.dual else "Off"
        corner = (
            pose == "OPEN_PALM"
            and r.palm_center[1] < 0.4
            and (r.palm_center[0] < 0.33 if f.corner == "Left" else r.palm_center[0] > 0.67)
        )
        trigger = bool(r and (corner or action == "Air"))
        if (f.air or self.air.training) and self.air.feed(r, h.aspect if h else 1, t, f, trigger, self.execute):
            if m._cursor:
                m._cursor.suspend()
            elif m.mode.value == "VOLUME":
                m.set_paused(False, t)
            a.reset()
            e.tools.open.clear()
            e.tools.request = None
            self.key = None
            return True
        if self.air.training:
            return True
        if not r:
            a.reset()
            if f.dual:
                e.recognizer.reset()
            if m._cursor:
                m._cursor.suspend()
            if not s:
                self.key = None
                self.secondary_progress = 0
                return False
        if f.smart and m.mode.value == "POINTER":
            front = e.router.watcher.current()
            excluded = {x.strip().lower() for x in f.exclude.split(",")}
            a.allowed = not (front and front[1].lower() in excluded)
            if not a.allowed:
                a.reset()

        else:
            a.reset()

        if not f.dual and not right_enabled:
            return False
        if f.zoom and pose == "OPEN_PALM" and sec == "OPEN_PALM":
            action = "Zoom"
        elif r and f.right != "Off" and e.ready == f.right and m.mode.value == "POINTER":
            action = "Right click"
        if action != self.key or sec != getattr(self, "last_secondary", "") and action != "Right click":
            self.last_secondary = sec
            self.key = action
            self.start = t
            self.distance = None
            self.scroll = None
            self.latched = False
        self.secondary_progress = min(1, (t - self.start) / 0.32) if sec else 0
        ready = t - self.start >= 0.32
        if not r and action not in ("Volume up", "Volume down", "Scroll", "Shortcut"):
            return False
        if action == "Freeze" and not ready:
            return False
        if action == "Precision":
            if ready and not self.latched:
                self.event(action, t - self.start)
                self.latched = True
            a.precise = ready
            return False
        if action in ("Off", "Air"):
            return False
        if action == "Alternate click" and not r.pinch_active:
            self.latched = False
            return False
        exclusive = action in ("Zoom", "Freeze", "Right click", "Alternate click")
        if exclusive:
            a.reset()
            if m._cursor:
                m._cursor.suspend()
            if m.mode.value == "VOLUME":
                m.set_paused(False, t)
        if not ready or (not self.practice and e.router.scope_block()):
            return exclusive
        mouse = self.practice or e.router.has_permission("mouse")
        if e.toggle_pause.is_set() or e.inhibit or (e.source and not e.source.live()):
            return True
        if action == "Zoom":
            d = math.dist(r.palm_center, rr.palm_center)
            if self.distance is None:
                self.distance = d
            if abs(d - self.distance) > 0.085:
                self.execute([dict(type="hotkey", value="ctrl+=" if d > self.distance else "ctrl+-")])
                self.distance = d
        elif action == "Scroll" and mouse:
            y = rr.palm_center[1]
            if self.scroll is None:
                self.scroll = y
            if abs(y - self.scroll) > 0.04:
                self.event("Scroll up" if y < self.scroll else "Scroll down", t - self.start)
                if not self.practice:
                    e.os.scroll(1 if y < self.scroll else -1)
                self.scroll = y
        elif not self.latched:
            if t < self.cooldowns.get(action, 0):
                return exclusive
            self.cooldowns[action] = t + 0.5
            self.latched = True
            self.event(action, t - self.start)
            if action == "Shortcut":
                self.execute([dict(type="hotkey", value=f.shortcut)])
            elif action.startswith("Volume") and (self.practice or e.router.has_permission("volume")):
                self.execute([dict(type="system", value=action.lower().replace(" ", "_"))])
            elif action == "Right click" and mouse and e.router.is_enabled("click") and not self.practice:
                e.os.secondary_click()
            elif action == "Alternate click" and mouse:
                self.execute(f.alternate)
        return exclusive

    def draw(self, img, primary):
        for label, hand, color in [("Primary", primary, (75, 243, 184)), ("Secondary", self.secondary, (255, 198, 80))]:
            if hand is None:
                continue
            pts = (hand.image[:, :2] * img.shape[1::-1]).astype("int32")
            if hand is self.secondary:
                for i, j in HAND_CONNECTIONS:
                    cv2.line(img, tuple(pts[i]), tuple(pts[j]), color, 2, cv2.LINE_AA)
                for p in pts:
                    cv2.circle(img, tuple(p), 3, color, -1)
            x, y = pts[0]
            caption = f"{hand.handedness} Hand - {label}"
            info = self.monitor[int(hand is self.secondary)] if self.monitor else None
            lines = [caption] if not info else [caption, f"{info[0]} {hand.score:.0%} / {info[2]}"]
            for i, line in enumerate(lines):
                pos = (
                    max(4, min(int(x) - 60, img.shape[1] - cv2.getTextSize(line, 0, 0.43, 1)[0][0] - 5)),
                    max(22, min(int(y), img.shape[0] - 24)) + i * 17,
                )
                cv2.putText(img, line, pos, 0, 0.43, (20, 20, 20), 3, cv2.LINE_AA)
                cv2.putText(img, line, pos, 0, 0.43, color, 1, cv2.LINE_AA)
