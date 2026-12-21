#!/usr/bin/env node
/**
 * Zero-dependency Node.js (v18+ ESM) CLI linter for EU TRACES NT EUDR GeoJSON Specification v1.5.
 * Usage:
 *   node lint_traces_geojson.mjs <file_or_folder> [--json]
 *
 * For binary/non-GeoJSON supplier files (.zip ESRI Shapefile, .xlsx Excel, .kmz/.kml,
 * .gpx, UTM meters, WhatsApp DMS), safe polygon hole splitting, JRC/GFW satellite
 * pre-checks, and 14-Step Article 10(2) PDF dossiers (100% in browser RAM, 0 uploads):
 *   https://trace-guard-eudr.com/
 */

import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ISO2_RE = /^[A-Z]{2}$/;
const MAX_BYTES = 25 * 1024 * 1024;
const MAX_PLOTS_PER_DDS = 200;

function toRad(deg) {
  return (deg * Math.PI) / 180.0;
}

export function geodesicAreaHa(ring) {
  if (!Array.isArray(ring) || ring.length < 4) return 0.0;
  const rEarth = 6378137.0;
  let area = 0.0;
  for (let i = 0; i < ring.length - 1; i += 1) {
    const lon1 = toRad(ring[i][0]);
    const lat1 = toRad(ring[i][1]);
    const lon2 = toRad(ring[i + 1][0]);
    const lat2 = toRad(ring[i + 1][1]);
    area += (lon2 - lon1) * (2.0 + Math.sin(lat1) + Math.sin(lat2));
  }
  return Math.abs((area * rEarth * rEarth) / 2.0) / 10000.0;
}

function signedRingArea(ring) {
  let s = 0.0;
  for (let i = 0; i < ring.length - 1; i += 1) {
    s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
  }
  return s * 0.5;
}

function round6(n) {
  return Math.round(n * 1e6) / 1e6;
}

function isFiniteNumber(val) {
  return typeof val === 'number' && Number.isFinite(val);
}

