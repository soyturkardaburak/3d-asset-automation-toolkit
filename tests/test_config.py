from pathlib import Path

from assetkit.config import PipelineConfig, dump_config, load_config


def test_default_config_loads_from_repo_yaml():
    cfg = load_config()
    assert cfg.engine_preset in {"unreal", "unity", "generic"}
    assert "fbx" in cfg.export.formats
    assert cfg.lods.ratios[0] == 0.5
    assert cfg.steps.import_ is True
    assert cfg.import_.asset_mode in {"hierarchy", "join"}


def test_yaml_import_key_maps_to_import_field(tmp_path: Path):
    yaml_path = tmp_path / "pipe.yaml"
    yaml_path.write_text(
        """
engine_preset: unity
steps:
  import: false
  lods: false
import:
  asset_mode: join
export:
  formats: [glb]
  fbx_scale: 1.0
""",
        encoding="utf-8",
    )
    cfg = load_config(yaml_path)
    assert cfg.engine_preset == "unity"
    assert cfg.steps.import_ is False
    assert cfg.steps.lods is False
    assert cfg.import_.asset_mode == "join"
    assert cfg.export.formats == ["glb"]
    assert cfg.export.fbx_scale == 1.0


def test_job_dict_uses_import_not_import_underscore():
    job = PipelineConfig().to_job_dict()
    assert "import" in job
    assert "import_" not in job
    assert "import" in job["steps"]
    assert "import_" not in job["steps"]
    dumped = dump_config(PipelineConfig())
    assert dumped.startswith("input_dir:")
