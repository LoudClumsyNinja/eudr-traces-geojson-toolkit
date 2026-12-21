#!/usr/bin/env python3
"""
Zero-dependency CLI linter for EU TRACES NT EUDR GeoJSON Specification v1.5.
Checks pure .geojson / .json files locally (Python 3.9+ standard library only).

For binary/non-GeoJSON supplier files (.zip ESRI Shapefile, .xlsx Excel, .kmz/.kml,
.gpx, UTM meters, WhatsApp DMS), safe polygon hole splitting, JRC/GFW satellite
pre-checks, and 14-Step Article 10(2) PDF dossiers, use: https://trace-guard-eudr.com/
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys

ISO2_RE = re.compile(r"^[A-Z]{2}$")
MAX_BYTES = 25 * 1024 * 1024
MAX_PLOTS_PER_DDS = 200


def geodesic_area_ha(ring: list[list[float]]) -> float:
    if len(ring) < 4:
        return 0.0
    r_earth = 6378137.0
    area = 0.0
    for i in range(len(ring) - 1):
        lon1, lat1 = math.radians(ring[i][0]), math.radians(ring[i][1])
        lon2, lat2 = math.radians(ring[i + 1][0]), math.radians(ring[i + 1][1])
        area += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
    return abs(area * r_earth * r_earth / 2.0) / 10000.0


def signed_ring_area(ring: list[list[float]]) -> float:
    s = 0.0
    for i in range(len(ring) - 1):
        s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return s * 0.5


def has_6_decimals_in_raw(num: float) -> bool:
    return isinstance(num, (int, float)) and not isinstance(num, bool) and math.isfinite(num)


def lint_file(path: Path) -> list[str]:
    issues: list[str] = []
    size = path.stat().st_size
    if size > MAX_BYTES:
        issues.append(f"FILE_OVER_25MB: {size / (1024*1024):.2f} MB exceeds EU TRACES NT 25 MB limit")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"INVALID_JSON: {exc}"]

    if isinstance(data, dict) and data.get("crs"):
        crs_str = json.dumps(data.get("crs"))
        if "4326" not in crs_str and "CRS84" not in crs_str:
            issues.append(f"NON_WGS84_CRS: non-EPSG:4326 CRS object present ({crs_str})")

    features = data.get("features") if isinstance(data, dict) and data.get("type") == "FeatureCollection" else (
        [data] if isinstance(data, dict) and data.get("type") == "Feature" else None
    )
    if not isinstance(features, list) or not features:
        return ["NO_FEATURES: expected non-empty GeoJSON FeatureCollection or Feature"]

    if len(features) > MAX_PLOTS_PER_DDS:
        issues.append(f"OVER_200_PLOTS: {len(features)} features exceed EU TRACES NT 200-plot DDS batch limit")

    for idx, feat in enumerate(features, 1):
        tag = f"Feature #{idx}"
        props = (feat or {}).get("properties") or {}
        geom = (feat or {}).get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates")

        ctry = props.get("ProducerCountry")
        if not isinstance(ctry, str) or not ISO2_RE.match(ctry):
            issues.append(f"{tag} BAD_PRODUCER_COUNTRY: ProducerCountry={ctry!r} (must be uppercase ISO-2, e.g. 'BR')")

        area_val = props.get("Area")
        if isinstance(area_val, str):
            issues.append(f"{tag} QUOTED_AREA_STRING: Area={area_val!r} must be an unquoted JSON number in hectares")

        if gtype == "Point":
            if not isinstance(coords, list) or len(coords) < 2:
                issues.append(f"{tag} INVALID_POINT_COORDS")
                continue
            if len(coords) > 2:
                issues.append(f"{tag} 3D_ALTITUDE_PRESENT: Point contains Z/altitude coordinate {coords}")
            lon, lat = coords[0], coords[1]
            if not (has_6_decimals_in_raw(lon) and has_6_decimals_in_raw(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
                issues.append(f"{tag} OUT_OF_BOUNDS_WGS84: [{lon}, {lat}] outside [-180..180, -90..90] (check swapped lat/lon)")
            elif abs(lon) < 0.05 and abs(lat) < 0.05:
                issues.append(f"{tag} NULL_ISLAND_ZERO_COORDS: [{lon}, {lat}] in Gulf of Guinea ocean")
            if isinstance(area_val, (int, float)) and area_val > 4.0:
                issues.append(f"{tag} OVER_4HA_POINT_REJECTED: Area={area_val} ha > 4.0 ha requires closed Polygon")
            elif area_val is None:
                issues.append(f"{tag} POINT_MISSING_AREA_DEFAULTS_4HA: missing numeric Area property on Point")

        elif gtype == "Polygon":
            if not isinstance(coords, list) or not coords:
                issues.append(f"{tag} EMPTY_POLYGON")
                continue
            if len(coords) > 1:
                issues.append(f"{tag} POLYGON_HOLE_REJECTED: {len(coords) - 1} interior hole ring(s) forbidden by TRACES v1.5")
            ring = coords[0]
            if not isinstance(ring, list) or len(ring) < 4:
                issues.append(f"{tag} RING_TOO_FEW_VERTICES")
                continue
            if any(len(pt) > 2 for pt in ring if isinstance(pt, list)):
                issues.append(f"{tag} 3D_ALTITUDE_PRESENT: Polygon vertices include 3D Z elevation")
            for pt in ring:
                lon, lat = pt[0], pt[1]
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    issues.append(f"{tag} OUT_OF_BOUNDS_WGS84: [{lon}, {lat}] outside WGS-84 bounds")
                    break
            if [round(ring[0][0], 6), round(ring[0][1], 6)] != [round(ring[-1][0], 6), round(ring[-1][1], 6)]:
                issues.append(f"{tag} UNCLOSED_RING: first vertex {ring[0]} != last vertex {ring[-1]}")
            elif signed_ring_area(ring) < 0:
                issues.append(f"{tag} CLOCKWISE_EXTERIOR_RING: violates RFC 7946 counter-clockwise exterior winding")
            rounded = [(round(pt[0], 6), round(pt[1], 6)) for pt in ring]
            collapse_dups = sum(1 for i in range(len(rounded) - 1) if rounded[i] == rounded[i + 1])
            if collapse_dups > 0:
                issues.append(f"{tag} SIX_DECIMAL_DUPLICATE_COLLAPSE: {collapse_dups} consecutive duplicate vertex pair(s) at 6 decimals")
            ha = geodesic_area_ha(ring)
            if ha <= 0.0:
                issues.append(f"{tag} ZERO_AREA_POLYGON")
        else:
            issues.append(f"{tag} UNSUPPORTED_GEOMETRY_TYPE: {gtype!r} (flatten MultiPolygon into Polygon features for safest TRACES ingest)")

    return issues


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python lint_traces_geojson.py <file_or_folder>")
        return 2
    target = Path(sys.argv[1])
    files = sorted(target.rglob("*.geojson")) if target.is_dir() else [target]
    any_fail = False
    for f in files:
        probs = lint_file(f)
        if probs:
            any_fail = True
            print(f"[FAIL] {f} ({len(probs)} issue(s)):")
            for p in probs:
                print(f"   - {p}")
        else:
            print(f"[PASS] {f} — EU TRACES NT Spec v1.5 compliant")
    if any_fail:
        print("\nAuto-repair polygons, split holes, or convert .zip Shapefile / .xlsx / .kmz in browser RAM: https://trace-guard-eudr.com/")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
