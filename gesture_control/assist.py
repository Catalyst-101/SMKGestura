"""Foreground-only geometry cache and cursor transfer function. Physical pixels."""

import ctypes
import sys
import threading
import time

import numpy as np


def foreground():
    return ctypes.windll.user32.GetForegroundWindow() if sys.platform == "win32" else 0


def scan(u, hwnd):
    root = u.ElementFromHandle(hwnd)
    condition = u.CreatePropertyCondition(30010, True)
    elements = root.FindAll(4, condition)
    for i in range(min(elements.Length, 450)):
        try:
            e = elements.GetElement(i)
            if (
                e.CurrentControlType
                not in (50000, 50002, 50003, 50004, 50005, 50007, 50011, 50013, 50019, 50024, 50031)
                or e.CurrentIsOffscreen
            ):
                continue
            r = e.CurrentBoundingRectangle
            w, h = r.right - r.left, r.bottom - r.top
            if not (4 < w < 920 and 4 < h < 180):
                continue
            x, y = r.left + w // 2, r.top + h // 2
            try:
                p, valid = e.GetClickablePoint()
                if valid:
                    x, y = p.x, p.y
            except Exception:
                pass
            if r.left <= x < r.right and r.top <= y < r.bottom:
                yield (r.left, r.top, r.right, r.bottom, x, y)
        except Exception:
            continue


class Cache:
    def __init__(self):
        self.data = (0, 0, ())
        self.stop = threading.Event()
        self.want = 0
        threading.Thread(target=self.work, daemon=True, name="UI geometry").start()

    def work(self):
        import comtypes
        import comtypes.client as client

        comtypes.CoInitialize()
        try:
            mod = client.GetModule("UIAutomationCore.dll")
            u = client.CreateObject(mod.CUIAutomation, interface=mod.IUIAutomation)
            while not self.stop.wait(0.45):
                hwnd = self.want
                if hwnd and hwnd == foreground():
                    try:
                        self.data = (hwnd, time.monotonic(), tuple(scan(u, hwnd)))
                    except Exception:
                        self.data = (0, 0, ())
        except Exception:
            return
        finally:
            comtypes.CoUninitialize()

    def get(self):
        self.want = foreground()
        hwnd, t, items = self.data
        return items if self.want == hwnd and time.monotonic() - t < 1.3 else ()


class Assist:
    def __init__(self):
        self.virtual = None
        self.cache = None
        self.reset()
        self.precise = False
        self.allowed = False

    def reset(self):
        self.target = self.prev = self.out = None
        self.velocity = np.zeros(2)
        self.last = 0
        self.bubble = 0
        if self.cache:
            self.cache.want = 0

    def close(self):
        if self.cache:
            self.cache.stop.set()
        self.cache = None
        self.reset()

    def apply(self, p, t, down):
        f = self.settings
        if down or not (self.allowed or self.precise):
            self.reset()
            return p
        items = ()
        if self.allowed and sys.platform == "win32":
            if not self.cache:
                self.cache = Cache()
            items = self.cache.get()
        return self.move(p, t, items, f)

    def move(self, p, t, items, f):
        if self.prev is None or t - self.last > 0.25:
            self.prev = self.out = p
        delta = p - self.prev
        self.velocity = 0.6 * self.velocity + 0.4 * delta / max(0.01, t - self.last)
        self.prev, self.last = p, t
        speed = np.linalg.norm(self.velocity)
        old = self.target
        self.target = None
        self.bubble = 0
        candidates = []
        for item in items:
            left, u, r, b, x, y = item
            dist = np.hypot(max(left - p[0], p[0] - r, 0), max(u - p[1], p[1] - b, 0))
            # A control already under the pointer must not pull the user to its center.
            if dist == 0 and max(r - left, b - u) > 80:
                candidates.clear()
                break
            if dist > f.radius * (2 if f.bubble else 1):
                continue
            d = np.array([x, y]) - p
            length = np.linalg.norm(d)
            lead = np.linalg.norm(d - self.velocity * 0.06) if f.prediction else length
            rank = dist + 0.18 * lead + 0.03 * min(r - left, b - u) - (9 if old == item else 0)
            candidates.append((dist if f.bubble else rank, dist, item))
        gain = f.precision / 100 if self.precise else 1.0
        if candidates:
            candidates.sort()
            _, dist, self.target = candidates[0]
            left, u, r, b, x, y = self.target
            if f.slowdown and min(r - left, b - u) < 65:
                gain *= min(1.0, f.precision / 100 + speed / 1400 + dist / (2 * f.radius))
            if f.bubble:
                # Expand through the closest target, stopping at the next target's near edge.
                far = np.hypot(max(abs(left - p[0]), abs(r - p[0])), max(abs(u - p[1]), abs(b - p[1])))
                self.bubble = min(far, candidates[1][1] if len(candidates) > 1 else 2 * f.radius)
                if self.bubble < dist:
                    self.target = None
        # Bleed off accumulated lag as speed rises, without changing the reachable bounds.
        pos = self.out + delta * gain
        self.out = pos + (p - pos) * (0.09 + 0.91 * gain**4)
        if self.target and (f.bubble or f.magnet):
            weight = (
                max(0, min(1, (1200 - speed) / 600))
                if f.bubble
                else f.strength / 100 * max(0, 1 - dist / f.radius) * max(0, 1 - speed / 1800)
            )
            if dist == 0:
                weight = 0
            return self.out + weight * (np.array([x, y]) - self.out)
        return self.out
