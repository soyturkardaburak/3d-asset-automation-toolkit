"""Generate distance LODs. Ratios are faces kept, matching Unreal/Unity LOD screensize stacks."""

from __future__ import annotations

import bpy

from assetkit.blender.scene import create_collection, link_exclusive, select_only
from assetkit.naming import collection_name, mesh_name


def triangle_count(obj) -> int:
    mesh = obj.data
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def generate_lods(meshes: list, base: str, settings: dict, style: str = "unreal") -> list[dict]:
    ratios = [float(r) for r in settings.get("ratios") or []]
    method = (settings.get("method") or "decimate").lower()
    min_tris = int(settings.get("min_tris") or 64)
    records: list[dict] = []

    lod_root = None
    if settings.get("collection", True):
        lod_root = create_collection(f"{collection_name(base)}_LODs")

    for obj in meshes:
        lod0_tris = triangle_count(obj)
        records.append(
            {
                "object": obj.name,
                "lod": 0,
                "ratio": 1.0,
                "triangles": lod0_tris,
            }
        )
        previous = obj
        for i, ratio in enumerate(ratios, start=1):
            source_tris = triangle_count(previous)
            if source_tris <= min_tris:
                break
            clone = _duplicate(previous)
            _apply_reduction(clone, method, ratio)
            lod_tris = triangle_count(clone)
            if lod_tris < min_tris and source_tris > min_tris:
                # Reduction went too far; keep the clone anyway if it is still a mesh.
                pass
            clone.name = mesh_name(_strip_lod(previous.name, style), lod=i, style=style)
            if clone.data:
                clone.data.name = clone.name
            clone.hide_render = True
            if lod_root:
                link_exclusive(clone, lod_root)
            records.append(
                {
                    "object": clone.name,
                    "lod": i,
                    "ratio": ratio,
                    "triangles": lod_tris,
                    "source": previous.name,
                }
            )
            previous = clone
    return records


def lod_objects_by_level(meshes: list) -> dict[int, list]:
    """Group current scene meshes into LOD buckets from object names."""
    buckets: dict[int, list] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        level = _lod_level(obj.name)
        buckets.setdefault(level, []).append(obj)
    if not buckets:
        buckets[0] = list(meshes)
    return buckets


def _duplicate(obj):
    select_only([obj])
    bpy.ops.object.duplicate()
    clone = bpy.context.active_object
    clone.parent = obj.parent
    return clone


def _apply_reduction(obj, method: str, ratio: float) -> None:
    select_only([obj])
    if method == "unsubdivide":
        iterations = max(1, int(round(1.0 / max(ratio, 0.05) - 1.0)))
        mod = obj.modifiers.new(name="ASSETKIT_UNSUB", type="DECIMATE")
        mod.decimate_type = "UNSUBDIV"
        mod.iterations = min(iterations, 4)
    else:
        mod = obj.modifiers.new(name="ASSETKIT_DECIMATE", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(0.01, min(ratio, 1.0))
        if hasattr(mod, "use_collapse_triangulate"):
            mod.use_collapse_triangulate = False
        if hasattr(mod, "use_symmetry"):
            mod.use_symmetry = False
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _lod_level(name: str) -> int:
    upper = name.upper()
    for i in range(8, -1, -1):
        if f"_LOD{i}" in upper or f"_LOD_{i}" in upper:
            return i
    return 0


def _strip_lod(name: str, style: str) -> str:
    import re

    cleaned = re.sub(r"_LOD_?\d+$", "", name, flags=re.I)
    cleaned = re.sub(r"^SM_", "", cleaned)
    return cleaned