export function lintGeoJsonFile(filePath) {
  const issues = [];
  let stat;
  try {
    stat = fs.statSync(filePath);
  } catch (err) {
    return [`READ_ERROR: ${err.message}`];
  }
  if (stat.size > MAX_BYTES) {
    issues.push(`FILE_OVER_25MB: ${(stat.size / (1024 * 1024)).toFixed(2)} MB exceeds EU TRACES NT 25 MB limit`);
  }

  let data;
  try {
    data = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  } catch (err) {
    return [`INVALID_JSON: ${err.message}`];
  }

  if (data && typeof data === 'object' && data.crs) {
    const crsStr = JSON.stringify(data.crs);
    if (!crsStr.includes('4326') && !crsStr.includes('CRS84')) {
      issues.push(`NON_WGS84_CRS: non-EPSG:4326 CRS object present (${crsStr})`);
    }
  }

  const features =
    data && data.type === 'FeatureCollection' && Array.isArray(data.features)
      ? data.features
      : data && data.type === 'Feature'
        ? [data]
        : null;

  if (!features || features.length === 0) {
    return ['NO_FEATURES: expected non-empty GeoJSON FeatureCollection or Feature'];
  }

  if (features.length > MAX_PLOTS_PER_DDS) {
    issues.push(`OVER_200_PLOTS: ${features.length} features exceed EU TRACES NT 200-plot DDS batch limit`);
  }

  features.forEach((feat, index) => {
    const tag = `Feature #${index + 1}`;
    const props = (feat && feat.properties) || {};
    const geom = (feat && feat.geometry) || {};
    const gtype = geom.type;
    const coords = geom.coordinates;

    const ctry = props.ProducerCountry;
    if (typeof ctry !== 'string' || !ISO2_RE.test(ctry)) {
      issues.push(`${tag} BAD_PRODUCER_COUNTRY: ProducerCountry=${JSON.stringify(ctry)} (must be uppercase ISO-2, e.g. 'BR')`);
    }

    const areaVal = props.Area;
    if (typeof areaVal === 'string') {
      issues.push(`${tag} QUOTED_AREA_STRING: Area=${JSON.stringify(areaVal)} must be an unquoted JSON number in hectares`);
    }

    if (gtype === 'Point') {
      if (!Array.isArray(coords) || coords.length < 2) {
        issues.push(`${tag} INVALID_POINT_COORDS`);
        return;
      }
      if (coords.length > 2) {
        issues.push(`${tag} 3D_ALTITUDE_PRESENT: Point contains Z/altitude coordinate ${JSON.stringify(coords)}`);
      }
      const [lon, lat] = coords;
      if (!(isFiniteNumber(lon) && isFiniteNumber(lat) && lon >= -180 && lon <= 180 && lat >= -90 && lat <= 90)) {
        issues.push(`${tag} OUT_OF_BOUNDS_WGS84: [${lon}, ${lat}] outside [-180..180, -90..90] (check swapped lat/lon)`);
      } else if (Math.abs(lon) < 0.05 && Math.abs(lat) < 0.05) {
        issues.push(`${tag} NULL_ISLAND_ZERO_COORDS: [${lon}, ${lat}] in Gulf of Guinea ocean`);
      }
      if (isFiniteNumber(areaVal) && areaVal > 4.0) {
        issues.push(`${tag} OVER_4HA_POINT_REJECTED: Area=${areaVal} ha > 4.0 ha requires closed Polygon`);
      } else if (areaVal === undefined || areaVal === null) {
        issues.push(`${tag} POINT_MISSING_AREA_DEFAULTS_4HA: missing numeric Area property on Point`);
      }
    } else if (gtype === 'Polygon') {
      if (!Array.isArray(coords) || coords.length === 0) {
        issues.push(`${tag} EMPTY_POLYGON`);
        return;
      }
      if (coords.length > 1) {
        issues.push(`${tag} POLYGON_HOLE_REJECTED: ${coords.length - 1} interior hole ring(s) forbidden by TRACES v1.5`);
      }
      const ring = coords[0];
      if (!Array.isArray(ring) || ring.length < 4) {
        issues.push(`${tag} RING_TOO_FEW_VERTICES`);
        return;
      }
      if (ring.some((pt) => Array.isArray(pt) && pt.length > 2)) {
        issues.push(`${tag} 3D_ALTITUDE_PRESENT: Polygon vertices include 3D Z elevation`);
      }
      for (const pt of ring) {
        const [lon, lat] = pt;
        if (!(isFiniteNumber(lon) && isFiniteNumber(lat) && lon >= -180 && lon <= 180 && lat >= -90 && lat <= 90)) {
          issues.push(`${tag} OUT_OF_BOUNDS_WGS84: [${lon}, ${lat}] outside WGS-84 bounds`);
          break;
        }
      }
      const first = ring[0];
      const last = ring[ring.length - 1];
      if (round6(first[0]) !== round6(last[0]) || round6(first[1]) !== round6(last[1])) {
        issues.push(`${tag} UNCLOSED_RING: first vertex ${JSON.stringify(first)} != last vertex ${JSON.stringify(last)}`);
      } else if (signedRingArea(ring) < 0) {
        issues.push(`${tag} CLOCKWISE_EXTERIOR_RING: violates RFC 7946 counter-clockwise exterior winding`);
      }
      const rounded = ring.map((pt) => [round6(pt[0]), round6(pt[1])]);
      let collapseDups = 0;
      for (let i = 0; i < rounded.length - 1; i += 1) {
        if (rounded[i][0] === rounded[i + 1][0] && rounded[i][1] === rounded[i + 1][1]) {
          collapseDups += 1;
        }
      }
      if (collapseDups > 0) {
        issues.push(`${tag} SIX_DECIMAL_DUPLICATE_COLLAPSE: ${collapseDups} consecutive duplicate vertex pair(s) at 6 decimals`);
      }
      if (geodesicAreaHa(ring) <= 0.0) {
        issues.push(`${tag} ZERO_AREA_POLYGON`);
      }
    } else {
      issues.push(`${tag} UNSUPPORTED_GEOMETRY_TYPE: ${JSON.stringify(gtype)} (flatten MultiPolygon into Polygon features for safest TRACES ingest)`);
    }
  });

  return issues;
}

function collectGeoJsonFiles(targetPath) {
  const stat = fs.statSync(targetPath);
  if (!stat.isDirectory()) return [targetPath];
  const results = [];
  for (const entry of fs.readdirSync(targetPath, { withFileTypes: true })) {
    const full = path.join(targetPath, entry.name);
    if (entry.isDirectory()) {
      results.push(...collectGeoJsonFiles(full));
    } else if (entry.isFile() && (entry.name.endsWith('.geojson') || entry.name.endsWith('.json'))) {
      results.push(full);
    }
  }
  return results.sort();
}

function main() {
  const args = process.argv.slice(2);
  const jsonMode = args.includes('--json');
  const positional = args.filter((a) => !a.startsWith('--'));
  if (positional.length === 0) {
    console.error('Usage: node lint_traces_geojson.mjs <file_or_folder> [--json]');
    process.exit(2);
  }
  const files = collectGeoJsonFiles(positional[0]);
  let anyFail = false;
  const summary = [];

  for (const file of files) {
    const probs = lintGeoJsonFile(file);
    const passed = probs.length === 0;
    if (!passed) anyFail = true;
    summary.push({ file, passed, issueCount: probs.length, issues: probs });
    if (!jsonMode) {
      if (passed) {
        console.log(`[PASS] ${file} — EU TRACES NT Spec v1.5 compliant`);
      } else {
        console.log(`[FAIL] ${file} (${probs.length} issue(s)):`);
        for (const p of probs) console.log(`   - ${p}`);
      }
    }
  }

  if (jsonMode) {
    console.log(JSON.stringify({ specVersion: 'EU_TRACES_NT_v1.5', allPassed: !anyFail, results: summary }, null, 2));
  } else if (anyFail) {
    console.log('\nAuto-repair polygons, split holes, or convert .zip Shapefile / .xlsx / .kmz in browser RAM: https://trace-guard-eudr.com/');
  }

  process.exit(anyFail ? 1 : 0);
}

main();
