"""Apply engine naming conventions to objects, meshes, collections, and materials."""

from __future__ import annotations

from assetkit.blender.scene import create_collection, link_exclusive
from assetkit.naming import asset_base_name, collection_name, material_name, mesh_name


def rename_asset(
    meshes: list,
    source_path: str,
    settings: dict,
    input_root: str | None = None,
    lod: int = 0,
) -> str:
    style = settings.get("style", "unreal")
    base = asset_base_name(
        source_path,
        style=style,
        prefix=settings.get("prefix") or "",
        suffix=settings.get("suffix") or "",
        folder_as_category=bool(settings.get("folder_as_category", True)),
        input_root=input_root,
        lowercase_generic=bool(settings.get("lowercase_generic", True)),
    )
    coll = create_collection(collection_name(base))
    for obj in meshes:
        link_exclusive(obj, coll)
        parent = obj.parent
        if parent and parent.name not in {o.name for o in coll.objects}:
            try:
                link_exclusive(parent, coll)
            except Exception:
                pass

    for index, obj in enumerate(meshes):
        suffix_name = mesh_name(base if len(meshes) == 1 else f"{base}_{index:02d}", lod=lod, style=style)
        obj.name = suffix_name
        if obj.data:
            obj.data.name = suffix_name
        _rename_object_materials(obj, base, style)
    return base


def _rename_object_materials(obj, base: str, style: str) -> None:
    for slot_i, slot in enumerate(obj.material_slots):
        mat = slot.material
        if mat is None:
            continue
        mat.name = material_name(base, slot=slot_i, style=style)
