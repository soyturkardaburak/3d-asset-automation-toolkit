from assetkit.catalog import write_catalog_outputs
from assetkit.config import AISettings
from assetkit.metadata import heuristic_catalog


def test_heuristic_catalog_includes_stats_and_tags():
    asset = {
        "name": "SM_Props_Crate_LOD0",
        "source": "inbox/Props/sciFi_crate.fbx",
        "stats": {
            "triangles": 1200,
            "vertices": 800,
            "dimensions_m": [1.0, 1.0, 1.0],
            "has_uvs": True,
            "texel_density": 512.0,
        },
        "materials": ["M_Crate_Metal"],
        "lods": [{}, {}, {}],
    }
    catalog = heuristic_catalog(asset)
    assert catalog["provider"] == "heuristic"
    assert catalog["category"] == "prop"
    assert "1200" in catalog["description"] or "1,200" in catalog["description"]
    assert "pbr" in catalog["tags"]
    assert "lod" in catalog["tags"]
    assert "Includes 2 generated LODs." in catalog["description"] or "generated LOD" in catalog["description"]
    assert catalog["poly_band"] == "low poly"


def test_catalog_writers(tmp_path):
    report = {
        "assets": [
            {
                "name": "Crate",
                "source": "demo://Crate",
                "asset_dir": str(tmp_path / "Crate"),
                "preview": str(tmp_path / "Crate" / "previews" / "Crate.png"),
                "exports": [str(tmp_path / "Crate" / "exports" / "Crate.glb")],
                "stats": {"triangles": 12, "vertices": 8},
                "materials": ["M_Crate"],
                "lods": [{}],
                "catalog": heuristic_catalog(
                    {
                        "name": "Crate",
                        "source": "crate.fbx",
                        "stats": {"triangles": 12, "vertices": 8, "dimensions_m": [1, 1, 1]},
                        "materials": ["M_Crate"],
                        "lods": [{}],
                    }
                ),
            }
        ]
    }
    write_catalog_outputs(tmp_path, report, AISettings())
    assert (tmp_path / "catalog.json").exists()
    assert (tmp_path / "catalog.csv").exists()
    assert (tmp_path / "Crate" / "metadata.json").exists()
    csv_text = (tmp_path / "catalog.csv").read_text(encoding="utf-8")
    assert "Crate" in csv_text
