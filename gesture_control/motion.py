"""Direction-preserving unistroke recognition. Screen y increases downwards."""

from dataclasses import dataclass, field, fields

import numpy as np

angle = np.linspace(-np.pi / 2, 3 * np.pi / 2, 65)
circle = np.column_stack((np.cos(angle), np.sin(angle))).tolist()
DEFAULTS = {
    "Clockwise": (circle, "hotkey", "f5"),
    "Anticlockwise": (circle[::-1], "hotkey", "ctrl+z"),
    "Z": ([(0, 0), (1, 0), (0, 1), (1, 1)], "hotkey", "alt+space,n"),
    "S": (
        [
            (1, 0.1),
            (0.6, 0),
            (0.2, 0.04),
            (0, 0.25),
            (0.15, 0.4),
            (0.85, 0.6),
            (1, 0.75),
            (0.85, 0.94),
            (0.4, 1),
            (0, 0.9),
        ],
        "system",
        "screenshot",
    ),
    "V": ([(0, 0), (0.5, 1), (1, 0)], "hotkey", "cmd+v"),
    "Left": ([(1, 0), (0, 0)], "system", "desktop_previous"),
    "Right": ([(0, 0), (1, 0)], "system", "desktop_next"),
    "Up": ([(0.5, 1), (0.5, 0), (0, 0.45), (0.5, 0), (1, 0.45)], "hotkey", "cmd+up"),
    "Down": ([(0.5, 0), (0.5, 1), (0, 0.55), (0.5, 1), (1, 0.55)], "hotkey", "cmd+down"),
    "X": ([(0, 0), (1, 1), (0.5, 0.5), (1, 0), (0, 1)], "hotkey", "esc"),
    "Triangle": ([(0.5, 0), (1, 1), (0, 1), (0.5, 0)], "annotation", "toggle"),
}


def normalize(points):
    p = np.asarray(points, float)
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    samples = np.linspace(0, dist[-1], 64)
    path = np.column_stack([np.interp(samples, dist, col) for col in p.T])
    return (path - path.mean(0)) / max(np.ptp(path, axis=0).max(), 1e-6)


def vertical():
    return [
        dict(
            name=name,
            enabled=False,
            builtin=True,
            vertical=True,
            samples=[normalize(points).tolist()],
            steps=[dict(type="hotkey", value=key)],
        )
        for name, points, key in [
            ("Swipe up", [(0, 1), (0, 0)], "page_up"),
            ("Swipe down", [(0, 0), (0, 1)], "page_down"),
        ]
    ]


def defaults():
    return [
        dict(
            name=name,
            enabled=True,
            samples=[normalize(points).tolist()],
            steps=[dict(type=k, value=v) for v in action.split(",")],
            builtin=True,
        )
        for name, (points, k, action) in DEFAULTS.items()
    ] + vertical()


SECONDARY = {
    "OPEN_PALM": "Precision",
    "FIST": "Freeze",
    "PEACE": "Scroll",
    "thumbs_up": "Volume up",
    "thumbs_down": "Volume down",
    "call": "Air",
    "rock": "Alternate click",
    "pinky": "Off",
}


@dataclass
class Features:
    air: bool = False
    corner: str = "Left"
    confirm: str = "OPEN_PALM"
    threshold: int = 76
    commands: list = field(default_factory=defaults)
    smart: bool = False
    magnet: bool = True
    slowdown: bool = True
    prediction: bool = True
    bubble: bool = False
    highlight: bool = True
    strength: int = 38
    radius: int = 50
    precision: int = 45
    exclude: str = ""
    swap_hands: bool = False
    shortcut: str = "ctrl+z"
    dual: bool = False
    dominant: str = "Right"
    secondary: dict = field(default_factory=lambda: SECONDARY.copy())
    zoom: bool = False
    right: str = "pinky"
    alternate: list = field(default_factory=lambda: [dict(type="hotkey", value="ctrl+c")])
    source: str = "Built-in Webcam"
    mirror: bool = True
    rotation: int = 0
    endpoint: str = ""


def valid_command(c):
    from .interaction import valid_steps
    from .steps import Step

    try:
        if not isinstance(c, dict) or not isinstance(c.get("name"), str) or not isinstance(c.get("enabled"), bool):
            return False
        if not valid_steps([Step(**v) for v in c["steps"]]):
            return False
        paths = c["samples"]
        return 1 <= len(paths) <= 12 and all(
            np.shape(s) == (64, 2) and np.isfinite(s).all() and np.abs(s).max() < 2 for s in paths
        )
    except (ValueError, TypeError, KeyError):
        return False


def load(data):
    f = Features()
    if not isinstance(data, dict):
        return f
    for key in fields(f):
        value = data.get(key.name)
        if type(value) is type(getattr(f, key.name)):
            setattr(f, key.name, value)
    f.secondary = {k: f.secondary.get(k, v) for k, v in SECONDARY.items()}
    f.commands = [c for c in f.commands if valid_command(c)]
    if not any(c.get("vertical") for c in f.commands):
        f.commands.extend(v for v in vertical() if all(c["name"] != v["name"] for c in f.commands))
    if not valid_command(dict(name="Alt", enabled=True, steps=f.alternate, samples=[normalize(circle).tolist()])):
        f.alternate = Features().alternate
    f.radius = min(150, max(12, f.radius))
    f.strength = min(85, max(1, f.strength))
    f.precision = min(95, max(10, f.precision))
    if f.dominant not in ("Left", "Right"):
        f.dominant = "Right"
    f.secondary = {k: v if v in (*SECONDARY.values(), "Shortcut") else "Off" for k, v in f.secondary.items()}
    return f


