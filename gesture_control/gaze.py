"""Local eye geometry, calibration and gated input. See EYE_CONTROL_MOUSE_LICENSE.txt
for the reference implementation of eye-relative features and screen mapping.
"""

import math
from collections import deque
from dataclasses import dataclass
from datetime import datetime

import cv2
import numpy as np

from config import ROOT

from .os_control import foreground_window

MODES = ("Hand Mode", "Eye Gaze Mode", "Hybrid Mode")
GRID = [(x, y) for y in (0.1, 0.5, 0.9) for x in (0.1, 0.5, 0.9)]
CHECK = [(0.28, 0.26), (0.73, 0.7), (0.29, 0.74), (0.76, 0.24), (0.47, 0.59)]
DEFAULT = dict(
    mode=MODES[0],
    indicator=True,
    detail=False,
    dwell=False,
    blink=False,
    scroll=False,
    assist=True,
    pinch=False,
    delay=1000,
    radius=55,
    closure=550,
    cooldown=900,
    zone=10,
    speed=4,
    wait=950,
    smoothing=65,
    sensitivity=100,
    calibration={},
    maps=[],
    fixation=True,
    fix_strength=60,
    smart=False,
    pull=65,
    attraction=72,
    highlight=True,
    lock_strength=60,
)
LIMITS = dict(
    fix_strength=(10, 95),
    pull=(10, 100),
    attraction=(15, 160),
    lock_strength=(10, 95),
    delay=(450, 3000),
    radius=(20, 160),
    closure=(400, 1200),
    cooldown=(500, 3000),
    zone=(5, 20),
    speed=(1, 12),
    wait=(600, 2400),
    smoothing=(10, 90),
    sensitivity=(60, 145),
)


def settings(data):
    result = {**DEFAULT, "calibration": {}}
    if isinstance(data, dict):
        for k, v in result.items():
            x = data.get(k)
            if type(x) is type(v):
                result[k] = x
    for k, (lo, hi) in LIMITS.items():
        result[k] = max(lo, min(hi, result[k]))
    if result["mode"] not in MODES:
        result["mode"] = MODES[0]
    result["maps"] = [
        item for item in result["maps"][-16:] if isinstance(item, dict) and item.get("key") and valid_map(item)
    ]
    if not valid_map(result["calibration"]):
        result["calibration"] = {}
    return result


def valid_map(c):
    try:
        for key, n in [("coef", (5, 2)), ("center", (4,)), ("scale", (4,)), ("open", (2,))]:
            a = np.asarray(c[key])
            if a.shape != n or not np.isfinite(a).all() or (key in ("scale", "open") and min(a) <= 0):
                raise ValueError
        error = c.get("error", 0)
        if not isinstance(error, (int, float)) or not np.isfinite(error) or error < 0:
            raise ValueError
        if not isinstance(c["key"], list) or not isinstance(c.get("report", ""), str):
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
    return True


def context(profile, screen, shape, mirror):
    f = profile.features
    return [*screen, f.source, profile.general.camera_index, mirror, f.rotation, *shape[:2]]


def fit(rows, key):
    # Four standardized regressors. Penalize head pose more heavily than eye movement.
    data = np.asarray(rows)
    x = data[:, :4]
    center = x.mean(0)
    scale = np.maximum(x.std(0), [0.012, 0.008, 0.04, 0.04])
    z = np.column_stack(((x - center) / scale, np.ones(len(x))))
    if (
        len(rows) != 9
        or not np.isfinite(data).all()
        or min(np.ptp(x[:, :2], axis=0)) < 0.021
        or np.linalg.matrix_rank(z[:, :2]) < 2
    ):
        raise ValueError("Too little eye movement. Check lighting and follow the dots again.")
    y = np.asarray(GRID)

    def solve(k):
        a = np.linalg.solve(z.T @ z + np.diag([k, k, 5, 5, 0]), z.T)
        beta = a @ y
        # Leave-one-target-out error selects regularization, never used for reporting accuracy.
        err = (z @ beta - y) / np.maximum(1 - np.diag(z @ a), 0.01)[:, None]
        return np.mean(err**2), beta

    coef = min((solve(k) for k in (0.12, 0.6, 1.8)), key=lambda v: v[0])[1]
    return dict(
        key=key,
        center=center.tolist(),
        scale=scale.tolist(),
        coef=coef.tolist(),
        open=np.median(data[:, 4:], axis=0).tolist(),
        date=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )


