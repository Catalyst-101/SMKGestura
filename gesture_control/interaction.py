"""Gesture arbitration. All transitions happen on the detector thread."""

import math
import re
from dataclasses import dataclass, field
from pathlib import PureWindowsPath
from threading import Event

from .steps import Step, validate_step

ICONS = ("play", "pause", "apps", "workspace", "chevron_left", "chevron_right", "guide", "check", "settings", "camera")
ACTIVATORS = ("three", "rock", "call", "pinky")
LABELS = {
    "OPEN_PALM": "Open palm",
    "POINTER": "Point",
    "PINCH": "Volume pinch",
    "FIST": "Fist",
    "PEACE": "Peace",
    "open_app": "Thumbs up",
    "open_website": "Thumbs down",
}


@dataclass
class Segment:
    title: str
    icon: str
    steps: list[Step]
    macro: str = ""


def defaults():
    return [
        Segment(t, i, [Step("system", v)])
        for t, i, v in [
            ("Play / pause", "play", "play_pause"),
            ("Volume +", "chevron_right", "volume_up"),
            ("Next track", "chevron_right", "media_next"),
            ("Mute", "pause", "mute"),
            ("Prev track", "chevron_left", "media_previous"),
            ("Volume −", "chevron_left", "volume_down"),
        ]
    ]


@dataclass
class Wheel:
    enabled: bool = False
    pose: str = "three"
    shortcut: str = "<ctrl>+<alt>+w"
    confirm: str = "PINCH"
    cancel: str = "FIST"
    radius: float = 0.075
    timeout: float = 8
    slots: list[Segment] = field(default_factory=defaults)


@dataclass
class Macro:
    id: str
    name: str
    trigger: list[str]
    steps: list[Step]
    description: str = ""
    enabled: bool = True
    scope: str = ""
    gap: float = 2
    total: float = 8
    cooldown: float = 2


def safe_step(s):
    if not isinstance(s.value, str) or len(s.value) > 4096:
        return False
    if s.type == "app":
        path = PureWindowsPath(s.value)
        if not path.is_absolute() or len(path.drive) != 2 or path.suffix.lower() != ".exe" or '"' in s.value:
            return False
    try:
        return not validate_step(s)
    except ValueError:
        return False


def valid_steps(steps):
    return (
        1 <= len(steps) <= 32
        and all(safe_step(s) for s in steps)
        and not any(s.type == "annotation" for s in steps[:-1])
    )


def valid_macro(m):
    return (
        all(isinstance(x, str) for x in (m.name, m.description, m.scope, m.id))
        and m.id
        and m.name.strip()
        and type(m.enabled) is bool
        and isinstance(m.trigger, list)
        and 1 <= len(m.trigger) <= 12
        and all(isinstance(x, str) and x for x in m.trigger)
        and valid_steps(m.steps)
        and 0.3 <= m.gap <= 10
        and m.gap <= m.total <= 60
        and 0.2 <= m.cooldown <= 120
    )


def load_tools(data):
    def migrate(steps):
        return [
            Step("annotation", "toggle") if s.get("type") == "workspace" and s.get("value") == "Annotate" else Step(**s)
            for s in steps
        ]

    macros = []
    for raw in data.get("macros", []) if isinstance(data.get("macros"), list) else []:
        try:
            m = Macro(**{**raw, "steps": migrate(raw["steps"])})
            if valid_macro(m) and all(
                x.id != m.id and x.name.casefold() != m.name.casefold() and (x.trigger, x.scope) != (m.trigger, m.scope)
                for x in macros
            ):
                macros.append(m)
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
    try:
        d = data["wheel"]
        slots = [Segment(**{**v, "steps": migrate(v["steps"])}) for v in d["slots"]]
        w = Wheel(**{**d, "slots": slots})
        if (
            type(w.enabled) is bool
            and w.pose in ACTIVATORS
            and w.confirm in ("PINCH", "PEACE")
            and w.cancel in ("FIST", "OPEN_PALM")
            and 0.03 <= w.radius <= 0.25
            and 2 <= w.timeout <= 30
            and isinstance(w.shortcut, str)
            and re.fullmatch(r"<ctrl>\+<(alt|shift)>\+[a-z]", w.shortcut)
            and w.shortcut != "<ctrl>+<alt>+g"
            and 4 <= len(slots) <= 8
            and all(
                isinstance(s.title, str)
                and s.title.strip()
                and s.icon in ICONS
                and isinstance(s.macro, str)
                and (s.macro or valid_steps(s.steps))
                for s in slots
            )
        ):
            return w, macros
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    return Wheel(), macros


