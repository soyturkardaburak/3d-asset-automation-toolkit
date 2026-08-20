"""Material hygiene: Principled BSDF, unique names, texture-aware dedupe, purge."""

from __future__ import annotations

import hashlib

import bpy

from assetkit.naming import material_name


def organize_materials(meshes: list, base: str, settings: dict, style: str = "unreal") -> list[str]:
    if settings.get("create_missing", True):
        for obj in meshes:
            if not obj.material_slots:
                mat = _make_principled(material_name(base, style=style))
                obj.data.materials.append(mat)
            else:
                for i, slot in enumerate(obj.material_slots):
                    if slot.material is None and obj.material_slots:
                        slot.material = _make_principled(material_name(base, slot=i, style=style))

    if settings.get("ensure_principled", True):
        for obj in meshes:
            for slot in obj.material_slots:
                if slot.material:
                    _ensure_principled(slot.material)

    if settings.get("rename", True):
        for obj in meshes:
            for i, slot in enumerate(obj.material_slots):
                if slot.material:
                    slot.material.name = material_name(base, slot=i, style=style)

    if settings.get("deduplicate", True):
        _deduplicate(meshes)

    names: list[str] = []
    for obj in meshes:
        for slot in obj.material_slots:
            if slot.material and slot.material.name not in names:
                names.append(slot.material.name)

    if settings.get("purge_unused", True):
        _purge_unused()
    return names


def _make_principled(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    output.location = (300, 0)
    bsdf.location = (0, 0)
    mat.node_tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    _set_default_pbr(bsdf, name)
    return mat


def _ensure_principled(mat) -> None:
    mat.use_nodes = True
    tree = mat.node_tree
    output = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if output is None:
        output = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
        tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    _set_default_pbr(bsdf, mat.name)


def _set_default_pbr(bsdf, name: str) -> None:
    low = name.lower()
    roughness = 0.5
    metallic = 0.0
    if any(k in low for k in ("metal", "steel", "iron", "gold")):
        metallic = 1.0
        roughness = 0.25
    elif "glass" in low:
        roughness = 0.05
        if "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 1.0
        elif "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 1.0
    elif any(k in low for k in ("wood", "plank", "crate")):
        roughness = 0.65
    elif any(k in low for k in ("rubber", "tire")):
        roughness = 0.85
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic


def _image_fingerprint(mat) -> str:
    if not mat.use_nodes:
        return mat.name
    images = []
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            images.append(node.image.filepath or node.image.name)
    if not images:
        return mat.name
    payload = "|".join(sorted(images))
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def _deduplicate(meshes: list) -> None:
    canonical: dict[str, object] = {}
    for obj in meshes:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None:
                continue
            key = _image_fingerprint(mat)
            if key in canonical:
                slot.material = canonical[key]
            else:
                canonical[key] = mat


def _purge_unused() -> None:
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
