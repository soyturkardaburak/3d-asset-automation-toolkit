"""Launch Blender in background mode with a JSON job payload."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from assetkit.paths import find_blender

BOOTSTRAP = r"""
import json
import sys
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1 :]
job_path = None
src_path = None
for i, arg in enumerate(args):
    if arg == "--job" and i + 1 < len(args):
        job_path = args[i + 1]
    elif arg == "--src" and i + 1 < len(args):
        src_path = args[i + 1]

if src_path:
    sys.path.insert(0, src_path)

from assetkit.blender.pipeline import run

raise SystemExit(run(job_path))
"""


def package_src_root() -> Path:
    """Directory that contains the `assetkit` package (…/src)."""
    return Path(__file__).resolve().parent.parent


def run_blender_job(
    job: dict,
    *,
    blender: Path | None = None,
    timeout: int | None = None,
    log: Callable[[str], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    blender_exe = blender or find_blender()
    if blender_exe is None:
        raise FileNotFoundError(
            "Blender executable not found. Set BLENDER_PATH or pass --blender."
        )

    emit = log or (lambda _line: None)
    src_root = package_src_root()

    with tempfile.TemporaryDirectory(prefix="assetkit_") as tmp:
        tmp_path = Path(tmp)
        job_path = tmp_path / "job.json"
        script_path = tmp_path / "bootstrap.py"
        job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
        script_path.write_text(BOOTSTRAP, encoding="utf-8")

        cmd = [
            str(blender_exe),
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(script_path),
            "--",
            "--job",
            str(job_path),
            "--src",
            str(src_root),
        ]
        emit(" ".join(cmd))
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        result = subprocess.run(
            cmd,
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
            capture_output=True,
        )
        if result.stdout:
            emit(result.stdout)
        if result.stderr:
            emit(result.stderr)
        return result


def blender_version(blender: Path | None = None) -> str | None:
    blender_exe = blender or find_blender()
    if blender_exe is None:
        return None
    try:
        result = subprocess.run(
            [str(blender_exe), "--version"],
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
        )
    except OSError:
        return None
    line = (result.stdout or result.stderr or "").splitlines()
    return line[0].strip() if line else None
