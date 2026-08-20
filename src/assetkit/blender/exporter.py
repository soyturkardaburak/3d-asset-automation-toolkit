"""FBX / glTF export with Unity and Unreal axis & unit presets."""

from __future__ import annotations

from pathlib import Path

import bpy

from assetkit.blender.scene import select_only


def export_lod_set(
    lod_buckets: dict[int, list],
    dest_dir: Path,
    base: str,
    settings: dict,
    engine: str = "unreal",
) -> list[str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    formats = [f.lower() for f in settings.get("formats") or ["fbx", "glb"]]
    lod_mode = (settings.get("lod_mode") or "separate").lower()
    written: list[str] = []

    levels = sorted(lod_buckets)
    if lod_mode == "lod0_only":
        levels = [0] if 0 in lod_buckets else levels[:1]

    for level in levels:
        objects = lod_buckets.get(level) or []
        if not objects:
            continue
        stem = f"{base}_LOD{level}" if lod_mode == "separate" else base
        if "fbx" in formats:
            path = dest_dir / "fbx" / f"{stem}.fbx"
            export_fbx(objects, path, settings, engine)
            written.append(str(path))
        if "glb" in formats or "gltf" in formats:
            ext = "glb" if "glb" in formats else "gltf"
            path = dest_dir / ext / f"{stem}.{ext}"
            export_gltf(objects, path, settings, ext.upper())
            written.append(str(path))
    return written


def export_fbx(objects: list, path: Path, settings: dict, engine: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    select_only(objects)
    engine = (engine or "unreal").lower()
    kwargs = dict(
        filepath=str(path),
        use_selection=True,
        object_types={"MESH", "EMPTY", "ARMATURE"},
        use_mesh_modifiers=bool(settings.get("apply_modifiers", True)),
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY" if settings.get("embed_textures", True) else "AUTO",
        embed_textures=bool(settings.get("embed_textures", True)),
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
    )
    explicit = settings.get("fbx_scale")
    if explicit is not None:
        scale = float(explicit)
    elif engine == "unreal":
        # Blender meters → Unreal centimeters. Disable "Convert Scene Unit" on import.
        scale = 100.0
    else:
        scale = 1.0
    kwargs.update(axis_forward="-Z", axis_up="Y", global_scale=scale)
    bpy.ops.export_scene.fbx(**kwargs)


def export_gltf(objects: list, path: Path, settings: dict, fmt: str = "GLB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    select_only(objects)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB" if fmt.upper() == "GLB" else "GLTF_SEPARATE",
        use_selection=True,
        export_apply=bool(settings.get("apply_modifiers", True)),
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
    )


def write_blend(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
    return str(path)
