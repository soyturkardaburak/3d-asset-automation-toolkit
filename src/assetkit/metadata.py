"""Asset catalog descriptions and tags.

Uses OpenAI when OPENAI_API_KEY is set; otherwise builds production-style
heuristic copy from mesh stats, material names, and file tokens.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from assetkit.config import AISettings
from assetkit.naming import split_tokens

STYLE_TAGS = {
    "sci": "sci-fi",
    "scifi": "sci-fi",
    "cyber": "cyberpunk",
    "mediev": "medieval",
    "styliz": "stylized",
    "real": "realistic",
    "pbr": "pbr",
    "lowpoly": "lowpoly",
    "low_poly": "lowpoly",
    "modular": "modular",
    "kitbash": "kitbash",
    "hero": "hero-asset",
    "trim": "trim-sheet",
}

CATEGORY_HINTS = {
    "prop": "prop",
    "crate": "prop",
    "barrel": "prop",
    "chair": "furniture",
    "table": "furniture",
    "door": "architecture",
    "wall": "architecture",
    "floor": "architecture",
    "weapon": "weapon",
    "sword": "weapon",
    "gun": "weapon",
    "rifle": "weapon",
    "character": "character",
    "hero": "character",
    "tree": "foliage",
    "plant": "foliage",
    "rock": "environment",
    "stone": "environment",
    "vehicle": "vehicle",
    "car": "vehicle",
}


def enrich_report(report: dict[str, Any], settings: AISettings) -> dict[str, Any]:
    assets = report.get("assets") or []
    for asset in assets:
        try:
            asset["catalog"] = describe_asset(asset, settings)
        except Exception as exc:  # pragma: no cover - network / API failures
            asset["catalog"] = heuristic_catalog(asset)
            asset["catalog"]["warning"] = str(exc)
    report["catalog_provider"] = _provider(settings)
    return report


def describe_asset(asset: dict[str, Any], settings: AISettings) -> dict[str, Any]:
    if not settings.enabled:
        return heuristic_catalog(asset)
    provider = _provider(settings)
    if provider == "openai":
        result = openai_catalog(asset, settings)
        if result:
            return result
    return heuristic_catalog(asset)


def _provider(settings: AISettings) -> str:
    if settings.provider == "openai" and os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return "heuristic"


def heuristic_catalog(asset: dict[str, Any]) -> dict[str, Any]:
    name = str(asset.get("name") or "Asset")
    stats = asset.get("stats") or {}
    materials = asset.get("materials") or []
    source = str(asset.get("source") or name)
    tokens = [t.lower() for t in split_tokens(Path(source).stem)] + [t.lower() for t in split_tokens(name)]

    tris = int(stats.get("triangles") or 0)
    verts = int(stats.get("vertices") or 0)
    dims = stats.get("dimensions_m") or [0, 0, 0]
    lods = asset.get("lods") or []
    has_uv = bool(stats.get("has_uvs"))
    density = stats.get("texel_density")

    poly_band = _poly_band(tris)
    category = _category(tokens)
    tags = _tags(tokens, materials, poly_band, has_uv, lods)

    size = " x ".join(f"{float(v):.2f}m" for v in dims[:3]) if dims else "unknown size"
    mat_names = ", ".join(materials[:4]) if materials else "a default material"
    extra_lods = max(0, len(lods) - 1)
    lod_note = f" Includes {extra_lods} generated LOD{'s' if extra_lods != 1 else ''}." if extra_lods else ""
    uv_note = " UVs are present." if has_uv else " UVs were not detected - consider unwrapping before game export."
    density_note = ""
    if isinstance(density, (int, float)) and density > 0:
        density_note = f" Approximate texel density is {density:.0f} px/m."

    description = (
        f"{name} is a game-ready {category} ({poly_band}) with {tris:,} triangles "
        f"and {verts:,} vertices. World-space bounds are {size}. "
        f"Materials: {mat_names}.{lod_note}{uv_note}{density_note}"
    )
    return {
        "provider": "heuristic",
        "title": name,
        "category": category,
        "description": description.strip(),
        "tags": tags,
        "poly_band": poly_band,
        "suggested_usage": _usage(category, poly_band),
    }


def openai_catalog(asset: dict[str, Any], settings: AISettings) -> dict[str, Any] | None:
    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI()
    heuristic = heuristic_catalog(asset)
    preview = asset.get("preview")
    user_text = (
        "Catalog this 3D game asset for a production DAM.\n"
        f"JSON stats:\n{json.dumps({k: asset.get(k) for k in ('name', 'source', 'stats', 'materials', 'lods')}, indent=2)}\n"
        "Return JSON with keys: title, category, description, tags (array of 8-12 lowercase tags), "
        "poly_band, suggested_usage. Description must be 1-2 factual sentences."
    )

    content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
    if settings.use_preview_vision and preview and Path(str(preview)).exists():
        import base64

        raw = Path(preview).read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        mime = "image/png" if str(preview).lower().endswith(".png") else "image/jpeg"
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64}"},
            }
        )

    response = client.chat.completions.create(
        model=settings.model,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a senior 3D technical artist writing DAM metadata. "
                    "Be specific, avoid marketing fluff, and never invent triangle counts."
                ),
            },
            {"role": "user", "content": content},
        ],
        temperature=0.2,
    )
    text = response.choices[0].message.content or ""
    data = json.loads(text)
    data["provider"] = "openai"
    data.setdefault("tags", heuristic["tags"])
    data.setdefault("category", heuristic["category"])
    data.setdefault("poly_band", heuristic["poly_band"])
    if isinstance(data.get("tags"), list):
        data["tags"] = sorted({str(t).lower().replace(" ", "-") for t in data["tags"]})
    return data


def _poly_band(tris: int) -> str:
    if tris <= 0:
        return "unknown"
    if tris < 500:
        return "hero-icon / hero-mobile"
    if tris < 2000:
        return "low poly"
    if tris < 8000:
        return "mid poly"
    if tris < 30000:
        return "hero / cinematic mid"
    return "high poly"


def _category(tokens: list[str]) -> str:
    joined = " ".join(tokens)
    for key, label in CATEGORY_HINTS.items():
        if key in joined:
            return label
    return "prop"


def _tags(
    tokens: list[str],
    materials: list[str],
    poly_band: str,
    has_uv: bool,
    lods: list,
) -> list[str]:
    tags = {"3d", "game-ready", "pbr", poly_band.replace(" / ", "-").replace(" ", "-")}
    for token in tokens:
        low = token.lower()
        if len(low) >= 3:
            tags.add(low)
        for key, label in STYLE_TAGS.items():
            if key in low:
                tags.add(label)
        for key, label in CATEGORY_HINTS.items():
            if key in low:
                tags.add(label)
    for mat in materials:
        for token in split_tokens(mat):
            if len(token) > 2:
                tags.add(token.lower())
    if has_uv:
        tags.add("uv-mapped")
    if len(lods) > 1:
        tags.add("lod")
        tags.add("nanite-or-lod")
    skip = {"sm", "sk", "lod0", "lod1", "lod2", "lod3", "asset", "mesh"}
    cleaned = sorted(t for t in tags if t not in skip and re.fullmatch(r"[a-z0-9\-]+", t))
    return cleaned[:16]


def _usage(category: str, poly_band: str) -> str:
    if category == "character":
        return "Third-person or cinematic character; verify skin weights before engine import."
    if "low" in poly_band:
        return "Mobile or background prop; instance freely."
    if category == "architecture":
        return "Modular environment piece; snap on 100cm (Unreal) or 1m (Unity) grid."
    return "Placeable world prop. Use LOD0 at camera near, lower LODs for distance."
