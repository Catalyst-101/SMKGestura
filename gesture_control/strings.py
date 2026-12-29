"""Air Strings geometry. Positions are normalized to a shared camera plane."""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from .annotation import POSES, available

SCALE = tuple(
    (f"{label}{2 + i // 5}", 440 * 2 ** ((36 + 12 * (i // 5) + step - 69) / 12))
    for i in range(24)
    for step, label in [((0, "C"), (2, "D"), (3, "Eb"), (7, "G"), (8, "Ab"))[i % 5]]
)
MAX_STRINGS = 24
MIN_LENGTH = 0.055
FINGERS = (8, 12, 16, 20, 4)


@dataclass
class Preferences:
    gesture: str = ""
    hold: int = 900
    multi: bool = False
    damping: int = 38
    bones: bool = False
    diagnostics: bool = False

    @classmethod
    def load(cls, raw):
        cfg = cls()
        if isinstance(raw, dict):
            for key in vars(cfg):
                if type(raw.get(key)) is type(getattr(cfg, key)):
                    setattr(cfg, key, raw[key])
        cfg.hold = max(500, min(3500, cfg.hold))
        cfg.damping = max(0, min(100, cfg.damping))
        return cfg

    def binding(self, profile):
        key = self.gesture
        if key in POSES:
            return (
                key
                if available(profile, key) and key != profile.annotation.pose and key != profile.features.right
                else ""
            )
        custom = profile.find_custom(key) if key else None
        return key if custom and custom.enabled else ""


def length(a, b, aspect):
    return math.hypot((b[0] - a[0]) * aspect, b[1] - a[1]) / math.hypot(aspect, 1)


def pitch(size, previous=None):
    value = max(0, min(23, 23 * (0.89 - size) / (0.89 - MIN_LENGTH)))
    return previous if previous is not None and abs(value - previous) < 0.68 else round(value)


@dataclass
class String:
    uid: int
    start: tuple
    end: tuple
    length: float
    note: int
    color: int
    created: float
    last: float = -math.inf
    strength: float = 0
    contact: float = 0.5
    direction: int = 1

    @property
    def name(self):
        return SCALE[self.note][0]

    @property
    def frequency(self):
        return SCALE[self.note][1]

    def vibration(self, t, x):
        dt = t - self.last
        if dt > 1.2 or x <= 0 or x >= 1:
            return 0.0
        at = max(0.05, min(0.95, self.contact))
        shape = min(x / at, (1 - x) / (1 - at))
        phase = dt * (50 + self.note)
        wave = 0.67 * shape * math.cos(phase) + 0.33 * math.sin(math.pi * x) * math.cos(phase * 1.91)
        return self.direction * self.strength * math.exp(-4.8 * dt) * wave


class Pinch:
    def __init__(self):
        self.closed = False
        self.since = None
        self.release = None
        self.pos = None

    def update(self, h, t):
        if h is None or getattr(h, "score", 1) < 0.70:
            self.__init__()
            return None
        p = h.image[:, :2]
        size = (h.aspect, 1)
        palm = max(np.linalg.norm((p[0] - p[9]) * size), np.linalg.norm((p[5] - p[17]) * size))
        if palm < 0.035 or not np.isfinite(p).all():
            self.__init__()
            return None
        ratio = np.linalg.norm((p[4] - p[8]) * size) / palm
        self.pos = tuple(np.clip((p[4] + p[8]) / 2, 0, 1))
        if ratio <= 0.30:
            self.release = None
            if self.since is None:
                self.since = t
            if t - self.since >= 0.105:
                self.closed = True
        elif ratio >= 0.48:
            self.since = None
            if self.release is None:
                self.release = t
            if t - self.release >= 0.055:
                self.closed = False
        else:
            self.release = None
            if not self.closed:
                self.since = None
        return self.closed


@dataclass
class Contact:
    side: float
    along: float
    time: float
    armed: bool
    last: float = -math.inf


class Instrument:
    def __init__(self, play):
        self.play = play
        self.reach = 1.0
        self.strings = []
        self.undo_stack = deque(maxlen=80)
        self.redo_stack = []
        self.mode = "Create"
        self.multi = False
        self.aspect = 16 / 9
        self.uid = 0
        self.note = ""
        self.last_note = -math.inf
        self.last_sample = None
        self.reset()

    def reset(self):
        self.pinches = (Pinch(), Pinch())
        self.rearm = False
        self.draft = None
        self.contacts = {}
        self.tips = {}
        self.erase_latch = False
        self.invalid = False

    def change(self, items):
        self.undo_stack.append(self.strings)
        self.redo_stack.clear()
        self.strings = items
        self.reset()

    def history(self, redo=False):
        src, dest = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if src:
            dest.append(self.strings)
            self.strings = src.pop()
            self.reset()

    def preview(self, a, b, t):
        size = length(a, b, self.aspect)
        prev = self.draft.note if self.draft else None
        self.draft = String(self.uid, a, b, size, pitch(size, prev), self.uid % 3, t)
        self.invalid = size < MIN_LENGTH or len(self.strings) >= MAX_STRINGS

    def commit(self):
        draft = self.draft
        if draft and not self.invalid:
            self.uid += 1
            self.change(self.strings + [draft])
            self.rearm = True
            return True
        self.draft = None
        self.rearm = True
        return False

    def nearest(self, p):
        nearest = None
        best = 0.041
        for s in self.strings:
            side, along, span = self.project(s, p)
            distance = math.hypot(side, max(0, -along, along - 1) * span)
            if distance < best:
                nearest = s
                best = distance
        return nearest

    def erase(self, p):
        victim = self.nearest(p)
        if victim:
            self.change([s for s in self.strings if s is not victim])
        self.erase_latch = True

    def project(self, s, p):
        dx, dy = (s.end[0] - s.start[0]) * self.aspect, s.end[1] - s.start[1]
        x, y = (p[0] - s.start[0]) * self.aspect, p[1] - s.start[1]
        span = max(1e-8, math.hypot(dx, dy))
        return (dx * y - dy * x) / span, (dx * x + dy * y) / span**2, span

    def finger(self, key, p, t):
        self.tips[key] = p
        for s in self.strings:
            side, along, _ = self.project(s, p)
            k = (key, s.uid)
            old = self.contacts.get(k)
            if not old or not 0 < t - old.time <= 0.21:
                self.contacts[k] = Contact(side, along, t, abs(side) > 0.014)
                continue
            if abs(side) < 0.003:
                # Keep the prior side across a slow crossing through the dead band.
                old.time = max(old.time, t - 0.10)
                continue
            if old.side * side < 0:
                u = old.side / (old.side - side)
                hit = old.along + u * (along - old.along)
                velocity = abs(side - old.side) / (t - old.time)
                if old.armed and 0 <= hit <= 1 and velocity > 0.035 and t - old.last > 0.105 and t - s.last > 0.055:
                    s.last = old.last = t
                    s.direction = 1 if side > 0 else -1
                    s.contact = hit
                    s.strength = min(1, 0.14 + 0.55 * math.sqrt(velocity))
                    self.note = s.name
                    self.last_note = t
                    self.play(s.uid, s.frequency, s.strength)
                old.armed = False
            if abs(side) > 0.014:
                old.armed = True
            old.side, old.along, old.time = side, along, t

    def screen(self, point):
        return tuple(np.clip((np.asarray(point) - 0.5) * self.reach + 0.5, 0.0, 1.0))

    def frame(self, t, hands):
        if self.last_sample is not None and t - self.last_sample > 0.25:
            self.reset()
            self.rearm = True
        self.last_sample = t
        self.tips = {}
        states = [pin.update(h, t) for pin, h in zip(self.pinches, hands)]
        for role, (h, closed) in enumerate(zip(hands, states)):
            if closed is None:
                self.contacts = {k: v for k, v in self.contacts.items() if k[0][0] != role}
                continue
            self.pinches[role].pos = self.screen(self.pinches[role].pos)
            for i in FINGERS if self.multi else [8]:
                pos = self.screen(h.image[i, :2])
                if self.mode == "Play":
                    self.finger((role, i), pos, t)
                else:
                    self.tips[role, i] = pos
        if self.mode == "Create":
            if None in states:
                if self.draft:
                    self.draft = None
                    self.rearm = True
                return
            if all(not v for v in states) and all(p.release is not None for p in self.pinches):
                self.rearm = False
            if self.rearm:
                return
            if all(states):
                if all(p.release is None for p in self.pinches):
                    self.preview(self.pinches[0].pos, self.pinches[1].pos, t)
            elif self.draft:
                # Commit the last closed geometry, never the opening fingers.
                self.commit()
        elif self.mode == "Erase":
            if True not in states:
                if any(p.release is not None and t - p.release >= 0.055 for p in self.pinches):
                    self.erase_latch = False
            elif not self.erase_latch:
                self.erase(self.pinches[states.index(True)].pos)
