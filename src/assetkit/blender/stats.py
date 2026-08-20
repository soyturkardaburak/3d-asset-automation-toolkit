"""Mesh statistics used by the catalog and texel-density estimate."""

from __future__ import annotations

from math import sqrt

from assetkit.blender.lods import triangle_count
from assetkit.blender.scene import dimensions_m


def collect_stats(meshes: list) -> dict:
    verts = 0
    tris = 0
    faces = 0
    has_uvs = False
    has_vcols = False
    for obj in meshes:
        mesh = obj.data
        verts += len(mesh.vertices)
        faces += len(mesh.polygons)
        tris += triangle_count(obj)
        if mesh.uv_layers:
            has_uvs = True
        if mesh.color_attributes or mesh.vertex_colors:
            has_vcols = True
    return {
        "objects": len(meshes),
        "vertices": verts,
        "faces": faces,
        "triangles": tris,
        "dimensions_m": [round(v, 4) for v in dimensions_m(meshes)],
        "has_uvs": has_uvs,
        "has_vertex_colors": has_vcols,
        "texel_density": estimate_texel_density(meshes),
    }


def estimate_texel_density(meshes: list) -> float | None:
    """Rough px/m from the first tiled image texture and UV area.

    Real texel-density tools sample islands; this is a batch-friendly estimate
    so catalog metadata can flag 512 vs 4K assets.
    """
    for obj in meshes:
        mesh = obj.data
        if not mesh.uv_layers:
            continue
        texture_res = _first_texture_res(obj)
        if not texture_res:
            continue
        uv_area = _uv_area(mesh)
        world_area = _world_surface_area(obj)
        if uv_area <= 1e-8 or world_area <= 1e-8:
            continue
        # density ≈ texture_px * sqrt(uv_area) / sqrt(world_area)
        return round(texture_res * sqrt(uv_area) / sqrt(world_area), 2)
    return None


def _first_texture_res(obj) -> int | None:
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image:
                size = node.image.size
                if size[0] > 0:
                    return int(size[0])
    return None


def _uv_area(mesh) -> float:
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        return 0.0
    total = 0.0
    uvs = uv_layer.data
    for poly in mesh.polygons:
        loops = [uvs[i].uv for i in poly.loop_indices]
        if len(loops) < 3:
            continue
        # Fan triangulation in UV space.
        origin = loops[0]
        for i in range(1, len(loops) - 1):
            a = loops[i] - origin
            b = loops[i + 1] - origin
            total += abs(a.x * b.y - a.y * b.x) * 0.5
    return total


def _world_surface_area(obj) -> float:
    mesh = obj.data
    scale = obj.matrix_world.to_scale()
    # Approximate with uniform scale of the largest axis if non-uniform.
    s = (abs(scale.x) + abs(scale.y) + abs(scale.z)) / 3.0
    area = 0.0
    for poly in mesh.polygons:
        area += poly.area
    return area * (s * s)
