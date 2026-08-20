"""Studio preview renders for DAM thumbnails and AI vision tagging."""

from __future__ import annotations

from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

from assetkit.blender.compat import eevee_engine
from assetkit.blender.scene import center_and_radius


def render_previews(meshes: list, dest_dir: Path, name: str, settings: dict) -> list[str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    camera_mode = (settings.get("camera") or "three_quarter").lower()
    if camera_mode == "turntable":
        frames = max(1, int(settings.get("turntable_frames") or 8))
        for i in range(frames):
            angle = i * (360.0 / frames)
            path = dest_dir / f"{name}_turn_{i:02d}.png"
            _render_once(meshes, path, settings, yaw_deg=angle)
            paths.append(str(path))
    elif camera_mode == "front":
        path = dest_dir / f"{name}.png"
        _render_once(meshes, path, settings, yaw_deg=0.0, pitch_deg=5.0)
        paths.append(str(path))
    else:
        path = dest_dir / f"{name}.png"
        _render_once(meshes, path, settings, yaw_deg=35.0, pitch_deg=20.0)
        paths.append(str(path))
    return paths


def _render_once(meshes: list, path: Path, settings: dict, yaw_deg: float = 35.0, pitch_deg: float = 20.0) -> None:
    scene = bpy.context.scene
    _configure_render(scene, settings)
    _clear_lights_and_cameras()
    _build_studio()
    camera = _build_camera(meshes, yaw_deg, pitch_deg)
    scene.camera = camera

    for obj in bpy.data.objects:
        if obj.type == "MESH":
            hide = obj not in meshes and _lod_hidden(obj, meshes)
            obj.hide_render = hide

    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def _lod_hidden(obj, keep: list) -> bool:
    keep_names = {o.name for o in keep}
    if obj.name in keep_names:
        return False
    # Hide generated LOD copies during hero preview.
    upper = obj.name.upper()
    return "_LOD" in upper and not upper.endswith("_LOD0")


def _configure_render(scene, settings: dict) -> None:
    res = int(settings.get("resolution") or 512)
    engine = (settings.get("engine") or "eevee").lower()
    scene.render.engine = "CYCLES" if engine == "cycles" else eevee_engine()
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = bool(settings.get("transparent", True))
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
    samples = int(settings.get("samples") or 16)
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    else:
        eevee = getattr(scene, "eevee", None)
        if eevee is not None:
            if hasattr(eevee, "taa_render_samples"):
                eevee.taa_render_samples = samples
            if hasattr(eevee, "use_gtao"):
                eevee.use_gtao = True


def _clear_lights_and_cameras() -> None:
    for obj in list(bpy.data.objects):
        if obj.type in {"LIGHT", "CAMERA"}:
            bpy.data.objects.remove(obj, do_unlink=True)


def _build_studio() -> None:
    world = bpy.data.worlds.new("AssetkitStudio")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.05, 1.0)
        bg.inputs[1].default_value = 1.0
    bpy.context.scene.world = world

    def add_area(name: str, location, energy: float, size: float, rot):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.active_object
        light.name = name
        light.data.energy = energy
        light.data.size = size
        light.rotation_euler = rot
        return light

    add_area("Key", (2.2, -1.8, 2.4), 450.0, 1.4, (radians(-35), radians(15), radians(35)))
    add_area("Fill", (-2.4, -1.2, 1.4), 140.0, 2.0, (radians(-20), radians(-10), radians(-40)))
    add_area("Rim", (0.2, 2.4, 1.8), 220.0, 1.0, (radians(-160), radians(0), radians(0)))


def _build_camera(meshes: list, yaw_deg: float, pitch_deg: float):
    center, radius = center_and_radius(meshes)
    distance = radius * 3.2
    yaw = radians(yaw_deg)
    pitch = radians(pitch_deg)
    offset = Vector(
        (
            distance * cos(pitch) * sin(yaw),
            -distance * cos(pitch) * cos(yaw),
            distance * sin(pitch),
        )
    )
    location = center + offset
    bpy.ops.object.camera_add(location=location)
    cam = bpy.context.active_object
    cam.name = "AssetkitCamera"
    cam.data.lens = 50
    direction = center - location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam
