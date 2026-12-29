import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REGISTRY_PATH = BACKEND / "registry.json"
REQUIRED_MODEL_IDS = {
    "surya-1.0",
    "wsa-enlil",
    "dbem",
    "pymsis-nrlmsise00",
    "python-sgp4",
}
REQUIRED_ENTRY_FIELDS = (
    "id",
    "stage",
    "asset_types",
    "version",
    "source",
    "input_units",
    "output_units",
    "uncertainty",
)


def load_registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text())


def test_registry_lists_all_core_models_with_unique_ids():
    registry = load_registry()
    models = registry["models"]
    assert isinstance(models, list) and models

    ids = [entry["id"] for entry in models]
    assert len(ids) == len(set(ids))
    assert REQUIRED_MODEL_IDS <= set(ids)


def test_every_registry_entry_has_provenance_and_units():
    models = load_registry()["models"]
    for entry in models:
        for field in REQUIRED_ENTRY_FIELDS:
            assert field in entry, f"{entry.get('id')} is missing {field}"
            assert entry[field], f"{entry.get('id')} has empty {field}"

        assert isinstance(entry["asset_types"], list)
        for unit_field in ("input_units", "output_units"):
            units = entry[unit_field]
            assert isinstance(units, dict) and units
            for key, unit in units.items():
                assert isinstance(key, str) and key
                assert isinstance(unit, str) and unit

        assert entry["source"].startswith("https://")

    by_id = {entry["id"]: entry for entry in models}
    assert by_id["pymsis-nrlmsise00"]["version"] == "nrlmsise00"
    assert by_id["pymsis-nrlmsise00"]["output_units"]["density_kg_m3"] == "kg/m^3"
