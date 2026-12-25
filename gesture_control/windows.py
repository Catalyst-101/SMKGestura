"""Windows boundary. Store physical pixel rectangles as left, top, width, height."""

import ctypes as C
import os
import sys
from ctypes import wintypes as W
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class Window:
    hwnd: int
    pid: int
    title: str
    exe: str
    path: str
    rect: tuple
    monitor: str
    state: str = "normal"


class Monitor(C.Structure):
    _fields_ = [("size", W.DWORD), ("bounds", W.RECT), ("work", W.RECT), ("flags", W.DWORD), ("name", C.c_wchar * 32)]


class Placement(C.Structure):
    _fields_ = [
        ("length", W.UINT),
        ("flags", W.UINT),
        ("show", W.UINT),
        ("min", W.POINT),
        ("max", W.POINT),
        ("normal", W.RECT),
    ]


class Thumb(C.Structure):
    _fields_ = [
        ("flags", W.DWORD),
        ("dest", W.RECT),
        ("src", W.RECT),
        ("opacity", W.BYTE),
        ("visible", W.BOOL),
        ("client", W.BOOL),
    ]


if sys.platform == "win32":
    user = C.WinDLL("user32", use_last_error=True)
    dwm = C.WinDLL("dwmapi")
    user.MonitorFromWindow.restype = W.HANDLE
    user.GetForegroundWindow.restype = W.HWND
else:
    user = None


def rect(r):
    return (r.left, r.top, r.right - r.left, r.bottom - r.top)


def info(handle):
    m = Monitor()
    m.size = C.sizeof(m)
    if not user.GetMonitorInfoW(W.HANDLE(handle), C.byref(m)):
        raise OSError("Display disconnected")
    return m


def monitors():
    found = {}
    if user:

        @C.WINFUNCTYPE(W.BOOL, W.HANDLE, W.HDC, C.POINTER(W.RECT), W.LPARAM)
        def visit(handle, *_):
            try:
                m = info(handle)
                found[m.name] = rect(m.work)
            except OSError:
                pass
            return True

        user.EnumDisplayMonitors(None, None, visit, 0)
    return found


def eligible(pid, title, kind, style, visible, cloaked):
    return bool(
        pid
        and pid != os.getpid()
        and title.strip()
        and visible
        and not cloaked
        and not style & 0x08000080
        and kind
        not in (
            "Shell_TrayWnd",
            "Shell_SecondaryTrayWnd",
            "Progman",
            "WorkerW",
            "Windows.UI.Core.CoreWindow",
            "DV2ControlHost",
        )
    )


def owner(h):
    pid = W.DWORD()
    user.GetWindowThreadProcessId(W.HWND(h), C.byref(pid))
    return pid.value


def discover():
    found = []
    if not user:
        return found

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(h, _):
        try:
            pid = owner(h)
            if pid == os.getpid() or not user.IsWindowVisible(h):
                return True
            title = C.create_unicode_buffer(512)
            kind = C.create_unicode_buffer(128)
            user.GetWindowTextW(h, title, 512)
            user.GetClassNameW(h, kind, 128)
            cloaked = W.DWORD()
            dwm.DwmGetWindowAttribute(h, 14, C.byref(cloaked), 4)
            if not eligible(pid, title.value, kind.value, user.GetWindowLongW(h, -20), True, cloaked.value):
                return True
            proc = psutil.Process(pid)
            path = proc.exe()
            m = info(user.MonitorFromWindow(h, 2))
            r = W.RECT()
            p = Placement()
            p.length = C.sizeof(p)
            if not user.GetWindowRect(h, C.byref(r)) or not user.GetWindowPlacement(h, C.byref(p)):
                return True
            state = "minimized" if user.IsIconic(h) else "maximized" if user.IsZoomed(h) else "normal"
            x, y, w, ht = rect(r)
            if state != "normal":
                x, y, w, ht = rect(p.normal)
                x += m.work.left - m.bounds.left
                y += m.work.top - m.bounds.top
            if w > 0 and ht > 0:
                found.append(Window(h, pid, title.value, proc.name().lower(), path, (x, y, w, ht), m.name, state))
        except (psutil.Error, OSError):
            pass
        return True

    user.EnumWindows(visit, 0)
    return found


def valid(win):
    return bool(
        win
        and user
        and user.IsWindow(win.hwnd)
        and owner(win.hwnd) == win.pid
        and win.pid != os.getpid()
        and user.IsWindowVisible(win.hwnd)
    )


def foreground(win):
    return valid(win) and user.GetForegroundWindow() == win.hwnd


def clamp(box, area):
    x, y, w, h = box
    left, t, a, b = area
    w = min(a, max(160, round(w)))
    h = min(b, max(100, round(h)))
    return (max(left, min(left + a - w, round(x))), max(t, min(t + b - h, round(y))), w, h)


