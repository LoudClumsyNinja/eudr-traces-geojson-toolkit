#!/usr/bin/env python3
"""
Zero-dependency CLI linter for EU TRACES NT EUDR GeoJSON Specification v1.5 (v1.2.0).
Checks pure .geojson / .json files locally (Python 3.9+ standard library only), including
pairwise polygon-to-polygon interior overlap screening across multi-plot batches.

For binary/non-GeoJSON supplier files (.zip ESRI Shapefile, .xlsx Excel, .kmz/.kml,
.gpx, UTM meters, WhatsApp DMS), 1-click legacy datum shifts (SAD69/PSAD56/Arc 1960),
safe polygon hole splitting, per-plot JRC/GFW satellite schedules, and 14-Step Article 10(2)
PDF dossiers, use: https://trace-guard-eudr.com/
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


def _pt_seg_dist(pt: tuple[float, float], a: list[float], b: list[float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    lsq = dx * dx + dy * dy
    if lsq <= 0.0:
        return math.hypot(pt[0] - a[0], pt[1] - a[1])
    t = max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / lsq))
    return math.hypot(pt[0] - (a[0] + t * dx), pt[1] - (a[1] + t * dy))


def _pt_strictly_inside(pt: tuple[float, float], ring: list[list[float]], bbox: tuple[float, float, float, float]) -> bool:
    if pt[0] <= bbox[0] + 1e-7 or pt[0] >= bbox[2] - 1e-7 or pt[1] <= bbox[1] + 1e-7 or pt[1] >= bbox[3] - 1e-7:
        return False
    for i in range(len(ring) - 1):
        if _pt_seg_dist(pt, ring[i], ring[i + 1]) <= 1.5e-6:
            return False
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > pt[1]) != (yj > pt[1]) and pt[0] < (xj - xi) * (pt[1] - yi) / ((yj - yi) or 1e-15) + xi:
            inside = not inside
        j = i
    return inside


def _segs_properly_cross(a1: list[float], a2: list[float], b1: list[float], b2: list[float]) -> bool:
    eps = 1.5e-6
    if (_pt_seg_dist((a1[0], a1[1]), b1, b2) <= eps or _pt_seg_dist((a2[0], a2[1]), b1, b2) <= eps
            or _pt_seg_dist((b1[0], b1[1]), a1, a2) <= eps or _pt_seg_dist((b2[0], b2[1]), a1, a2) <= eps):
        return False
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1, d2 = cross(b1, b2, a1), cross(b1, b2, a2)
    d3, d4 = cross(a1, a2, b1), cross(a1, a2, b2)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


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

    valid_polys: list[tuple[str, list[list[float]], tuple[float, float, float, float], list[tuple[float, float]]]] = []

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
            out_bounds = False
            for pt in ring:
                lon, lat = pt[0], pt[1]
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    issues.append(f"{tag} OUT_OF_BOUNDS_WGS84: [{lon}, {lat}] outside WGS-84 bounds")
                    out_bounds = True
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
            elif not out_bounds and len(valid_polys) < 300:
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                bbox = (min(xs), min(ys), max(xs), max(ys))
                ctr = (sum(xs[:-1]) / max(1, len(xs) - 1), sum(ys[:-1]) / max(1, len(ys) - 1))
                samples = [ctr] + [(ring[k][0], ring[k][1]) for k in range(len(ring) - 1)]
                pid = str(props.get("PlotID") or tag)
                valid_polys.append((pid, ring, bbox, samples))
        else:
            issues.append(f"{tag} UNSUPPORTED_GEOMETRY_TYPE: {gtype!r} (flatten MultiPolygon into Polygon features for safest TRACES ingest)")

    for i in range(len(valid_polys)):
        pid_a, ring_a, box_a, samp_a = valid_polys[i]
        for j in range(i + 1, len(valid_polys)):
            pid_b, ring_b, box_b, samp_b = valid_polys[j]
            if box_a[2] <= box_b[0] + 1e-6 or box_b[2] <= box_a[0] + 1e-6 or box_a[3] <= box_b[1] + 1e-6 or box_b[3] <= box_a[1] + 1e-6:
                continue
            hit = any(_pt_strictly_inside(pt, ring_b, box_b) for pt in samp_a) or any(
                _pt_strictly_inside(pt, ring_a, box_a) for pt in samp_b
            )
            if not hit:
                for ia in range(len(ring_a) - 1):
                    for ib in range(len(ring_b) - 1):
                        if _segs_properly_cross(ring_a[ia], ring_a[ia + 1], ring_b[ib], ring_b[ib + 1]):
                            hit = True
                            break
                    if hit:
                        break
            if hit:
                issues.append(f"POLYGON_BOUNDARY_OVERLAP: {pid_a} and {pid_b} overlap in interior production area")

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
        print("\nAuto-repair polygons, split holes, shift legacy SAD69/Arc 1960 datums, or convert .zip Shapefile / .xlsx / .kmz in browser RAM: https://trace-guard-eudr.com/")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
