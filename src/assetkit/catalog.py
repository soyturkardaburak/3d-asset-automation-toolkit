"""Write catalog sidecars and a CSV index next to pipeline exports."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from assetkit.config import AISettings


def write_catalog_outputs(output_dir: Path, report: dict[str, Any], settings: AISettings) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = output_dir / "catalog.json"
    rows = []
    for asset in report.get("assets") or []:
        entry = {
            "name": asset.get("name"),
            "source": asset.get("source"),
            "preview": asset.get("preview"),
            "exports": asset.get("exports") or [],
            "stats": asset.get("stats") or {},
            "materials": asset.get("materials") or [],
            "lods": asset.get("lods") or [],
            "catalog": asset.get("catalog") or {},
        }
        rows.append(entry)
        if settings.write_sidecars:
            sidecar_dir = Path(asset.get("asset_dir") or output_dir / str(asset.get("name") or "asset"))
            sidecar_dir.mkdir(parents=True, exist_ok=True)
            (sidecar_dir / "metadata.json").write_text(
                json.dumps(entry, indent=2), encoding="utf-8"
            )

    catalog_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    if settings.write_csv:
        csv_path = output_dir / "catalog.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "name",
                    "category",
                    "triangles",
                    "vertices",
                    "lods",
                    "materials",
                    "tags",
                    "description",
                    "preview",
                    "exports",
                ]
            )
            for row in rows:
                catalog = row.get("catalog") or {}
                stats = row.get("stats") or {}
                writer.writerow(
                    [
                        row.get("name"),
                        catalog.get("category"),
                        stats.get("triangles"),
                        stats.get("vertices"),
                        len(row.get("lods") or []),
                        ";".join(row.get("materials") or []),
                        ";".join(catalog.get("tags") or []),
                        catalog.get("description"),
                        row.get("preview"),
                        ";".join(row.get("exports") or []),
                    ]
                )
