"""Production mesh cleanup: scale, origin, weld, normals."""

from __future__ import annotations

import bmesh
import bpy
from mathutils import Vector

from assetkit.blender.scene import bounding_box_world, ensure_object_mode, select_only


def optimize_meshes(meshes: list, settings: dict) -> None:
    if not meshes:
        return
    ensure_object_mode()
    if settings.get("apply_transforms", True):
        select_only(meshes)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    for obj in meshes:
        _optimize_mesh_data(obj, settings)
        _set_origin(obj, settings.get("origin", "bottom_center"))
        if settings.get("shade_smooth", True):
            _shade_smooth(obj, float(settings.get("auto_smooth_angle", 30.0)))

    if settings.get("move_to_world_origin", True):
        _move_group_to_origin(meshes)


def _optimize_mesh_data(obj, settings: dict) -> None:
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    merge = float(settings.get("merge_distance", 0.0001))
    if merge > 0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)

    if settings.get("dissolve_degenerate", True):
        bmesh.ops.dissolve_degenerate(bm, dist=max(merge, 1e-6))

    if settings.get("remove_loose", True):
        loose_verts = [v for v in bm.verts if not v.link_faces]
        if loose_verts:
            bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
        loose_edges = [e for e in bm.edges if not e.link_faces]
        if loose_edges:
            bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")

    if settings.get("recalc_normals", True):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if settings.get("triangulate", False):
        bmesh.ops.triangulate(bm, faces=bm.faces[:])

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _set_origin(obj, mode: str) -> None:
    if mode == "world":
        return
    select_only([obj])
    if mode == "geometry":
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        return
    # bottom_center: origin on the ground under the bounds center (game placement).
    mins, maxs = bounding_box_world([obj])
    bottom = Vector(((mins.x + maxs.x) * 0.5, (mins.y + maxs.y) * 0.5, mins.z))
    cursor = bpy.context.scene.cursor
    previous = cursor.location.copy()
    cursor.location = bottom
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    cursor.location = previous


def _move_group_to_origin(meshes: list) -> None:
    mins, _maxs = bounding_box_world(meshes)
    offset = Vector((-(mins.x + (_maxs.x - mins.x) * 0.5), -(mins.y + (_maxs.y - mins.y) * 0.5), -mins.z))
    roots = []
    for obj in meshes:
        root = obj
        while root.parent:
            root = root.parent
        if root not in roots:
            roots.append(root)
    targets = roots or meshes
    for obj in targets:
        obj.location += offset


def _shade_smooth(obj, angle_deg: float) -> None:
    select_only([obj])
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = angle_deg * 3.14159265 / 180.0
    elif hasattr(obj, "modifiers"):
        # Blender 4.1+ moved auto-smooth to a modifier.
        existing = [m for m in obj.modifiers if m.type == "NODES" and "Smooth" in m.name]
        if not existing:
            try:
                bpy.ops.object.shade_smooth_by_angle(angle=angle_deg * 3.14159265 / 180.0)
            except Exception:
                bpy.ops.object.shade_smooth()
    mesh.update()
