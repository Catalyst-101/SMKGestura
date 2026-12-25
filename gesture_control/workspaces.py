"""Profile records contain executable paths and geometry, never document titles."""

import itertools
import json
import math
import os
import time
from uuid import uuid4

from .windows import LAYOUTS, absolute, regions, relative

TEMPLATES = {
    "Capture current": ("Saved", "Select the windows to restore."),
    "Development": ("Three windows", "Choose editor, terminal and browser."),
    "Study": ("Three windows", "Choose reader, notes and browser."),
    "Presentation": ("Two columns", "Choose slides and timer. Use Annotate in Tools."),
    "Entertainment": ("Two columns", "Choose player and browser."),
}


def record(w, work, pose):
    return dict(
        path=w.path,
        monitor=w.monitor,
        rect=relative(w.rect, work[w.monitor]),
        state=w.state,
        pose=pose.tolist() if pose is not None else None,
    )


def match(profile, windows, work):
    available = list(windows)
    changes = []
    missing = []
    poses = {}
    moved = False
    for i, a in enumerate(profile["apps"]):
        win = next((w for w in available if w.path.casefold() == a["path"].casefold()), None)
        if not win:
            missing.append(a["path"])
            continue
        available.remove(win)
        name = a["monitor"]
        if name not in work:
            name = next(iter(work))
            moved = True
        if profile["layout"] == "Saved":
            changes.append((win, absolute(a["rect"], work[name]), a["state"]))
        else:
            boxes = regions(profile["layout"], work[name])
            if i < len(boxes):
                changes.append((win, boxes[i], "normal"))
        if a["pose"]:
            poses[win.hwnd] = a["pose"]
    return changes, missing, poses, moved


def vector(a, n, limit):
    return (
        isinstance(a, list)
        and len(a) == n
        and all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= limit for v in a)
    )


def validate(p):
    return (
        isinstance(p, dict)
        and all(isinstance(p[k], str) for k in ["id", "name", "description", "layout", "macro", "view"])
        and p["layout"] in ["Saved", *LAYOUTS]
        and len(p["id"]) == 32
        and p["name"].strip()
        and isinstance(p["apps"], list)
        and 1 <= len(p["apps"]) <= (len(LAYOUTS[p["layout"]]) if p["layout"] in LAYOUTS else 64)
        and all(
            isinstance(a["path"], str)
            and a["path"]
            and isinstance(a["monitor"], str)
            and vector(a["rect"], 4, 100)
            and min(a["rect"][2:]) > 0
            and a["state"] in ("normal", "minimized", "maximized")
            and (a["pose"] is None or vector(a["pose"], 5, 200))
            for a in p["apps"]
        )
    )


class Workspaces:
    def __init__(self, path):
        self.path = path
        self.profiles = []
        self.counts = {}
        self.collect = False
        self.last = None
        self.active = ""
        self.error = ""
        if path.exists():
            try:
                d = json.loads(path.read_text(encoding="utf8"))
                if (
                    d["version"] != 1
                    or not isinstance(d["profiles"], list)
                    or not all(validate(p) for p in d["profiles"])
                    or not all(type(v) is int and v >= 0 for v in d["counts"].values())
                ):
                    raise ValueError()
                self.profiles = d["profiles"]
                self.collect = d["collect"] is True
                self.counts = d["counts"]
                self.active = d.get("active", "")
            except (ValueError, AttributeError, KeyError, TypeError, OSError, OverflowError, RecursionError):
                self.error = "Cannot read workspaces.json. Existing file preserved."

    def save(self):
        if self.error:
            raise ValueError(self.error)
        data = dict(version=1, profiles=self.profiles, counts=self.counts, collect=self.collect, active=self.active)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, allow_nan=False), encoding="utf8")
        tmp.replace(self.path)

    def observe(self, windows, now=None):
        now = time.monotonic() if now is None else now
        if not self.collect or self.last is not None and now - self.last < 300:
            return
        self.last = now
        for pair in itertools.combinations(sorted({w.exe for w in windows})[:32], 2):
            key = " | ".join(pair)
            self.counts[key] = self.counts.get(key, 0) + 1
        self.save()

    def recommended(self):
        return sorted(((n, k) for k, n in self.counts.items() if n >= 3), reverse=True)

    def put(self, p):
        if not validate(p):
            raise ValueError("Choose at least one valid application.")
        self.profiles = [a for a in self.profiles if a["id"] != p["id"]] + [p]
        self.save()

    def duplicate(self, p):
        self.put(dict(p, id=uuid4().hex, name=p["name"] + " copy"))


def launchable(path):
    return (
        os.path.isabs(path)
        and len(os.path.splitdrive(path)[0]) == 2
        and path.lower().endswith(".exe")
        and os.path.isfile(path)
    )
