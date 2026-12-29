"""Copy installed runtime dependency notices into a release package."""

from __future__ import annotations

import importlib.metadata as metadata
import re
from pathlib import Path

from packaging.requirements import Requirement

RUNTIME_DISTRIBUTIONS = (
    "aiortc",
    "qrcode",
    "pillow",
    "mediapipe",
    "sounddevice",
    "pynput",
    "PySide6-Essentials",
    "psutil",
    "numpy",
    "opencv-contrib-python",
    "pycaw",
    "comtypes",
)
NOTICE_WORDS = ("license", "licence", "copying", "notice", "copyright")


def _name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def _runtime_distributions() -> list[metadata.Distribution]:
    pending = list(RUNTIME_DISTRIBUTIONS)
    found: dict[str, metadata.Distribution] = {}
    while pending:
        requested = pending.pop()
        dist = metadata.distribution(requested)
        name = _name(dist.metadata["Name"])
        if name in found:
            continue
        found[name] = dist
        for dependency in dist.requires or ():
            requirement = Requirement(dependency)
            if requirement.marker is None or requirement.marker.evaluate({"extra": ""}):
                pending.append(requirement.name)
    return [found[name] for name in sorted(found)]


def write_notices(package_folder: Path) -> None:
    """Write an inventory and the license files supplied by installed wheels."""
    license_root = package_folder / "THIRD_PARTY_LICENSES"
    lines = [
        "# Third-party notices",
        "",
        "SMKGestura's own copyright and MIT license are in `LICENSE`. This inventory",
        "was generated from the installed Python runtime dependencies used for this",
        "Windows build. Original license and notice files supplied by those packages",
        "are copied into `THIRD_PARTY_LICENSES/`.",
        "",
        "| Package | Version | Declared license | Included files |",
        "|---|---|---|---|",
    ]
    for dist in _runtime_distributions():
        name = dist.metadata["Name"]
        version = dist.version
        declared = dist.metadata.get("License-Expression") or dist.metadata.get("License") or "See package metadata"
        declared = declared.splitlines()[0].strip().replace("|", "\\|")[:120]
        copied = []
        candidates = sorted(
            (
                entry
                for entry in dist.files or ()
                if any(word in entry.name.lower() for word in NOTICE_WORDS)
                or str(entry) == "_sounddevice_data/portaudio-binaries/README.md"
            ),
            key=str,
        )
        for index, entry in enumerate(candidates, 1):
            source = Path(dist.locate_file(entry))
            if not source.is_file() or source.stat().st_size > 2_000_000:
                continue
            raw = source.read_bytes()
            if b"\0" in raw:
                continue
            destination = license_root / _name(name) / f"{index:02d}-{entry.name}"
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            copied.append(str(destination.relative_to(package_folder)).replace("\\", "/"))
        file_list = ", ".join(f"`{path}`" for path in copied) if copied else "None supplied in installed package"
        lines.append(f"| {name} | {version} | {declared} | {file_list} |")
    lines.extend(
        [
            "",
            "## Additional upstream references",
            "",
            "- The FlatBuffers wheel declares Apache 2.0 but supplies no license file in its",
            "  installed metadata. Upstream license: https://github.com/google/flatbuffers/blob/master/LICENSE",
            "- PySide6 Essentials and Shiboken6 declare LGPL/GPL options. Their installed",
            "  wheels supply a commercial-license reference file only. Community license",
            "  information: https://doc.qt.io/qtforpython-6/overviews/qtdoc-lgpl.html",
            "  and https://doc.qt.io/qt-6/licensing.html",
        ]
    )
    (package_folder / "THIRD_PARTY_NOTICES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
