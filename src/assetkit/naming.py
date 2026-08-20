"""Engine-aware 3D asset naming.

Unreal static meshes typically use SM_ prefixes and _LOD# suffixes.
Unity often uses PascalCase with the same LOD suffix.
Generic pipelines prefer snake_case.
"""

from __future__ import annotations

import re
from pathlib import Path

_UNSAFE = re.compile(r"[^A-Za-z0-9]+")
_CAMEL_SPLIT = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def sanitize_token(value: str) -> str:
    cleaned = _UNSAFE.sub("_", value).strip("_")
    return cleaned or "Asset"


def split_tokens(value: str) -> list[str]:
    value = Path(value).stem
    value = value.replace("-", "_").replace(".", "_")
    pieces: list[str] = []
    for part in value.split("_"):
        if not part:
            continue
        pieces.extend(t for t in _CAMEL_SPLIT.split(part) if t)
    tokens = [sanitize_token(p) for p in pieces if sanitize_token(p)]
    return tokens or ["Asset"]


def pascal_case(tokens: list[str]) -> str:
    return "".join(t[:1].upper() + t[1:] for t in tokens if t)


def snake_case(tokens: list[str]) -> str:
    return "_".join(t.lower() for t in tokens if t)


def title_tokens(tokens: list[str]) -> str:
    return "_".join(t[:1].upper() + t[1:] for t in tokens if t)


def infer_category(source_path: str | Path, input_root: str | Path | None = None) -> str:
    path = Path(source_path)
    if input_root:
        try:
            relative = path.parent.resolve().relative_to(Path(input_root).resolve())
            parts = [p for p in relative.parts if p not in (".",)]
            if parts:
                return sanitize_token(parts[0])
        except ValueError:
            pass
    if path.parent.name and path.parent.name not in (".", "", "inbox"):
        return sanitize_token(path.parent.name)
    return ""


def asset_base_name(
    source_path: str | Path,
    *,
    style: str = "unreal",
    prefix: str = "",
    suffix: str = "",
    category: str = "",
    folder_as_category: bool = True,
    input_root: str | Path | None = None,
    lowercase_generic: bool = True,
) -> str:
    tokens = split_tokens(Path(source_path).name)
    # Drop existing mesh/lod prefixes so we can re-apply a single convention.
    skip = {"sm", "sk", "st", "m", "t", "lod", "lod0", "lod1", "lod2", "lod3"}
    tokens = [t for t in tokens if t.lower() not in skip and not re.fullmatch(r"[Ll][Oo][Dd]\d+", t)]
    if not tokens:
        tokens = ["Asset"]

    if folder_as_category and not category:
        category = infer_category(source_path, input_root)
    if category and category.lower() not in {t.lower() for t in tokens}:
        tokens = [category, *tokens]

    style = (style or "unreal").lower()
    if style == "unity":
        name = pascal_case(tokens)
    elif style == "generic":
        name = snake_case(tokens) if lowercase_generic else title_tokens(tokens)
    elif category:
        rest = [t for t in tokens if t.lower() != category.lower()]
        name = f"{sanitize_token(category)}_{pascal_case(rest)}" if rest else pascal_case(tokens)
    else:
        name = pascal_case(tokens)

    if prefix:
        name = f"{sanitize_token(prefix)}_{name}"
    if suffix:
        name = f"{name}_{sanitize_token(suffix)}"
    return name


def mesh_name(base: str, lod: int = 0, style: str = "unreal") -> str:
    style = (style or "unreal").lower()
    if style == "unreal":
        core = base if base.upper().startswith("SM_") else f"SM_{base}"
        return f"{core}_LOD{lod}"
    if style == "generic":
        return f"{base}_lod{lod}"
    return f"{base}_LOD{lod}"


def material_name(base: str, slot: int = 0, style: str = "unreal") -> str:
    style = (style or "unreal").lower()
    stem = re.sub(r"^SM_", "", base)
    stem = re.sub(r"_LOD\d+$", "", stem, flags=re.I)
    if style == "unreal":
        name = f"M_{stem}"
    elif style == "generic":
        name = f"mat_{stem.lower()}"
    else:
        name = f"{stem}_Mat"
    if slot:
        name = f"{name}_{slot:02d}"
    return name


def collection_name(base: str) -> str:
    return f"COL_{base}"
