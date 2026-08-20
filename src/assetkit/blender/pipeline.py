"""Headless pipeline executed inside Blender."""

from __future__ import annotations

import json
import traceback
from pathlib import Path
from typing import Any

from assetkit.blender import exporter, importer, lods, materials, namer, optimizer, preview, stats
from assetkit.blender.scene import clear_scene

DEMO_ASSETS = ("Crate", "Barrel", "Rock")


def run(job_path: str) -> int:
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    output_dir = Path(job["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"assets": [], "errors": [], "engine_preset": job.get("engine_preset")}

    files = _iter_sources(job)
    if not files:
        report["errors"].append(
            {
                "file": job.get("input_dir"),
                "error": "No importable 3D files found. Drop FBX/OBJ/GLB into the inbox or pass --demo.",
            }
        )
        _write_report(output_dir, report)
        return 1

    for index, source in enumerate(files, start=1):
        _progress(index, len(files), str(source))
        try:
            asset = process_one(source, job)
            report["assets"].append(asset)
        except Exception as exc:
            report["errors"].append(
                {
                    "file": str(source),
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                }
            )

    _write_report(output_dir, report)
    return 0 if report["assets"] else 1


def process_one(source: str | Path, job: dict[str, Any]) -> dict[str, Any]:
    clear_scene()
    steps = job.get("steps") or {}
    style = (job.get("naming") or {}).get("style") or job.get("engine_preset") or "unreal"
    demo_name = _demo_name(source)

    if demo_name:
        mesh = importer.create_demo_mesh(demo_name)
        meshes = [mesh]
        source_label = f"demo://{demo_name}"
        source_path = demo_name
    else:
        source_path = str(source)
        imported = importer.import_file(source_path)
        meshes = importer.gather_meshes(imported)
        source_label = source_path

    if not meshes:
        raise RuntimeError("Import produced no mesh objects")

    mode = (job.get("import") or {}).get("asset_mode") or "hierarchy"
    if mode == "join":
        joined = importer.join_meshes(meshes)
        meshes = [joined] if joined else meshes
    elif len(meshes) > 1:
        importer.parent_under_empty(meshes, Path(source_path).stem)

    if steps.get("optimize", True):
        optimizer.optimize_meshes(meshes, job.get("optimize") or {})

    base = namer.rename_asset(
        meshes,
        source_path,
        job.get("naming") or {},
        input_root=job.get("input_dir"),
        lod=0,
    )

    material_names: list[str] = []
    if steps.get("materials", True):
        material_names = materials.organize_materials(
            meshes, base, job.get("materials") or {}, style=style
        )
    else:
        material_names = [
            slot.material.name
            for obj in meshes
            for slot in obj.material_slots
            if slot.material
        ]

    lod_records: list[dict[str, Any]] = []
    if steps.get("lods", True):
        lod_records = lods.generate_lods(meshes, base, job.get("lods") or {}, style=style)

    mesh_stats = stats.collect_stats(meshes)

    output_dir = Path(job["output_dir"])
    asset_dir = output_dir / "assets" / base
    asset_dir.mkdir(parents=True, exist_ok=True)

    preview_paths: list[str] = []
    preview_error = None
    if steps.get("preview", True):
        try:
            preview_paths = preview.render_previews(
                meshes, asset_dir / "previews", base, job.get("preview") or {}
            )
        except Exception as exc:
            preview_error = str(exc)

    exports: list[str] = []
    if steps.get("export", True):
        buckets = lods.lod_objects_by_level(meshes)
        exports = exporter.export_lod_set(
            buckets,
            asset_dir / "exports",
            base,
            job.get("export") or {},
            engine=job.get("engine_preset") or "unreal",
        )
        if (job.get("export") or {}).get("write_blend"):
            exports.append(exporter.write_blend(asset_dir / f"{base}.blend"))

    return {
        "name": base,
        "source": source_label,
        "asset_dir": str(asset_dir),
        "objects": [obj.name for obj in meshes],
        "materials": material_names,
        "stats": mesh_stats,
        "lods": lod_records,
        "preview": preview_paths[0] if preview_paths else None,
        "previews": preview_paths,
        "preview_error": preview_error,
        "exports": exports,
    }


def _iter_sources(job: dict[str, Any]) -> list[str]:
    if job.get("demo"):
        return [f"__demo__/{name}" for name in DEMO_ASSETS]
    explicit = job.get("files")
    if explicit:
        return [str(p) for p in explicit]
    root = Path(job.get("input_dir") or ".")
    if not root.exists():
        return []
    extensions = {
        ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        for ext in (job.get("import") or {}).get("extensions")
        or [".fbx", ".obj", ".glb", ".gltf", ".blend"]
    }
    iterator = root.rglob("*") if job.get("recursive", True) else root.glob("*")
    files = [
        str(path)
        for path in iterator
        if path.is_file() and path.suffix.lower() in extensions and not path.name.endswith(".blend1")
    ]
    return sorted(files)


def _demo_name(source: str | Path) -> str | None:
    text = str(source).replace("\\", "/")
    if text.startswith("__demo__/"):
        return text.split("/", 1)[1]
    if text.startswith("demo://"):
        return text.split("://", 1)[1]
    return None


def _write_report(output_dir: Path, report: dict[str, Any]) -> None:
    (output_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def _progress(index: int, total: int, source: str) -> None:
    payload = json.dumps({"index": index, "total": total, "source": source})
    print(f"ASSETKIT_PROGRESS {payload}", flush=True)
