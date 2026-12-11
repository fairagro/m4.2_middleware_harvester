"""The committed OpenAgrar arc-export crate carries the MODS geographic subject as ``Location``."""

from __future__ import annotations

import json
from pathlib import Path

_CRATE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "arc_export"
    / "openagrar"
    / "openagrar_mods_00108436"
    / "ro-crate-metadata.json"
)


def test_openagrar_mods_00108436_crate_has_geographic_location() -> None:
    graph = json.loads(_CRATE.read_text(encoding="utf-8"))["@graph"]
    locations = [node for node in graph if node.get("name") == "Location"]
    assert len(locations) == 1
    assert locations[0].get("value") == "Deutschland"
    assert locations[0].get("valueReference") == "http://d-nb.info/gnd/4011882-4"