def sector(dx, dy, count, radius, previous=None):
    # Inside the dead zone nothing is selected.
    if math.hypot(dx, dy) < radius:
        return None
    # Angle clockwise from straight up, as image y points down.
    a = math.atan2(dx, -dy)
    width = math.tau / count
    # Hold the current sector slightly past its edge (0.5) so it does not flicker.
    if previous is not None and abs(math.remainder(a - previous * width, math.tau)) < width * 0.58:
        return previous
    return math.floor(a / width + 0.5) % count


class Sequence:
    def __init__(self):
        self.reset()

    def reset(self):
        self.path = []
        self.options = []
        self.pending = None
        self.message = ""

    def feed(self, event, now, macros):
        if self.path:
            self.options = [m for m in self.options if now - self.last <= m.gap and now - self.start <= m.total]
            if not self.options:
                winner = self.pending
                self.reset()
                self.message = "Sequence timed out" if not winner else ""
                return winner
        if not event:
            return
        if not self.path:
            self.options = macros
            self.start = now
        self.pending = None
        self.last = now
        self.path.append(event)
        matches = [m for m in self.options if m.trigger[: len(self.path)] == self.path]
        if not matches:
            invalid = len(self.path) > 1
            self.reset()
            if invalid:
                self.message = "Unexpected gesture • start again"
            return
        # A finished macro waits as pending while a longer one could still match.
        complete = [m for m in matches if len(m.trigger) == len(self.path)]
        self.options = [m for m in matches if m not in complete]
        if complete:
            # Prefer a macro made for this app over one that works everywhere.
            self.pending = max(complete, key=lambda m: bool(m.scope))
            if not self.options:
                winner = self.pending
                self.reset()
                return winner
        self.message = f"{len(self.path)} complete  →  " + " / ".join(
            dict.fromkeys(m.trigger[len(self.path)] for m in self.options)
        )


