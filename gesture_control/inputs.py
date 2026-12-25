"""In-process boundary. No network transport or remote command consumer."""

from dataclasses import dataclass
from typing import Protocol

from .capture import Frame


class FrameSource(Protocol):
    def start(self) -> "FrameSource": ...
    def read(self, timeout: float) -> Frame | None: ...
    def stop(self) -> None: ...


@dataclass(frozen=True)
class LandmarkEvent:
    source: str
    timestamp: float
    hands: tuple
    reading: object | None
    coordinates: str = "mirrored-image-and-metric-world"

    @property
    def tracked(self):
        return bool(self.hands)


class Press:
    """New sessions always require an observed release before the first press."""

    def __init__(self):
        self.armed = False
        self.down = False
        self.count = 0

    def feed(self, pinch):
        if not pinch:
            self.armed = True
            self.down = False
            self.count = 0
            return False
        self.count += 1
        if self.count >= 2 and self.armed and not self.down:
            self.down = True
            return True
        return False


class Direction:
    """One deliberate open-hand stroke per release, only in the layout editor."""

    def __init__(self):
        self.anchor = None
        self.used = False

    def feed(self, pos, t):
        if pos is None:
            self.anchor = None
            self.used = False
            return
        if self.used:
            return
        if self.anchor is None or t - self.anchor[2] > 0.48:
            self.anchor = (*pos, t)
            return
        dx, dy = pos[0] - self.anchor[0], pos[1] - self.anchor[1]
        if max(abs(dx), abs(dy)) < 0.23 or min(abs(dx), abs(dy)) > 0.12:
            return
        self.used = True
        if abs(dx) > abs(dy):
            return "left" if dx < 0 else "right"
        return "maximized" if dy < 0 else "minimized"
