# EUDR GeoJSON Pre-Flight Guide for Exporters & Cooperatives (Vietnam · Indonesia · West Africa · Andes)

Practical technical checklist for origin exporters, mills, and smallholder cooperatives preparing **Regulation (EU) 2023/1115 (EUDR)** geolocation files for European buyers ahead of the **December 30, 2026** Wave 1 enforcement date.

- **Free `€0` Browser Pre-Check Link (Zero Account, Zero Server Upload):**
  - English: https://trace-guard-eudr.com/?ref=supplier
  - Français (Côte d'Ivoire, Cameroun, Guinée, Madagascar): https://trace-guard-eudr.com/?ref=supplier&lang=fr
  - Español (Colombia, Perú, Ecuador, Honduras, Guatemala): https://trace-guard-eudr.com/?ref=supplier&lang=es
  - Português (Brasil): https://trace-guard-eudr.com/?ref=supplier&lang=pt

---

## 1. Smallholder `<= 4 Hectare` Point vs. `> 4 Hectare` Polygon Rule

Under **Article 9(1)(d)** of Regulation (EU) 2023/1115 and **EU TRACES NT GeoJSON Spec v1.5**:

1. **Plots `<= 4.0000 ha`:** May be declared as a single WGS-84 `Point` (`[longitude, latitude]` with 6 decimal places, `~11 cm` precision) **OR** a closed `Polygon`.
   - **CRITICAL `Area` Default Trap:** If you submit a `Point` feature in GeoJSON **without** an explicit unquoted numeric `"Area"` property (in hectares, e.g. `"Area": 1.35`), EU TRACES NT defaults that plot's area to **`4.0000` hectares**! Across a 150-farmer coffee, cocoa, or rubber cooperative, omitting `"Area"` artificially inflates your declared land footprint by 2x–4x.
2. **Plots `> 4.0000 ha` (Non-Cattle):** Must be submitted as a closed `Polygon` (`first vertex == last vertex`, counter-clockwise exterior ring, zero self-intersections, zero interior holes, zero 3D altitude `Z` values). Single GPS pins for `> 4 ha` plantations are rejected.

---

## 2. Top 5 Cooperative Spreadsheet & GPS Track Errors (and How to Fix Them)

| Origin Workflow Source | Typical Failure in EU TRACES NT | Spec v1.5 Fix |
| :--- | :--- | :--- |
| **Multi-tab `.xlsx` Cooperative Workbook** | Cover/instruction tabs break CSV parsers; `Latitude, Longitude` columns are exported backwards as `[lat, lon]`; European locales write `-75,612345` decimal commas or `"Area": "2.40"` strings. | Extract the plot sheet, normalize `[longitude, latitude]` (`-180..180`, `-90..90`), convert decimal commas to points, and emit unquoted numeric `Area` ([Excel/CSV Guide](https://trace-guard-eudr.com/eudr-supplier-gps-excel-csv-collection-template)). |
| **Handheld Garmin `.gpx` / Android Walk** | Field agents cross their own path walking steep hillsides (figure-8 "bowtie"), forget to close the loop, record 3D elevation (`1450 m`), or log 4,000 micro-spaced vertices (`<11 cm` apart) that collapse into duplicates at 6 decimals. | Strip 3D `Z`, close ring, untwist self-intersections, deduplicate *after* 6-decimal rounding, and simplify dense tracks with `< 2%` area drift ([Garmin GPX Guide](https://trace-guard-eudr.com/convert-garmin-android-gpx-track-to-eudr-geojson)). |
| **Google Earth `.kmz` / `.kml` Exports** | `.kmz` is a compressed ZIP archive containing `doc.kml` with 3D `lon,lat,0` coordinate strings and folder hierarchies. | Decompress `.kmz` in browser RAM, strip `,0` elevation, enforce RFC 7946 CCW ring order ([KMZ/KML Guide](https://trace-guard-eudr.com/convert-kml-to-eudr-geojson)). |
| **Blank Excel Formulas -> Null-Island `(0°, 0°)` & Duplicate Rows** | Empty `=VALUE()` cells evaluate to `0.000000, 0.000000` (Atlantic Ocean off West Africa), or copy-paste repeats the same farmer's GPS row twice. | Block all plots within `(|lon| < 0.05, |lat| < 0.05)` and flag identical centroid + area duplicates before sending to your EU buyer. |
| **Large Cooperative Containers (`> 200` Plots)** | EU TRACES NT caps each Due Diligence Statement (DDS) upload at **200 plot lines** and **25 MB** per `.GeoJSON` file. | Split large cooperative shipments into numbered `<= 200`-plot `.GeoJSON` batch files (`batch_1_of_3.geojson`, etc.). |

---

## 3. Sharing Personalized Zero-Upload Pre-Check Links Upstream

European importers using **[TraceGuard EUDR](https://trace-guard-eudr.com/)** can generate a free personalized pre-check URL inside the post-drop workspace without creating supplier accounts or storing supplier PII on any cloud server:

```text
https://trace-guard-eudr.com/?ref=supplier&buyer=Hamburg+Timber+GmbH&po=PO-2026-884&lang=fr
```

When the origin exporter opens the link, all `.zip` Shapefile, `.xlsx`, `.kmz`, `.gpx`, `.csv`, and `.geojson` checks run **100% locally inside their own browser RAM** (`<= 3`-plot pure `.GeoJSON` clean exports are `€0`).