class Interaction:
    def __init__(self, router):
        self.router = router
        self.open = Event()
        self.cancel = Event()
        self.request = None
        self.sequence = Sequence()
        self.cool = {}
        self.active = False
        self.selected = None
        self.note = ""
        self.block = -1
        self.stable_pose = None
        self.held = None
        self.count = 0
        self.test = ""
        self.wheel_only = False
        self.locked = False
        self.context = None
        self.last_run = ""
        self.running = False

    def stop(self, t, note="Cancelled"):
        self.router.cancel()
        self.open.clear()
        self.cancel.clear()
        self.request = None
        self.running = False
        self.active = False
        self.selected = None
        self.sequence.reset()
        # Ignore input briefly, so the pose that ended this does not start something else.
        self.block = t + 0.65
        self.locked = True
        self.note = note
        self.count = 0

    def execute(self, m, t):
        if not m or not m.enabled:
            return "Unavailable command"
        ctx = self.router.watcher.current()
        reason = self.router.scope_block()
        if reason:
            return reason
        if m.scope and (not ctx or m.scope != ctx[1]):
            return "Outside application scope"
        if t < self.cool.get(m.id, 0):
            return "Cooling down"
        if any(
            k not in LABELS and not (self.router.profile.find_custom(k) and self.router.profile.find_custom(k).enabled)
            for k in m.trigger
        ):
            return "Trigger missing or disabled"
        if not valid_steps(m.steps):
            return "Invalid workflow"
        problem = self.router.runner.run(m.steps, background=True)
        if problem:
            return problem
        self.cool[m.id] = t + m.cooldown
        self.running = True
        self.last_run = m.name
        return "Started • " + m.name

    def update(self, r, pose, t, aspect=1):
        p = self.router.profile
        w = p.wheel
        runner = self.router.runner
        if self.cancel.is_set():
            self.stop(t)
            return True
        if self.test:
            self.open.clear()
        if runner.busy:
            self.open.clear()
            self.note = runner.status
            self.locked = True
            return True
        if self.running:
            self.running = False
            self.note = self.last_run + " - " + runner.status
        if self.request:
            key, self.request = self.request, None
            self.note = self.execute(next((m for m in p.macros if m.id == key), None), t)
            self.locked = True
            return True
        if r is None:
            self.open.clear()
            if self.active or self.sequence.path:
                self.stop(t, "Tracking lost")
            self.held = None
            self.stable_pose = None
            self.count = 0
            self.locked = False
            return self.test or t < self.block
        key = r.custom or r.gesture.value
        if key == "NONE" and w.enabled and pose == w.pose:
            key = pose
        self.count = self.count + 1 if key == self.held else 1
        self.held = key
        event = None
        # A single noisy observation must not re-arm a continuously held pose.
        if self.count == 4 and key != self.stable_pose:
            self.stable_pose = key
            if key != "NONE":
                event = key
        # After an action, wait for a neutral hand or open palm before accepting a new pose.
        if self.locked:
            self.open.clear()
            if key in ("NONE", "OPEN_PALM") and self.count >= 4:
                self.locked = False
                return True
            else:
                return True
        if t < self.block:
            self.open.clear()
            return True
        if self.active:
            self.open.clear()
            if t - self.moved > w.timeout or self.context != self.router.watcher.current() or event == w.cancel:
                self.stop(t, "Wheel cancelled")
                return True
            x, y = r.palm_center
            index = sector((x - self.origin[0]) * aspect, y - self.origin[1], len(w.slots), w.radius, self.selected)
            if index != self.selected:
                self.selected = index
                self.moved = t
                self.armed = False
            # The confirm pose must be made after choosing a sector, not carried into it.
            if key != w.confirm:
                self.armed = True
            if event == w.confirm and index is not None and self.armed:
                s = w.slots[index]
                self.stop(t)
                m = (
                    next((m for m in p.macros if m.id == s.macro), None)
                    if s.macro
                    else Macro("slot" + str(index), s.title, [], s.steps)
                )
                self.note = self.execute(m, t)
            return True
        if (
            w.enabled
            and not self.test
            and (self.open.is_set() or (event == w.pose and not p.gesture_using_pose(w.pose)))
        ):
            self.open.clear()
            self.sequence.reset()
            self.active = True
            self.origin = r.palm_center
            self.context = self.router.watcher.current()
            self.moved = t
            self.selected = None
            self.armed = False
            self.note = "Move your palm"
            return True
        if not p.macros or self.wheel_only:
            return bool(self.test or self.wheel_only)
        ctx = self.router.watcher.current()
        if self.sequence.path and self.context != ctx:
            self.stop(t, "Application changed")
            return True
        if not self.sequence.path:
            self.context = ctx
        choices = [
            m
            for m in p.macros
            if m.enabled
            and (not self.test or m.id == self.test)
            and (not m.scope or ctx and ctx[1] == m.scope)
            and all(k in LABELS or (p.find_custom(k) and p.find_custom(k).enabled) for k in m.trigger)
        ]
        was = bool(self.sequence.path)
        # Hold back normal gestures while the hand shows the first pose of a macro.
        reserving = not was and any(m.trigger[0] == key for m in choices)
        m = self.sequence.feed(event, t, choices)
        if m:
            self.note = self.execute(m, t)
            self.locked = True
            return True
        if self.sequence.message:
            self.note = self.sequence.message
            for k, title in LABELS.items():
                self.note = self.note.replace(k, title)
        self.sequence.message = ""
        if was and not self.sequence.path:
            self.locked = True
        return bool(reserving or self.test or was or self.sequence.path)
