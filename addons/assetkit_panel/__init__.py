bl_info = {
    "name": "Assetkit Pipeline",
    "author": "3D Asset Automation Toolkit",
    "version": (0, 1, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > Assetkit",
    "description": "Run Assetkit naming, optimize, LOD, material, preview, and export operators on the selection.",
    "category": "Pipeline",
}

from pathlib import Path
import sys

import bpy

_DEFAULT_SRC = Path(__file__).resolve().parents[2] / "src"


def _ensure_path() -> None:
    src = bpy.context.preferences.addons[__name__].preferences.src_path
    path = src or str(_DEFAULT_SRC)
    if path and path not in sys.path:
        sys.path.insert(0, path)


class ASSETKIT_AddonPrefs(bpy.types.AddonPreferences):
    bl_idname = __name__
    src_path: bpy.props.StringProperty(
        name="assetkit src folder",
        subtype="DIR_PATH",
        default=str(_DEFAULT_SRC),
        description="Folder that contains the assetkit Python package (usually <repo>/src)",
    )

    def draw(self, context):
        self.layout.prop(self, "src_path")


class ASSETKIT_OT_optimize(bpy.types.Operator):
    bl_idname = "assetkit.optimize"
    bl_label = "Optimize Meshes"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        _ensure_path()
        from assetkit.blender.optimizer import optimize_meshes

        meshes = [o for o in context.selected_objects if o.type == "MESH"]
        if not meshes:
            self.report({"ERROR"}, "Select at least one mesh")
            return {"CANCELLED"}
        optimize_meshes(
            meshes,
            {
                "apply_transforms": True,
                "origin": "bottom_center",
                "move_to_world_origin": True,
                "merge_distance": 0.0001,
                "remove_loose": True,
                "dissolve_degenerate": True,
                "recalc_normals": True,
                "shade_smooth": True,
                "auto_smooth_angle": 30.0,
                "triangulate": False,
            },
        )
        return {"FINISHED"}


class ASSETKIT_OT_lods(bpy.types.Operator):
    bl_idname = "assetkit.generate_lods"
    bl_label = "Generate LODs"
    bl_options = {"REGISTER", "UNDO"}

    ratios: bpy.props.StringProperty(name="Ratios", default="0.5,0.25,0.125")

    def execute(self, context):
        _ensure_path()
        from assetkit.blender.lods import generate_lods

        meshes = [o for o in context.selected_objects if o.type == "MESH"]
        if not meshes:
            self.report({"ERROR"}, "Select at least one mesh")
            return {"CANCELLED"}
        ratios = [float(p.strip()) for p in self.ratios.split(",") if p.strip()]
        generate_lods(
            meshes,
            meshes[0].name,
            {"ratios": ratios, "method": "decimate", "min_tris": 64, "collection": True},
            style="unreal",
        )
        return {"FINISHED"}


class ASSETKIT_OT_export(bpy.types.Operator):
    bl_idname = "assetkit.export_selected"
    bl_label = "Export Selected FBX + GLB"
    bl_options = {"REGISTER"}

    directory: bpy.props.StringProperty(subtype="DIR_PATH")
    engine: bpy.props.EnumProperty(
        items=[
            ("unreal", "Unreal", "Z-up game, FBX in centimeters"),
            ("unity", "Unity", "Y-up, meters"),
            ("generic", "Generic", "Meters, Y-up"),
        ],
        default="unreal",
    )

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        _ensure_path()
        from assetkit.blender.exporter import export_lod_set
        from assetkit.blender.lods import lod_objects_by_level

        meshes = [o for o in context.selected_objects if o.type == "MESH"]
        if not meshes:
            self.report({"ERROR"}, "Select at least one mesh")
            return {"CANCELLED"}
        dest = Path(self.directory)
        written = export_lod_set(
            lod_objects_by_level(meshes),
            dest,
            meshes[0].name,
            {"formats": ["fbx", "glb"], "lod_mode": "separate", "embed_textures": True, "apply_modifiers": True},
            engine=self.engine,
        )
        self.report({"INFO"}, f"Wrote {len(written)} file(s)")
        return {"FINISHED"}


class ASSETKIT_PT_panel(bpy.types.Panel):
    bl_label = "Assetkit"
    bl_idname = "ASSETKIT_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Assetkit"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Selection pipeline")
        layout.operator("assetkit.optimize")
        layout.operator("assetkit.generate_lods")
        layout.operator("assetkit.export_selected")
        layout.separator()
        layout.label(text="Batch from disk:")
        layout.label(text="assetkit process -i ./inbox", icon="CONSOLE")


classes = (
    ASSETKIT_AddonPrefs,
    ASSETKIT_OT_optimize,
    ASSETKIT_OT_lods,
    ASSETKIT_OT_export,
    ASSETKIT_PT_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
