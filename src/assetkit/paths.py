"""Locate a Blender executable across Windows, macOS, and Linux."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

WINDOWS_CANDIDATES = [
    r"C:\Program Files\Blender Foundation\Blender {ver}\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender\blender.exe",
    r"C:\Program Files (x86)\Blender Foundation\Blender {ver}\blender.exe",
]

MAC_CANDIDATES = [
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "/Applications/Blender {ver}/Blender.app/Contents/MacOS/Blender",
]

LINUX_CANDIDATES = [
    "/usr/bin/blender",
    "/usr/local/bin/blender",
    "/snap/bin/blender",
    "/opt/blender/blender",
]

RECENT_VERSIONS = [
    "5.0",
    "4.5",
    "4.4",
    "4.3",
    "4.2",
    "4.1",
    "4.0",
    "3.6",
    "3.5",
    "3.4",
]


def _expand(template: str) -> list[Path]:
    if "{ver}" in template:
        return [Path(template.format(ver=v)) for v in RECENT_VERSIONS]
    return [Path(template)]


def find_blender(explicit: str | Path | None = None) -> Path | None:
    if explicit:
        path = Path(explicit)
        return path if path.exists() else None

    env = os.environ.get("BLENDER_PATH") or os.environ.get("BLENDER_EXE")
    if env:
        path = Path(env)
        if path.exists():
            return path

    which = shutil.which("blender") or shutil.which("Blender")
    if which:
        return Path(which)

    templates: list[str]
    if sys.platform == "win32":
        templates = WINDOWS_CANDIDATES
        steam = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / (
            r"Steam\steamapps\common\Blender\blender.exe"
        )
        extra = [steam]
    elif sys.platform == "darwin":
        templates = MAC_CANDIDATES
        extra = []
    else:
        templates = LINUX_CANDIDATES
        extra = []

    candidates: list[Path] = []
    for template in templates:
        candidates.extend(_expand(template))
    candidates.extend(extra)

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None
