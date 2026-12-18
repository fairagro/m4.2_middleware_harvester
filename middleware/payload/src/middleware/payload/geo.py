"""Geographic helpers shared by payload mappers."""

from __future__ import annotations

import re
from collections.abc import Iterable

_CRS84 = "http://www.opengis.net/def/crs/OGC/1.3/CRS84"
_CRS_PREFIX = re.compile(r"\s*<([^>]*)>")
_MIN_ORDINATES = 2  # x y
_MAX_ORDINATES = 4  # x y [z] [m]
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def bounding_box(
    west: float | str | None,
    south: float | str | None,
    east: float | str | None,
    north: float | str | None,
) -> str | None:
    """Return a ``Bounding Box`` ParameterValue ``south west north east``, or ``None``.

    Study ParameterValue ``Bounding Box`` uses this axis order so catalog consumers need not
    guess source encodings (INSPIRE west/south/east/north, PhenoRoam W/E/S/N, …). The string is
    compatible with schema.org ``GeoShape.box``; that compatibility is documentation, not a
    Schema.org-specific API. All four sides must parse as floats; otherwise omit the box.
    """
    try:
        w = float(west) if west is not None and str(west).strip() != "" else None
        s = float(south) if south is not None and str(south).strip() != "" else None
        e = float(east) if east is not None and str(east).strip() != "" else None
        n = float(north) if north is not None and str(north).strip() != "" else None
    except (TypeError, ValueError):
        return None
    if w is None or s is None or e is None or n is None:
        return None
    return f"{s} {w} {n} {e}"


class WktError(ValueError):
    """A WKT geometry that cannot be read as plain ``lon lat`` coordinate lists."""


def _wkt_pairs(wkt: str) -> list[tuple[float, float]]:
    """``lon lat`` pairs of one WKT geometry; ``EMPTY`` has none; anything malformed raises ``WktError``."""
    crs = _CRS_PREFIX.match(wkt)
    if crs:
        if crs.group(1) != _CRS84:
            raise WktError(f"unsupported CRS <{crs.group(1)}>; only CRS84 (lon lat) is read")
        wkt = wkt[crs.end() :]
    body = re.sub(r"\b[A-Za-z]+\b", " ", wkt)
    depth = 0
    for char in body:
        depth += (char == "(") - (char == ")")
        if depth < 0:
            break
    if depth != 0:
        raise WktError(f"unbalanced parentheses in {wkt!r}")
    pairs: list[tuple[float, float]] = []
    for chunk in re.split(r"[,()]", body):
        tokens = chunk.split()
        if not tokens:
            continue
        if not _MIN_ORDINATES <= len(tokens) <= _MAX_ORDINATES or not all(_NUMBER.fullmatch(token) for token in tokens):
            raise WktError(f"unreadable coordinates {chunk.strip()!r} in {wkt!r}")
        pairs.append((float(tokens[0]), float(tokens[1])))
    if not pairs and "EMPTY" not in wkt.upper():
        raise WktError(f"no coordinates in {wkt!r}")
    return pairs


def wkt_bounding_box(wkts: Iterable[str]) -> str | None:
    """Return a ``Bounding Box`` string covering every ``lon lat`` pair in the WKT geometries.

    Min/max over all coordinate pairs; extra Z/M ordinates are ignored. ``EMPTY`` geometries
    add nothing (``None`` when nothing is left). A malformed geometry raises ``WktError``:
    a box from the remaining literals would mislead.
    """
    pairs = [pair for wkt in wkts for pair in _wkt_pairs(wkt)]
    if not pairs:
        return None
    lons, lats = zip(*pairs, strict=True)
    return bounding_box(min(lons), min(lats), max(lons), max(lats))