def predict(c, features):
    z = (np.array(features[:4]) - c["center"]) / c["scale"]
    return np.r_[z, 1.0] @ c["coef"]


def metrics(errors, size, valid, total):
    return (
        f"Mean {np.mean(errors):.0f} px · Median {np.median(errors):.0f} · Max {max(errors):.0f} · "
        f"{np.mean(errors) / math.hypot(*size):.1%} of diagonal · Tracked {valid / max(total, 1):.0%}"
    )


EYES = ((33, 133, 159, 145, 468), (362, 263, 386, 374, 473))


def features(p):
    if len(p) < 478 or not np.isfinite(p).all():
        return None
    eyes = []
    for a, b, u, d, i in EYES:
        across = p[b] - p[a]
        width = np.linalg.norm(across)
        if width < 12 or across[0] < 0.87 * width:
            return None
        axes = np.array([across, [-across[1], across[0]]]) / width**2
        x, y = axes @ (p[i] - (p[a] + p[b]) / 2)
        if abs(x) > 0.43 or abs(y) > 0.32:
            return None
        eyes.append((x, y, (axes @ (p[d] - p[u]))[1]))
    if (
        abs(eyes[0][0] - eyes[1][0]) > 0.22
        or abs(eyes[0][1] - eyes[1][1]) > 0.14
        or abs(eyes[0][2] - eyes[1][2]) > 0.16
    ):
        return None
    head = (p[1] - (p[33] + p[263]) / 2) / max(1, np.linalg.norm(p[263] - p[33]))
    if abs(head[0]) > 0.28 or abs(head[1]) > 0.65:
        return None
    return (*np.mean(eyes, axis=0)[:2], *head, eyes[0][2], eyes[1][2])


class Face:
    def __init__(self):
        import mediapipe as mp
        from mediapipe.tasks.python import vision

        path = ROOT / "models/face_landmarker.task"
        if not path.exists():
            raise FileNotFoundError("Run python scripts/download_model.py to install the face model.")
        self.mp = mp
        self.model = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
                running_mode=vision.RunningMode.VIDEO,
                num_faces=1,
                min_face_presence_confidence=0.6,
                min_tracking_confidence=0.6,
            )
        )
        self.stamp = -1

    def read(self, rgb, t):
        self.stamp = max(self.stamp + 1, int(1000 * t))
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        faces = self.model.detect_for_video(image, self.stamp).face_landmarks
        if not faces:
            return None
        return np.array([(p.x, p.y) for p in faces[0]]) * rgb.shape[1::-1]

    def close(self):
        self.model.close()


@dataclass(frozen=True)
class Sample:
    t: float = 0
    data: tuple | None = None
    raw: tuple | None = None
    pos: tuple | None = None
    reason: str = "Waiting for camera"


class Dwell:
    def __init__(self):
        self.until = 0
        self.lock = None
        self.reset()

    def reset(self):
        self.anchor = None
        self.progress = 0

    def update(self, t, p, o):
        if p is None:
            self.reset()
            return False
        if self.lock is not None:
            if math.dist(p, self.lock) < o["radius"] * 1.5:
                return False
            self.lock = None
        if t < self.until:
            return False
        if self.anchor is None or math.dist(self.anchor, p) > o["radius"]:
            self.anchor = p
            self.start = t
        self.progress = min(1, (t - self.start) * 1000 / o["delay"])
        if self.progress >= 1:
            self.until = t + o["cooldown"] / 1000
            self.lock = p
            self.reset()
            return True
        return False


