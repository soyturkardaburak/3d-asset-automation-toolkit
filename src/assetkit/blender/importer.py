"""Format-aware batch import. Tracks newly created objects so mixed scenes stay isolated."""

from __future__ import annotations

from pathlib import Path

import bpy

from assetkit.blender.compat import blender_version
from assetkit.blender.scene import select_only

_USD_SUFFIXES = {".usd", ".usda", ".usdc", ".usdz"}


def snapshot_objects() -> set[str]:
    return {obj.name for obj in bpy.data.objects}


def imported_since(before: set[str]) -> list:
    return [obj for obj in bpy.data.objects if obj.name not in before]


def import_file(path: str | Path) -> list:
    path = Path(path)
    suffix = path.suffix.lower()
    before = snapshot_objects()
    filepath = str(path)

    if suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=filepath)
    elif suffix == ".obj":
        _import_obj(filepath)
    elif suffix in {".gltf", ".glb"}:
        bpy.ops.import_scene.gltf(filepath=filepath)
    elif suffix == ".stl":
        _import_stl(filepath)
    elif suffix == ".ply":
        _import_ply(filepath)
    elif suffix == ".dae":
        bpy.ops.wm.collada_import(filepath=filepath)
    elif suffix == ".abc":
        bpy.ops.wm.alembic_import(filepath=filepath)
    elif suffix in _USD_SUFFIXES:
        _import_usd(filepath)
    elif suffix == ".blend":
        _import_blend(filepath)
    else:
        raise ValueError(f"Unsupported format: {suffix}")

    objects = imported_since(before)
    meshes = [o for o in objects if o.type == "MESH"]
    if meshes:
        select_only(meshes)
    return objects


def _import_obj(filepath: str) -> None:
    if blender_version() >= (4, 0, 0) and hasattr(bpy.ops.wm, "obj_import"):
        bpy.ops.wm.obj_import(filepath=filepath)
    else:
        bpy.ops.import_scene.obj(filepath=filepath)


def _import_stl(filepath: str) -> None:
    if hasattr(bpy.ops.wm, "stl_import"):
        bpy.ops.wm.stl_import(filepath=filepath)
    else:
        bpy.ops.import_mesh.stl(filepath=filepath)


def _import_ply(filepath: str) -> None:
    if hasattr(bpy.ops.wm, "ply_import"):
        bpy.ops.wm.ply_import(filepath=filepath)
    else:
        bpy.ops.import_mesh.ply(filepath=filepath)


def _import_usd(filepath: str) -> None:
    if hasattr(bpy.ops.wm, "usd_import"):
        bpy.ops.wm.usd_import(filepath=filepath)
    else:
        raise RuntimeError("This Blender build has no USD importer")


def _import_blend(filepath: str) -> None:
    with bpy.data.libraries.load(filepath, link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
    for obj in data_to.objects:
        if obj is not None:
            bpy.context.scene.collection.objects.link(obj)


def gather_meshes(imported: list) -> list:
    meshes = [o for o in imported if o.type == "MESH"]
    # Include mesh children of imported empties / armatures.
    names = {o.name for o in imported}
    for obj in list(imported):
        for child in obj.children_recursive:
            if child.type == "MESH" and child.name not in names:
                meshes.append(child)
                names.add(child.name)
    return meshes


def parent_under_empty(meshes: list, name: str):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = name
    for obj in meshes:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()
    return root


def join_meshes(meshes: list):
    if not meshes:
        return None
    if len(meshes) == 1:
        select_only(meshes)
        return meshes[0]
    select_only(meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def create_demo_mesh(name: str):
    """Single primitive so the toolkit is runnable without source files."""
    specs = {
        "Crate": ("cube", {"size": 1.0, "location": (0.0, 0.0, 0.5)}),
        "Barrel": ("cylinder", {"radius": 0.35, "depth": 0.9, "location": (0.0, 0.0, 0.45)}),
        "Rock": ("ico_sphere", {"radius": 0.45, "subdivisions": 2, "location": (0.0, 0.0, 0.45)}),
    }
    kind, kwargs = specs.get(name, specs["Crate"])
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=kwargs["size"], location=kwargs["location"])
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(
            radius=kwargs["radius"], depth=kwargs["depth"], location=kwargs["location"]
        )
    else:
        bpy.ops.mesh.primitive_ico_sphere_add(
            radius=kwargs["radius"],
            subdivisions=kwargs["subdivisions"],
            location=kwargs["location"],
        )
    obj = bpy.context.active_object
    obj.name = name
    return obj


def create_demo_meshes() -> list:
    return [create_demo_mesh(name) for name in ("Crate", "Barrel", "Rock")]
