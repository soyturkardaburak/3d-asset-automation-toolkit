from assetkit.naming import (
    asset_base_name,
    infer_category,
    material_name,
    mesh_name,
    pascal_case,
    sanitize_token,
    snake_case,
    split_tokens,
)


def test_sanitize_token_strips_unsafe_characters():
    assert sanitize_token("Cool Crate!") == "Cool_Crate"
    assert sanitize_token("@@@") == "Asset"


def test_split_tokens_handles_camel_and_separators():
    assert split_tokens("sciFi-crate_01.fbx") == ["sci", "Fi", "crate", "01"]


def test_unreal_static_mesh_and_material_names():
    base = asset_base_name("inbox/Props/woodenCrate.fbx", style="unreal", input_root="inbox")
    assert base == "Props_WoodenCrate"
    assert mesh_name(base, lod=0, style="unreal") == "SM_Props_WoodenCrate_LOD0"
    assert mesh_name(base, lod=2, style="unreal") == "SM_Props_WoodenCrate_LOD2"
    assert material_name(base, style="unreal") == "M_Props_WoodenCrate"
    assert material_name(base, slot=1, style="unreal") == "M_Props_WoodenCrate_01"


def test_unity_pascal_case():
    base = asset_base_name("WoodenCrate.fbx", style="unity", folder_as_category=False)
    assert base == "WoodenCrate"
    assert mesh_name(base, lod=1, style="unity") == "WoodenCrate_LOD1"


def test_generic_snake_case():
    base = asset_base_name("WoodenCrate.fbx", style="generic", folder_as_category=False)
    assert base == "wooden_crate"
    assert mesh_name(base, style="generic") == "wooden_crate_lod0"


def test_existing_sm_and_lod_prefixes_are_stripped():
    base = asset_base_name("SM_Crate_LOD0.fbx", style="unreal", folder_as_category=False)
    assert base == "Crate"
    assert not base.upper().startswith("SM_SM_")


def test_category_from_folder():
    assert infer_category("inbox/Weapons/rifle.fbx", "inbox") == "Weapons"


def test_case_helpers():
    tokens = ["sci", "fi", "door"]
    assert pascal_case(tokens) == "SciFiDoor"
    assert snake_case(tokens) == "sci_fi_door"