class Gaze:
    def __init__(self, options, screen):
        self.o = settings(options)
        self.eye = self.o["mode"] == MODES[1]
        self.screen = screen
        self.size = np.asarray(screen[2:4]) - 1
        self.sample = Sample()
        self.points = None
        self.key = None
        self.dwell = Dwell()
        self.cool = 0
        self.history = deque(maxlen=14)
        self.events = deque(maxlen=1)
        self.reset()

    def reset(self):
        self.history.clear()
        self.pending = None
        self.locked = None
        self.departures = 0
        self.fix = deque(maxlen=14)
        self.aim = None
        self.last_candidate = None
        self.confirm_blink = None
        self.blink = None
        self.closed = None
        self.armed = False
        self.pinch = None
        self.proposal = None
        self.target = None
        self.zone = 0
        self.dwell.reset()
        self.status = ""
        self.sample = Sample(reason="Suspended")

    def observe(self, data, t, key):
        if key != self.key:
            self.reset()
        c = next((item for item in [self.o["calibration"], *self.o["maps"]] if item.get("key") == key), {})
        self.mapping = c
        self.key = key
        self.blink = None
        prev = self.sample
        if t - prev.t > 0.25 or t <= prev.t:
            self.reset()
            prev = self.sample

        def invalid(reason, usable=None):
            self.pending = None
            self.confirm_blink = None
            self.history.clear()
            self.fix.clear()
            self.aim = None
            self.locked = None
            self.zone = 0
            self.dwell.reset()
            self.proposal = self.pinch = self.target = None
            self.armed = False
            self.sample = Sample(t, usable, reason=reason)

        if data is None:
            self.closed = None
            return invalid("No face" if self.points is None else "Face detected · align both eyes")
        calibrated = c.get("key") == key and not c.get("reset")
        lids = np.asarray(data[4:])
        limits = np.array(c["open"]) * 0.57 if calibrated else np.full(2, 0.105)
        if (lids < limits).any():
            if (lids < limits).all() and self.closed is None and self.stable() is not None:
                self.closed = (t, prev.pos, foreground_window())
            return invalid("Eyes closed")
        close, self.closed = self.closed, None
        if not calibrated:
            return invalid("Eyes visible · recalibrate" if self.o["calibration"] else "Eyes visible · calibrate", data)
        raw = predict(c, data)
        if (
            max(abs(np.asarray(data[2:4]) - c["center"][2:])) > 0.12
            or not np.isfinite(raw).all()
            or max(abs(raw - 0.5)) > 0.70
        ):
            return invalid("Return to calibration position")
        point = np.clip(0.5 + (raw - 0.5) * self.o["sensitivity"] / 100, 0, 1) * self.size
        if (
            close
            and self.o["closure"] / 1000 <= t - close[0] <= 1.65
            and math.dist(close[1], point) < self.o["radius"]
            and close[2] == foreground_window()
        ):
            self.blink = close[1]
        # A single large displacement cannot release a fixation or steer the pointer.
        diag = math.hypot(*self.size)
        self.fix.append((t, point))
        recent = np.asarray([v for at, v in self.fix if t - at <= 0.22])
        radius = diag * (0.009 + 0.00024 * self.o["fix_strength"])
        if prev.pos is not None:
            dist = math.dist(prev.pos, point)
            if dist > max(2 * radius, 0.065 * diag):
                if self.pending is None or math.dist(self.pending, point) > max(radius * 2, diag * 0.08):
                    self.pending = point
                    self.dwell.reset()
                    self.history.clear()
                    self.zone = 0
                    self.aim = None
                    self.sample = Sample(t, data, tuple(raw * self.size), None, "Checking movement")
                    self.prior = prev.pos
                    return
                self.locked = None
            if self.locked is not None:
                self.departures = self.departures + 1 if math.dist(point, self.locked) > radius * 1.45 else 0
                if self.departures >= 2:
                    self.locked = None
                    self.fix.clear()
            if self.locked is None and self.o["fixation"] and len(recent) >= 4:
                center = np.median(recent, axis=0)
                if np.max(np.linalg.norm(recent - center, axis=1)) < radius:
                    self.locked = tuple(center)
                    self.departures = 0
            if self.locked is not None:
                point = np.array(self.locked)
            else:
                gain = 1 - (self.o["smoothing"] / 100) ** max(0.15, (t - prev.t) * 20)
                alpha = max(gain, min(0.88, (dist / (diag * 0.058)) ** 2))
                point = prev.pos if dist < 4 else np.asarray(prev.pos) + alpha * (point - prev.pos)
        elif self.pending is not None:
            if min(math.dist(self.pending, point), math.dist(self.prior, point)) > max(2 * radius, diag * 0.08):
                self.pending = point
                self.sample = Sample(t, data, tuple(raw * self.size), None, "Checking movement")
                return
            self.locked = None
            self.fix.clear()
        self.pending = None
        self.sample = Sample(t, data, tuple(raw * self.size), tuple(point), "Eyes tracked")
        self.history.append((t, tuple(point)))

    def stable(self):
        window = [p for t, p in self.history if self.sample.t - t <= 0.32]
        if len(window) < 3 or self.sample.t - self.history[0][0] < 0.13:
            return None
        center = np.median(window, axis=0)
        if max(math.dist(p, center) for p in window) > self.o["radius"]:
            return None
        return tuple(center)

    def draw(self, img, shape):
        if self.points is None or len(self.points) < 478:
            return
        scale = np.array(img.shape[1::-1]) / shape[1::-1]
        for *edges, i in EYES:
            for k in [i, *edges] if self.o["detail"] else [i]:
                cv2.circle(
                    img, tuple((self.points[k] * scale).astype(int)), 3 if k == i else 1, (75, 243, 184), 1, cv2.LINE_AA
                )

    def blocked(self, e):
        if (
            e.instrument
            or e.mapper.paused
            or e.toggle_pause.is_set()
            or e.inhibit
            or e.sampler
            or (e.ink and e.ink.active)
        ):
            return "Suspended"
        if not e.router.is_enabled("pointer_mode"):
            return "Pointer disabled"
        if e.source and not e.source.live():
            return "Camera lost"
        return e.router.mode_block("pointer_mode")

    def send(self, e, p, click=False):
        if self.blocked(e) or (click and not e.router.is_enabled("click")):
            self.status = "Input disabled"
            return
        e.os.move_cursor(*map(round, np.clip(p, 0, self.size) + self.screen[:2]))
        if click:
            try:
                e.os.mouse_down()
            finally:
                e.os.mouse_up()
            self.cool = self.sample.t + self.o["cooldown"] / 1000
            self.dwell.lock = p
            self.dwell.reset()
            self.events.append((self.sample.t, p))
            self.status = "Selected"

    def assisted(self, e, p, t, excluded):
        a = e.controls.assist
        if excluded or not self.o["smart"] or e.controls.practice:
            a.reset()
            return p, False
        q, uncertain = a.gaze(np.asarray(p) + self.screen[:2], t, self.o, getattr(self, "mapping", {}).get("error", 0))
        if self.last_candidate != a.target:
            self.dwell.reset()
            self.last_candidate = a.target
        return tuple(np.clip(q - self.screen[:2], 0, self.size)), uncertain

    def drive(self, e):
        t, p = self.sample.t, self.sample.pos
        o = self.o
        self.status = self.blocked(e)
        window = foreground_window()
        if window != getattr(self, "focus", None) or self.status:
            self.dwell.reset()
            self.closed = self.blink = self.confirm_blink = None
            self.zone = 0
            self.focus = window
            e.controls.assist.reset()
        if p is None or self.status:
            self.aim = None
            e.controls.assist.reset()
            return
        front = e.router.watcher.current()
        excluded = front and front[1].lower() in {x.strip().lower() for x in e.profile.features.exclude.split(",")}
        # Deliberate activation requires the middle third of a narrow edge strip.
        x, y = p / self.size
        zone = (
            (1 if y < o["zone"] / 100 else -1 if y > 1 - o["zone"] / 100 else 0)
            if o["scroll"] and not excluded and 0.33 < x < 0.67
            else 0
        )
        if zone:
            self.confirm_blink = None
            e.controls.assist.reset()
            self.dwell.reset()
            if self.zone != zone:
                self.zone = zone
                self.next = t + o["wait"] / 1000
            self.status = "Scroll up" if zone == 1 else "Scroll down"
            if t >= self.next and self.stable() and not self.blocked(e):
                e.os.scroll(zone)
                self.next = t + 1 / o["speed"]
            return
        self.zone = 0
        # A blink interrupts the fixation. Never click a new control that
        # appeared while the eyes were closed. Wait for the old one to relock.
        blink = self.blink and o["blink"] and t >= self.cool and self.dwell.lock is None
        if blink and o["smart"] and self.last_candidate:
            self.confirm_blink = (t, self.blink, self.last_candidate)
        p, uncertain = self.assisted(e, p, t, excluded)
        self.aim = p
        if uncertain:
            self.dwell.reset()
            self.status = "Target uncertain"
            return
        if self.confirm_blink:
            since, at, target = self.confirm_blink
            self.confirm_blink = None
            if (
                t - since <= 0.38
                and target == e.controls.assist.target
                and self.stable() is not None
                and math.dist(at, self.sample.pos) < o["radius"]
            ):
                self.send(e, tuple(np.asarray(target[4:]) - self.screen[:2]), True)
                self.dwell.lock = p
            return
        if blink and (not o["smart"] or not e.controls.assist.target):
            return self.send(e, self.blink, True)
        if len(self.history) < 3:
            return
        if self.dwell.lock is not None and math.dist(p, self.dwell.lock) > o["radius"] * 1.5:
            self.dwell.lock = None
        click = o["dwell"] and t >= self.cool and self.dwell.update(t, p, o)
        if click and e.controls.assist.target:
            self.send(e, tuple(np.array(e.controls.assist.target[4:]) - self.screen[:2]), True)
            self.dwell.lock = p
        else:
            self.send(e, p, click)

    def hybrid(self, e, r, t):
        # Hand cursor consumes anchor only on transition into POINTER.
        m = e.mapper
        self.proposal = None
        m.gaze_anchor = None
        stable = self.stable()
        self.status = self.blocked(e)
        if m.mode.value != "IDLE" or self.status or stable is None:
            self.armed = False
            self.pinch = self.target = None
            if m.mode.value == "IDLE":
                e.controls.assist.reset()
            return bool(m.mode.value == "IDLE" and self.o["pinch"] and r and r.pinch_active)
        point = np.asarray(stable) + self.screen[:2]
        a = e.controls.assist
        f = e.profile.features
        front = e.router.watcher.current()
        if (
            (f.smart or self.o["smart"])
            and not e.controls.practice
            and not (front and front[1].lower() in {x.strip().lower() for x in f.exclude.split(",")})
        ):
            a.allowed = True
            point, uncertain = a.gaze(point, t, self.o, getattr(self, "mapping", {}).get("error", 0))
            if uncertain:
                self.armed = False
                self.status = "Target uncertain"
                m.gaze_anchor = (stable, self.screen) if self.o["assist"] else None
                return bool(self.o["pinch"] and r and r.pinch_active)
        else:
            a.reset()
        self.proposal = tuple(np.clip(point - self.screen[:2], 0, self.size))
        if self.o["assist"]:
            m.gaze_anchor = (self.proposal, self.screen)
        if not self.o["pinch"] or r is None:
            self.armed = False
            self.pinch = None
            return False
        if not r.pinch_active:
            self.armed = True
            self.target = (self.proposal, foreground_window(), a.target)
            self.pinch = None
            return False
        if self.armed and self.target:
            if self.pinch is None:
                self.pinch = t
            p, window, target = self.target
            if math.dist(p, self.proposal) > self.o["radius"] or window != foreground_window() or target != a.target:
                self.armed = False
                self.status = "Target changed · release"
            elif t - self.pinch >= 0.12:
                self.armed = False
                if t >= self.cool:
                    if target:
                        p = tuple(np.array(target[4:]) - self.screen[:2])
                    self.send(e, p, True)
        return True
