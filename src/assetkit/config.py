from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any, get_type_hints

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_ROOT.parents[1]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "default.yaml"


@dataclass
class StepSettings:
    import_: bool = True
    optimize: bool = True
    materials: bool = True
    rename: bool = True
    lods: bool = True
    preview: bool = True
    export: bool = True


@dataclass
class ImportSettings:
    asset_mode: str = "hierarchy"
    extensions: list[str] = field(
        default_factory=lambda: [
            ".fbx",
            ".obj",
            ".gltf",
            ".glb",
            ".stl",
            ".ply",
            ".dae",
            ".abc",
            ".usd",
            ".usda",
            ".usdc",
            ".blend",
        ]
    )


@dataclass
class NamingSettings:
    style: str = "unreal"
    prefix: str = ""
    suffix: str = ""
    folder_as_category: bool = True
    lowercase_generic: bool = True


@dataclass
class OptimizeSettings:
    apply_transforms: bool = True
    origin: str = "bottom_center"
    move_to_world_origin: bool = True
    merge_distance: float = 0.0001
    remove_loose: bool = True
    dissolve_degenerate: bool = True
    recalc_normals: bool = True
    shade_smooth: bool = True
    auto_smooth_angle: float = 30.0
    triangulate: bool = False


@dataclass
class LodSettings:
    ratios: list[float] = field(default_factory=lambda: [0.5, 0.25, 0.125])
    method: str = "decimate"
    min_tris: int = 64
    collection: bool = True


@dataclass
class MaterialSettings:
    organize: bool = True
    rename: bool = True
    ensure_principled: bool = True
    create_missing: bool = True
    purge_unused: bool = True
    deduplicate: bool = True


@dataclass
class PreviewSettings:
    resolution: int = 512
    samples: int = 16
    transparent: bool = True
    engine: str = "eevee"
    camera: str = "three_quarter"
    turntable_frames: int = 8


@dataclass
class ExportSettings:
    formats: list[str] = field(default_factory=lambda: ["fbx", "glb"])
    lod_mode: str = "separate"
    embed_textures: bool = True
    apply_modifiers: bool = True
    write_blend: bool = False
    # None = engine preset (Unreal 100 / Unity 1). Override if Unreal import scale is wrong.
    fbx_scale: float | None = None


@dataclass
class AISettings:
    enabled: bool = True
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    use_preview_vision: bool = True
    write_sidecars: bool = True
    write_csv: bool = True


@dataclass
class PipelineConfig:
    input_dir: str = "./inbox"
    output_dir: str = "./output"
    recursive: bool = True
    engine_preset: str = "unreal"
    steps: StepSettings = field(default_factory=StepSettings)
    import_: ImportSettings = field(default_factory=ImportSettings)
    naming: NamingSettings = field(default_factory=NamingSettings)
    optimize: OptimizeSettings = field(default_factory=OptimizeSettings)
    lods: LodSettings = field(default_factory=LodSettings)
    materials: MaterialSettings = field(default_factory=MaterialSettings)
    preview: PreviewSettings = field(default_factory=PreviewSettings)
    export: ExportSettings = field(default_factory=ExportSettings)
    ai: AISettings = field(default_factory=AISettings)

    def to_job_dict(self) -> dict[str, Any]:
        """JSON-serializable job payload for Blender (no PyYAML inside Blender)."""
        data = _to_plain(self)
        data["import"] = data.pop("import_")
        data["steps"]["import"] = data["steps"].pop("import_")
        return data


_FIELD_ALIASES = {
    "import": "import_",
}


def _to_plain(obj: Any) -> Any:
    if is_dataclass(obj):
        result = {}
        for f in fields(obj):
            result[f.name] = _to_plain(getattr(obj, f.name))
        return result
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_plain(v) for v in obj]
    return obj


def _merge(dc_type: type, data: dict[str, Any] | None) -> Any:
    if not data:
        return dc_type()
    hints = get_type_hints(dc_type)
    kwargs: dict[str, Any] = {}
    valid = {f.name for f in fields(dc_type)}
    for key, value in data.items():
        field_name = _FIELD_ALIASES.get(key, key)
        if field_name not in valid:
            continue
        f_type = hints.get(field_name)
        if f_type is not None and is_dataclass(f_type) and isinstance(value, dict):
            kwargs[field_name] = _merge(f_type, value)
        else:
            kwargs[field_name] = value
    return dc_type(**kwargs)


def load_config(path: str | Path | None = None) -> PipelineConfig:
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        if path:
            raise FileNotFoundError(f"Config not found: {cfg_path}")
        return PipelineConfig()
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"Config must be a mapping: {cfg_path}")
    return _merge(PipelineConfig, raw)


def dump_config(config: PipelineConfig) -> str:
    data = _to_plain(config)
    data["import"] = data.pop("import_")
    data["steps"]["import"] = data["steps"].pop("import_")
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
