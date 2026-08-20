"""Fresh scene per asset so batch runs do not leak datablocks."""

from __future__ import annotations

from typing import Iterable

import bpy
from mathutils import Vector


def clear_scene() -> None:
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    collections = [
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.armatures,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.curves,
        bpy.data.node_groups,
    ]
    for coll in collections:
        for block in list(coll):
            try:
                coll.remove(block)
            except Exception:
                pass

    for collection in list(bpy.data.collections):
        if collection.name != "Scene Collection":
            try:
                bpy.data.collections.remove(collection)
            except Exception:
                pass

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"


def selected_meshes() -> list:
    return [o for o in bpy.context.selected_objects if o.type == "MESH"]


def all_meshes() -> list:
    return [o for o in bpy.data.objects if o.type == "MESH"]


def select_only(objects: Iterable) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    view = bpy.context.view_layer
    for obj in objects:
        obj.select_set(True)
        view.objects.active = obj


def ensure_object_mode() -> None:
    obj = bpy.context.object
    if obj is not None and obj.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def bounding_box_world(objects: Iterable) -> tuple[Vector, Vector]:
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    count = 0
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, world.x)
            mins.y = min(mins.y, world.y)
            mins.z = min(mins.z, world.z)
            maxs.x = max(maxs.x, world.x)
            maxs.y = max(maxs.y, world.y)
            maxs.z = max(maxs.z, world.z)
            count += 1
    if count == 0:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return mins, maxs


def dimensions_m(objects: Iterable) -> list[float]:
    mins, maxs = bounding_box_world(objects)
    size = maxs - mins
    return [abs(size.x), abs(size.y), abs(size.z)]


def center_and_radius(objects: Iterable) -> tuple[Vector, float]:
    mins, maxs = bounding_box_world(objects)
    center = (mins + maxs) * 0.5
    radius = (maxs - mins).length * 0.5
    return center, max(radius, 0.01)


def create_collection(name: str):
    existing = bpy.data.collections.get(name)
    if existing:
        return existing
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def link_exclusive(obj, collection) -> None:
    for coll in list(obj.users_collection):
        coll.objects.unlink(obj)
    collection.objects.link(obj)
