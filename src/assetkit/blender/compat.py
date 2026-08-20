"""Blender version shims (3.6 LTS through 4.x / 5.x)."""

from __future__ import annotations

import bpy


def blender_version() -> tuple[int, int, int]:
    return tuple(bpy.app.version[:3])  # type: ignore[return-value]


def available_render_engines() -> set[str]:
    try:
        prop = bpy.context.scene.render.bl_rna.properties["engine"]
        return {item.identifier for item in prop.enum_items}
    except Exception:
        return set()


def eevee_engine() -> str:
    """Blender 4.2-4.5 used BLENDER_EEVEE_NEXT; 3.x and 5.x use BLENDER_EEVEE."""
    engines = available_render_engines()
    for name in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if name in engines:
            return name
    if "CYCLES" in engines:
        return "CYCLES"
    return "BLENDER_WORKBENCH"


def has_operator(idname: str) -> bool:
    try:
        op = bpy.ops
        for part in idname.split("."):
            op = getattr(op, part)
        return True
    except AttributeError:
        return False
