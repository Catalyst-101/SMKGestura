"""Detector-side annotation arbitration and persistent preferences."""

import math
import re
from dataclasses import dataclass, field

POSES = ("rock", "call", "pinky", "three")
BRUSHES = ("Pen", "Pencil", "Marker", "Highlighter")
SHAPES = ("Line", "Arrow", "Rectangle", "Rounded rectangle", "Circle", "Ellipse", "Triangle", "Hexagon")
ERASERS = ("Eraser", "Object eraser", "Area eraser")
TOOLS = (*BRUSHES, *SHAPES, *ERASERS, "Text", "Laser", "Select", "Pan", "Pointer")
COLORS = ("#171717", "#ffffff", "#ed4141", "#3275ed", "#16a166", "#ffdc36", "#ff8527", "#b8f34b")


@dataclass
class Options:
    pose: str = "rock"
    hold: int = 1000
    shortcut: str = "<ctrl>+<alt>+a"
    tool: str = "Pen"
    dock: str = "Top"
    size: int = 40
    monitor: str = ""
    close: str = "Keep"
    laser: int = 450
    reach: int = 125
    smoothing: int = 45
    styles: dict = field(default_factory=dict)

    def brush(self, tool):
        width, alpha, color = {
            "Pencil": (2, 75, 0),
            "Marker": (14, 100, 3),
            "Highlighter": (26, 34, 5),
            "Laser": (16, 100, 2),
            "Eraser": (24, 100, 0),
            "Text": (28, 100, 2),
        }.get(tool, (4, 100, 2))
        return dict(
            color=COLORS[color], width=width, opacity=alpha, fill="", fill_alpha=25, bold=False
        ) | self.styles.get(tool, {})


def shortcut(value):
    return isinstance(value, str) and re.fullmatch(r"<ctrl>\+<(alt|shift)>\+[a-z]", value) and value != "<ctrl>+<alt>+g"


def options(raw):
    cfg = Options()
    if not isinstance(raw, dict):
        return cfg
    for k, choices in dict(
        pose=(*POSES, ""), tool=TOOLS, dock=("Top", "Bottom"), close=("Keep", "Clear", "Ask")
    ).items():
        if raw.get(k) in choices:
            setattr(cfg, k, raw[k])
    if shortcut(raw.get("shortcut")):
        cfg.shortcut = raw["shortcut"]
    if isinstance(raw.get("monitor"), str):
        cfg.monitor = raw["monitor"]
    for k, (lo, hi) in dict(
        hold=(500, 3500), size=(32, 52), laser=(100, 2000), reach=(70, 200), smoothing=(0, 90)
    ).items():
        v = raw.get(k)
        if type(v) is int and lo <= v <= hi:
            setattr(cfg, k, v)
    styles = raw.get("styles")
    if isinstance(styles, dict):
        for tool, data in styles.items():
            if tool in TOOLS and isinstance(data, dict):
                style = cfg.brush(tool)
                for k, v in data.items():
                    if (
                        k in ("fill", "color")
                        and isinstance(v, str)
                        and (re.fullmatch("#[0-9a-fA-F]{6}", v) or k == "fill" and v == "")
                    ):
                        style[k] = v
                    if k in ("width", "opacity", "fill_alpha") and type(v) is int and 1 <= v <= 100:
                        style[k] = v
                    if k == "bold" and type(v) is bool:
                        style[k] = v
                cfg.styles[tool] = style
    return cfg


def available(profile, pose):
    return pose and not profile.gesture_using_pose(pose) and not (profile.wheel.enabled and profile.wheel.pose == pose)


def finger_gap(hand):
    """Distance between extended index and middle tips in apparent palm lengths."""
    if hand is None or getattr(hand, "score", 1) < 0.70:
        return None
    p = hand.image
    aspect = getattr(hand, "aspect", 1.0)

    def distance(i, j):
        return math.hypot((p[i, 0] - p[j, 0]) * aspect, p[i, 1] - p[j, 1])

    palm = max(distance(0, 9), distance(5, 17))
    if palm < 0.035 or not math.isfinite(palm):
        return None
    # A fist can have nearby fingertips too. Require both to extend past the knuckles.
    for base in (5, 9):
        if not distance(0, base + 3) > distance(0, base) + 0.4 * palm:
            return None
    gap = distance(8, 12) / palm
    return gap if math.isfinite(gap) else None


class Toggle:
    """Missing hands interrupt the hold but never count as a release."""

    def __init__(self):
        self.start = None
        self.until = 0
        self.locked = False
        self.release = 0
        self.last = None

    def feed(self, match, t, hold):
        if self.last is not None and t - self.last > 0.32:
            self.start = None
            self.release = 0
        self.last = t
        if match is not True:
            self.start = None
            self.release = self.release + 1 if match is False else 0
            if self.release >= 4:
                self.locked = False
            return False
        self.release = 0
        if self.locked or t < self.until:
            return False
        if self.start is None:
            self.start = t
        if t - self.start < hold / 1000:
            return False
        self.start = None
        self.until = t + 1.2
        self.locked = True
        return True


class Input:
    """Only GestureEngine writes samples. The Qt owner requests mode changes."""

    def __init__(self):
        self.epoch = 0
        self.active = False
        self.sample = None
        self.gate = Toggle()
        self.entered = False
        self.blocked = False
        self.neutral = 0

    def set(self, on):
        self.active = on
        self.sample = None

    def route(self, engine, hand, reading, t):
        mapper = engine.mapper
        tools = engine.tools
        cfg = engine.profile.annotation
        if mapper.paused or engine.toggle_pause.is_set() or engine.inhibit or engine.sampler is not None:
            self.set(False)
            self.gate.start = None
        else:
            can = available(engine.profile, cfg.pose) and not (
                tools.active or tools.sequence.path or engine.router.runner.busy
            )
            match = (
                None if hand is None else bool(can and engine.ready == cfg.pose and (self.active or not reading.custom))
            )
            if self.gate.feed(match, t, cfg.hold):
                self.set(not self.active)
        if not self.active and self.gate.start is not None and mapper.mode.value != "IDLE" and not mapper.paused:
            mapper.set_paused(False, t)
        if self.active != self.entered:
            tools.stop(t, "Annotation" if self.active else "Release to resume")
            mapper.set_paused(mapper.paused, t)
            self.entered = self.active
            self.blocked = True
            self.neutral = 0
        if self.active:
            tools.open.clear()
            tools.request = None
            if hand is None or self.gate.start is not None:
                self.epoch += 1
            self.sample = (
                (t, tuple(hand.image[8, :2]), reading.pinch_active, finger_gap(hand))
                if hand is not None and self.gate.start is None
                else None
            )
            return True
        if self.blocked:
            self.neutral = (
                self.neutral + 1
                if hand is not None
                and reading.gesture.value in ("OPEN_PALM", "NONE")
                and not reading.custom
                and engine.ready is None
                and not reading.pinch_active
                else 0
            )
            if self.neutral >= 3:
                self.blocked = False
            return True
        return self.gate.start is not None or self.gate.locked