def relative(box, area):
    x, y, w, h = box
    left, t, a, b = area
    return [(x - left) / a, (y - t) / b, w / a, h / b]


def absolute(box, area):
    x, y, w, h = box
    left, t, a, b = area
    return clamp((left + x * a, t + y * b, w * a, h * b), area)


LAYOUTS = {
    "Two columns": [(0, 0, 0.5, 1), (0.5, 0, 0.5, 1)],
    "Three windows": [(0, 0, 0.6, 1), (0.6, 0, 0.4, 0.5), (0.6, 0.5, 0.4, 0.5)],
    "Quarters": [(x, y, 0.5, 0.5) for y in (0, 0.5) for x in (0, 0.5)],
    "Top and bottom": [(0, 0, 1, 0.5), (0, 0.5, 1, 0.5)],
    "Focus": [(0, 0, 1, 1)],
}


def regions(layout, area):
    return [absolute(box, area) for box in LAYOUTS[layout]]


class Desktop:
    def __init__(self, allowed):
        self.allowed = allowed
        self.previous = {}

    def act(self, win, verb, box=None, confirmed=False):
        if not self.allowed("windows"):
            raise PermissionError("Allow window management under Tools → Permissions.")
        if not valid(win):
            raise OSError("Window changed. Refresh and select again.")
        h = win.hwnd
        if verb == "close":
            if not confirmed:
                raise PermissionError("Confirm closing this window first.")
            if not user.PostMessageW(h, 0x10, 0, 0):
                raise OSError("Close request refused.")
        elif verb == "activate":
            if user.IsIconic(h):
                user.ShowWindowAsync(h, 9)
            if not user.SetForegroundWindow(h):
                raise OSError("Windows blocked activation. Select the app on the taskbar.")
        elif verb in ("minimized", "maximized", "normal"):
            if not user.ShowWindowAsync(h, {"minimized": 6, "maximized": 3, "normal": 9}[verb]):
                raise OSError("Window did not accept the request.")
        elif verb == "place":
            if user.IsIconic(h) or user.IsZoomed(h):
                if user.IsHungAppWindow(h):
                    raise OSError("Application is not responding.")
                user.ShowWindow(h, 9)
                if user.IsZoomed(h):
                    user.ShowWindow(h, 9)
            if not user.SetWindowPos(h, 0, *box, 0x0014):
                raise OSError("Window refused the new size or position.")
            r = W.RECT()
            if user.GetWindowRect(h, C.byref(r)) and any(abs(a - b) > 3 for a, b in zip(rect(r), box)):
                raise OSError("Application constrained the requested position or size.")
        else:
            raise ValueError("Unknown operation")

    def apply(self, changes, undo=False):
        current = {w.hwnd: w for w in discover()}
        errors = []
        if not undo and changes:
            self.previous = {}
        for win, box, state in changes:
            try:
                if win.hwnd not in current or current[win.hwnd].pid != win.pid:
                    raise OSError("refresh windows")
                if not undo:
                    self.previous[win.hwnd] = current[win.hwnd]
                self.act(win, "place", box)
                if state != "normal":
                    self.act(win, state)
            except OSError as e:
                errors.append(f"{win.exe} · {e}")
        return errors

    def undo(self):
        result = self.apply([(w, w.rect, w.state) for w in self.previous.values()], True)
        if not result:
            self.previous.clear()
        return result


class Thumbnail:
    """DWM composites directly to our top-level window. No application pixels read."""

    handle = None

    def close(self):
        if self.handle:
            dwm.DwmUnregisterThumbnail(self.handle)
            self.handle = None

    def show(self, target, win, width, height):
        self.close()
        if not valid(win) or win.state == "minimized":
            return False
        affinity = W.DWORD()
        if user.GetWindowDisplayAffinity(win.hwnd, C.byref(affinity)) and affinity.value:
            return False
        handle = W.HANDLE()
        if dwm.DwmRegisterThumbnail(W.HWND(target), W.HWND(win.hwnd), C.byref(handle)):
            return False
        self.handle = handle
        size = W.SIZE()
        if dwm.DwmQueryThumbnailSourceSize(handle, C.byref(size)) or min(size.cx, size.cy) < 1:
            self.close()
            return False
        scale = min(width / size.cx, height / size.cy)
        w, h = int(size.cx * scale), int(size.cy * scale)
        x, y = (width - w) // 2, (height - h) // 2
        if dwm.DwmUpdateThumbnailProperties(
            handle, C.byref(Thumb(1 | 8, W.RECT(x, y, x + w, y + h), W.RECT(), 255, True, False))
        ):
            self.close()
            return False
        return True
