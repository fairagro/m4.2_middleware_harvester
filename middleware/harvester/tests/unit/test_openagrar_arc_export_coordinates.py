"""The committed OpenAgrar arc-export crate carries the MODS cartographic coordinates as ``Coordinates``."""

from __future__ import annotations

import json
from pathlib import Path

_CRATE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "arc_export"
    / "openagrar"
    / "openagrar_mods_00091410"
    / "ro-crate-metadata.json"
)


def test_openagrar_mods_00091410_crate_has_coordinates_and_no_location() -> None:
    graph = json.loads(_CRATE.read_text(encoding="utf-8"))["@graph"]
    coordinates = [node for node in graph if node.get("name") == "Coordinates"]
    assert len(coordinates) == 1
    assert coordinates[0].get("value") == "10.6445614102995 54.29067207419652"
    assert not [node for node in graph if node.get("name") == "Location"]
