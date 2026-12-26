"""Exclusive interaction routing, downstream of pause and desktop ink."""

import ctypes
import math
import sys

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
        self.skip = False
        self.reset()

    def reset(self):
        self.assist.reset()
        self.assist.precise = False
        self.assist.allowed = False
        self.other.reset()
        self.key = None
        self.distance = None
        self.scroll = None
        self.latched = False
        self.air.since = None
        if self.air.active:
            self.air.finish(self.t)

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
        if self.skip or not (f.air or f.smart or f.dual or self.air.training):
            return False
        if m.mode.value == "POINTER" and e.router.mode_block("pointer_mode"):
            m.set_paused(False, t)
            self.reset()
            return True
        if e.tools.active or e.tools.sequence.path or e.router.runner.busy:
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
        action = f.secondary.get(sec, "Off") if f.dual else "Off"
        corner = (
            pose == "OPEN_PALM"
            and r.palm_center[1] < 0.4
            and (r.palm_center[0] < 0.33 if f.corner == "Left" else r.palm_center[0] > 0.67)
        )
        trigger = bool(r and (corner or action == "Air"))
        if (f.air or self.air.training) and self.air.feed(r, h.aspect if h else 1, t, f, trigger, self.execute):
            m.set_paused(False, t)
            a.reset()
            e.tools.open.clear()
            e.tools.request = None
            self.key = None
            return True
        if self.air.training:
            return True
        if not r:
            self.reset()
            if f.dual:
                e.recognizer.reset()
                m.set_paused(False, t)
            return False
        if f.smart and m.mode.value == "POINTER":
            front = e.router.watcher.current()
            excluded = {x.strip().lower() for x in f.exclude.split(",")}
            a.allowed = not (front and front[1].lower() in excluded)
            if not a.allowed:
                a.reset()
            if a.allowed and sys.platform == "win32":
                metrics = ctypes.windll.user32.GetSystemMetrics
                a.virtual = tuple(metrics(i) for i in range(76, 80))
        else:
            a.reset()
        if not f.dual:
            return False
        if f.zoom and pose == "OPEN_PALM" and sec == "OPEN_PALM":
            action = "Zoom"
        elif f.right != "Off" and e.ready == f.right and m.mode.value == "POINTER":
            action = "Right click"
        if action != self.key:
            self.key = action
            self.start = t
            self.distance = None
            self.scroll = None
            self.latched = False
        ready = t - self.start > 0.32
        if action == "Precision":
            a.precise = ready
            return False
        if action in ("Off", "Air"):
            return False
        if action == "Alternate click" and not r.pinch_active:
            self.latched = False
            return False
        a.reset()
        if m._cursor:
            m._cursor.release()
            m._cursor._armed = False
        if m.mode.value == "VOLUME":
            m.set_paused(False, t)
        if not ready or e.router.scope_block():
            return True
        mouse = e.router.has_permission("mouse")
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
                if not self.practice:
                    e.os.scroll(1 if y < self.scroll else -1)
                self.scroll = y
        elif not self.latched:
            self.latched = True
            if action.startswith("Volume") and e.router.has_permission("volume"):
                self.execute([dict(type="system", value=action.lower().replace(" ", "_"))])
            elif action == "Right click" and mouse and e.router.is_enabled("click") and not self.practice:
                e.os.secondary_click()
            elif action == "Alternate click" and mouse:
                self.execute(f.alternate)
        return True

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
            cv2.putText(img, label, tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.56, color, 2, cv2.LINE_AA)
