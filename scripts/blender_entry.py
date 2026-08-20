"""Optional direct Blender invocation:

    blender --background --factory-startup --python scripts/blender_entry.py -- --job job.json --src src
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    job_path = None
    src_path = None
    i = 0
    while i < len(argv):
        if argv[i] == "--job" and i + 1 < len(argv):
            job_path = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--src" and i + 1 < len(argv):
            src_path = argv[i + 1]
            i += 2
            continue
        i += 1

    if src_path:
        sys.path.insert(0, src_path)
    else:
        repo_src = Path(__file__).resolve().parents[1] / "src"
        sys.path.insert(0, str(repo_src))

    if not job_path:
        raise SystemExit("Missing --job path")

    from assetkit.blender.pipeline import run

    return run(job_path)


if __name__ == "__main__":
    raise SystemExit(main())