def score(path, template):
    target = np.asarray(template)

    def closed(x):
        return np.linalg.norm(x[-1] - x[0]) < 0.22

    if closed(target) and not closed(path):
        return 0.0
    if closed(target):
        target = target[(np.arange(64) + np.arange(0, 64, 2)[:, None]) % 64]
    error = np.linalg.norm(path - target, axis=-1).mean(axis=-1).min()
    return max(0.0, 1 - 1.6 * float(error))


def evaluate(points, f):
    if len(points) < 8:
        return None, 0, "Incomplete gesture"
    if np.ptp(points, axis=0).max() < 0.13 or np.linalg.norm(np.diff(points, axis=0), axis=1).sum() < 0.16:
        return None, 0, "Movement too small"
    path = normalize(points)
    ranks = sorted(
        ((max(score(path, s) for s in c["samples"]), i) for i, c in enumerate(f.commands) if c.get("enabled")),
        reverse=True,
    )
    if not ranks:
        return None, 0, "No enabled commands"
    best, i = ranks[0]
    score_pct = round(best * 100)
    if best < max(0.6, f.threshold / 100):
        return None, score_pct, "No close match"
    if len(ranks) > 1 and best - ranks[1][0] <= 0.055:
        return None, score_pct, "Ambiguous command"
    return f.commands[i], score_pct, ""


def match(points, f):
    return evaluate(points, f)[:2]


class Air:
    def __init__(self):
        self.active = False
        self.since = None
        self.path = []
        self.view = ((), "", 0)
        self.until = 0
        self.sample = None
        self.block = False
        self.cancel = False
        self.training = False
        self.state = "Idle"
        self.aspect = 1
        self.last_seen = 0.0
        self.result = None
        self.released = 0

    def finish(self, t, message="Cancelled"):
        if self.state != "Processing":
            self.state = "Cancelled"
        self.released = 0
        self.view = (tuple(self.path), message, t)
        self.block = True
        self.active = False
        self.until = t + 0.55
        self.since = None
        self.path = []

    def feed(self, r, aspect, t, f, trigger, execute):
        pose = r.gesture.value if r else ""
        if r:
            self.aspect = aspect
        if self.cancel:
            self.cancel = False
            self.since = None
            if self.active or self.state == "Activation pending":
                self.finish(t)
        if self.block:
            self.released = self.released + 1 if not trigger and pose in ("NONE", "POINTER") else 0
            if t >= self.until:
                self.state = "Cooldown"
                if t > self.until + 1:
                    self.view = ((), "Release · Point to resume", 0)
                if self.released >= 2 or (not trigger and pose == "NONE"):
                    self.block = False
                    self.state = "Idle"
                    if not self.view[2]:
                        self.view = ((), "", 0)
            return True
        if not self.active:
            if not trigger:
                if self.since is not None:
                    self.view = ((), "", 0)
                self.since = None
                self.state = "Idle"
                return False
            if self.since is None:
                self.since = t
                self.state = "Activation pending"
                self.view = ((), "Air · Hold to activate", 0)
            if t - self.since >= 0.55:
                self.active = True
                self.state = "Recording"
                self.last_seen = t
                self.since = t
                self.confirmed = 0
                self.view = ((), "Air  ·  Point to draw", 0)
            return True
        if r:
            self.last_seen = t
        if not r and t - self.last_seen < 0.18:
            return True
        if not r or pose == "FIST" or t - self.since > 10:
            self.finish(t)
        elif pose == "POINTER":
            self.confirmed = 0
            p = np.array(r.index_tip)
            if self.path:
                p = 0.72 * p + 0.28 * np.array(self.path[-1])
            if not self.path or np.linalg.norm(p - self.path[-1]) > 0.006:
                self.path.append(tuple(p))
                self.view = (tuple(self.path), "Air  ·  " + f.confirm.replace("_", " ").title() + " to finish", 0)
        elif self.path and pose == f.confirm:
            self.confirmed += 1
            if self.confirmed >= 3:
                points = np.asarray(self.path) * [aspect, 1]
                self.state = "Processing"
                cmd, confidence, reason = evaluate(points, f)
                self.result = (t, cmd["name"] if cmd else None, confidence, reason, t - self.since)
                if self.training and len(points) >= 8 and np.ptp(points, axis=0).max() >= 0.13:
                    self.sample = normalize(points).tolist()
                result = (cmd["name"] if cmd else reason) + f"  ·  {confidence}%"
                self.finish(t, result)
                self.state = "Recognized" if cmd else "Rejected"
                if cmd and not self.training:
                    execute(cmd["steps"])
        else:
            self.confirmed = 0
        return True
