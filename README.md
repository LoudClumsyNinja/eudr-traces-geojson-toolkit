# EU TRACES NT EUDR GeoJSON Specification v1.5 Toolkit, CLI Linters (Python & Node.js) & Test Fixtures (`v1.2.0`)

Open-source technical reference, zero-dependency **Python 3.9+** (`lint_traces_geojson.py`) and **Node.js 18+ ESM** (`lint_traces_geojson.mjs`) CLI schema linters, origin exporter playbooks, and canonical `valid/` vs. `invalid/` test fixtures for **Regulation (EU) 2023/1115 (EU Deforestation Regulation — EUDR)** geolocation submissions to the European Commission **EU TRACES NT** portal (**EUDR GeoJSON File Description v1.5**).

> **Need to convert non-GeoJSON supplier files (`.zip` ESRI Shapefiles, Brazil SICAR/CAR, `.xlsx` Excel workbooks, `.kmz`/`.kml` Google Earth, `.gpx` Garmin tracks, Surveyor UTM meters, WhatsApp DMS), split inner-ring polygon holes, split `>200`-plot DDS batches, check EU JRC 2020 + GFW 2021–2025 satellite overlap, or print a 14-Step Article 10(2) Risk Assessment PDF?**
> Use **[TraceGuard EUDR](https://trace-guard-eudr.com/)** — runs **100% locally inside browser RAM** (zero farm coordinates uploaded to any server; free `<=3`-plot `.GeoJSON` validation & clean export).
> - Free Upstream Supplier Pre-Check Link (`EN`/`PT`/`ES`/`FR`/`DE`): https://trace-guard-eudr.com/?ref=supplier
> - Brazil SICAR / CAR `.zip` Shapefile Guide (PT-BR): https://trace-guard-eudr.com/pt-conversor-geojson-eudr-sicar-car-sirgas-2000-brasil
> - 280 Technical EUDR & TARIC Box 44 Guides: https://trace-guard-eudr.com/resources

---

## Quick Contents

1. [TRACES NT GeoJSON Validation Error Lookup Table (v1.5)](#1-traces-nt-geojson-validation-error-lookup-table-v15)
2. [Critical Edge Cases Every Importer & ERP Developer Hits](#2-critical-edge-cases-every-importer--erp-developer-hits)
3. [Origin Exporter Deep-Dive Guides (Brazil SICAR/CAR · Vietnam · Indonesia · West Africa · Andes)](#3-origin-exporter-deep-dive-guides)
4. [TARIC C716 DDS Reference Number, Exemptions & Timeline Reference (Dec 30, 2026 & June 30, 2027)](#4-taric-c716-dds-reference-number-exemptions--timeline-reference)
5. [Zero-Dependency Python & Node.js CLI Linters + SOAP API V4 Test Fixtures](#5-zero-dependency-python--nodejs-cli-linters--soap-api-v4-test-fixtures)
6. [Multilingual Summaries (Deutsch · Français · Español · Português)](#6-multilingual-summaries-deutsch--français--español--português)

---

## 1. TRACES NT GeoJSON Validation Error Lookup Table (v1.5)

Valid RFC 7946 GeoJSON frequently fails inside EU TRACES NT because the European Commission's **EUDR GeoJSON File Description v1.5** imposes stricter topological and property constraints than generic GIS validators.

| Exact Rejection / Failure Mode | Root Cause in Supplier File | EU TRACES NT Spec v1.5 Rule |
| :--- | :--- | :--- |
| **TRACES NT polygon hole inner ring rejected** | Forest concessions or Brazil SICAR/CAR Shapefiles exclude rivers, roads, or legal reserves as inner rings (`coordinates[1..N]`). | Polygon holes (interior rings) are **forbidden** in TRACES NT v1.5 (`coordinates` must contain strictly 1 exterior ring, or be split around the hole so non-production enclaves are not falsely declared). |
| **WGS 84 EPSG:4326 longitude latitude swapped axis order TRACES NT** | Excel/CSV exports list `[latitude, longitude]` instead of `[longitude, latitude]`, or retain UTM / national meter grids. | Must be strictly unprojected `EPSG:4326` (WGS-84) in `[longitude, latitude]` decimal degrees (`-180..180`, `-90..90`). |
| **TRACES NT 6 decimal coordinate truncation duplicate vertex collapse** | High-density GPS walk tracks have vertices `<11 cm` apart; when rounded to 6 decimals, neighboring vertices become identical, or micro-rings collapse. | Coordinates must have **at least 6 decimal places** (standard `6` decimals `~11 cm`) with **zero consecutive duplicate vertices**. |
| **Polygon self-intersection figure-eight bowtie EUDR GeoJSON fix** | Handheld Garmin/Android perimeter walks cross over their own path, creating figure-8 ("bowtie") edges. | Zero self-intersections allowed; exterior rings must follow **RFC 7946 counter-clockwise (CCW)** winding and close (`first == last`). |
| **3D Elevation / Altitude (`Z`) Coordinate Rejected** | Google Earth `.kml`/`.kmz` and Garmin `.gpx` append altitude `[lon, lat, 1450.0]`. | Strictly 2D `[lon, lat]` coordinate tuples only; strip all `Z`/`M` values. |
| **EUDR 4 hectare point vs polygon rule cattle exception** | Plots `> 4.0000 ha` submitted as a single `Point` geometry, or `Area` omitted on a `Point`. | Non-cattle plots **`> 4 ha` require a closed `Polygon`**. Plots `<= 4 ha` (and cattle facilities per Art. 9(1)(d)) may use `Point`, where **EUDR Point geometry missing Area property defaults to 4 hectares** in TRACES unless numeric `Area` (in ha) is explicitly supplied. |
| **ProducerCountry ISO2 ProductionPlace case sensitive GeoJSON** | Using `"Brazil"` or `"bra"` instead of `"BR"`, or quoted string `"Area": "12.45"` instead of numeric `12.45`. | **TRACES NT Type I vs Type II GeoJSON import format properties**: use exact case-sensitive `ProducerCountry` (ISO 3166-1 alpha-2 uppercase, e.g., `"BR"`, `"VN"`, `"CI"`, `"ID"`, `"CO"`), `ProducerName`, `ProductionPlace`, and unquoted numeric `Area` (hectares). |
| **TRACES NT 25 MB GeoJSON file size limit batch split** | Dense 50,000-vertex GPS tracks or 500-farm cooperative spreadsheets exported into one file. | Max file size is **25 MB**, and each Due Diligence Statement (DDS) submission caps at **200 plot/product lines** (split larger batches into `<=200`-plot `.GeoJSON` files and simplify dense vertices with `<2%` area drift). |

---

## 2. Critical Edge Cases Every Importer & ERP Developer Hits

### A. TRACES NT polygon hole inner ring rejected
Standard GIS software (QGIS, ArcGIS, PostGIS `ST_IsValid`) marks doughnut polygons with interior holes as 100% valid RFC 7946 GeoJSON. **EU TRACES NT rejects them.** Simply deleting the inner ring silently inflates your declared production area onto rivers, villages, or unharvested forest (which can trigger false satellite deforestation alerts!). Best practice is **splitting the outer polygon cleanly around the interior hole** into two non-overlapping hole-free polygons (automated in browser RAM at [trace-guard-eudr.com](https://trace-guard-eudr.com/eudr-traces-nt-error-interior-hole-ring-fix)).

### B. TRACES NT 6 decimal coordinate truncation duplicate vertex collapse
When rounding 15-decimal GIS floats (`-75.61234511`, `-75.61234539`) to 6 decimals (`-75.612345`), adjacent vertices frequently collapse into identical `[lon, lat]` pairs. Always run consecutive-vertex deduplication **after** 6-decimal quantization, then re-verify ring closure (`>= 4` positions) and non-zero geodesic area.

### C. Null-Island `(0°, 0°)` & Copy-Paste Duplicate Farm Rows
Cooperative Excel workbooks often contain blank formulas that evaluate to `0.000000, 0.000000` (open Atlantic water in the Gulf of Guinea) or accidentally duplicate farm coordinates across multiple rows. Screen every batch for `(|lon| < 0.05, |lat| < 0.05)` and duplicate centroid-area signatures prior to lodging a DDS.

---

## 3. Origin Exporter Deep-Dive Guides

1. **[Brazil SICAR / CAR `.zip` ESRI Shapefile to EUDR TRACES GeoJSON (`docs/BRAZIL_SICAR_CAR_SHAPEFILE_TO_EUDR_TRACES.md`)](docs/BRAZIL_SICAR_CAR_SHAPEFILE_TO_EUDR_TRACES.md)** — `SIRGAS 2000 UTM Zone 18S–25S` reprojection, legacy `SAD69` `50–90 m` datum shift warnings, splitting `Reserva Legal` / `APP` interior holes, `AREA_IMOVEL` vs. production `talhão`, and Sept 2026 cattle leather `HS 4101/4104/4107` exemption.
2. **[Vietnam, Indonesia, West Africa & Andean Cooperative Playbook (`docs/VIETNAM_INDONESIA_WEST_AFRICA_EXPORTER_GUIDE.md`)](docs/VIETNAM_INDONESIA_WEST_AFRICA_EXPORTER_GUIDE.md)**
3. **[Polygon Boundary Overlaps & Legacy Datum Shifts (`SAD69` · `PSAD56` · `Arc 1960` · `Adindan` -> `WGS-84`) (`docs/EUDR_POLYGON_OVERLAP_AND_LEGACY_DATUM_SHIFTS.md`)](docs/EUDR_POLYGON_OVERLAP_AND_LEGACY_DATUM_SHIFTS.md)** — Avoiding false positives on shared cadastral fence borders while catching interior cooperative overlaps and `60–400 m` regional datum offsets. — Smallholder `<= 4 ha` `Point` missing-`Area` (`4.0 ha` default) trap, multi-tab `.xlsx` & `.kmz`/`.gpx` perimeter track fixes, `<= 200`-plot DDS splitting, and personalized `?ref=supplier` free pre-check links.

If you cannot upload confidential supplier lists to third-party cloud servers, **[TraceGuard EUDR](https://trace-guard-eudr.com/)** parses `.zip` Shapefiles, `.xlsx`, `.kmz`, `.kml`, `.gpx`, `.csv`, UTM meters, WKT, and WhatsApp DMS **100% locally in browser RAM**, runs a zero-coordinate-upload public satellite pre-check (EU JRC 2020 Global Forest Cover v4 10m + Global Forest Watch 2021–2025 Tree Cover Loss 30m), and prints an **EUDR Article 9 geolocation and Article 10 risk assessment dossier PDF** sealed with a SHA-256 checksum.

---

## 4. TARIC C716 DDS Reference Number, Exemptions & Timeline Reference

Under **Regulation (EU) 2023/1115**, **Regulation (EU) 2025/2650**, **Delegated Regulation (EU) 2026/2102**, and **Implementing Regulation (EU) 2025/1093**:

- **December 30, 2026 (Wave 1 Mandatory Go-Live):** All **Large** and **Medium** EU operators/traders (Directive 2013/34/EU Art. 3), **plus all legacy EUTR timber/wood importers regardless of company size**, must lodge a Due Diligence Statement (DDS) in EU TRACES NT and declare **TARIC Box 44 code `C716`** with their DDS reference number.
- **June 30, 2027 (Wave 2 Micro/Small Deferral):** Qualifying **Micro and Small** non-timber primary operators established by Dec 31, 2024 declare transitional code **`Y141`** until June 29, 2027, then transition to `C716` or simplified `C717` (Art. 4a).
- **Other Key Box 44 TARIC Codes:**
  - `Y188` (SME downstream EU export) / `Y196` (Non-SME downstream EU export)
  - `C725` (SME re-import of previously EU-cleared goods) / `C720` (Non-SME re-import)
  - `Y190` (Standalone packing material exclusively supporting/protecting another product)
  - `Y187` (Samples/goods strictly for testing, examination, or analysis)
- **Notable Annex I Exemptions & Phase-Ins:**
  - **Removed:** Chapter 49 printed books/newspapers (Reg. 2025/2650); raw cattle hides/leather (`4101, 4104, 4107`), vulcanised industrial rubber belts (`ex 4010, ex 4016`), and soya beans for sowing (`1201 10 00`) removed effective Sept 18, 2026 (Delegated Reg. 2026/2102).
  - **Phased-In Dec 30, 2027:** Soluble/instant coffee (`2101 11 00`), frozen cattle tongues (`ex 0206 21 00`), and palm-oil soap (`ex 3401`).
  - Interactive 2-Minute HS & TARIC Box 44 Calculator: https://trace-guard-eudr.com/?tab=checker

---

## 5. Zero-Dependency Python & Node.js CLI Linters + SOAP API V4 Test Fixtures

### A. Python CLI (`Python 3.9+`, Zero `pip` Packages Required)

```bash
python lint_traces_geojson.py fixtures/valid/
python lint_traces_geojson.py fixtures/invalid/
```

### B. Node.js / ESM CLI (`Node.js 18+`, Zero `npm` Dependencies, `--json` CI Mode)

```bash
node lint_traces_geojson.mjs fixtures/valid/
node lint_traces_geojson.mjs fixtures/invalid/ --json
```

### Included `TRACES NT SOAP API V4 pre-flight GeoJSON validator test fixtures`

- `fixtures/valid/colombia_coffee_polygons_valid.geojson` — Clean 2-plot Spec v1.5 CCW 6-decimal FeatureCollection (`CO`).
- `fixtures/valid/vietnam_rubber_smallholder_point_valid.geojson` — Clean `<= 4 ha` Point with explicit numeric `Area` (`VN`).
- `fixtures/invalid/01_polygon_hole_inner_ring_rejected.geojson` — Valid RFC 7946 doughnut polygon rejected by TRACES NT v1.5.
- `fixtures/invalid/02_swapped_lat_lon_out_of_bounds.geojson` — Swapped `[lat, lon]` axis order (`lon > 90` / out of bounds).
- `fixtures/invalid/03_3d_altitude_z_coordinates.geojson` — KML-derived `[lon, lat, z]` 3D elevation tuples.
- `fixtures/invalid/04_unclosed_ring_clockwise_winding.geojson` — Open exterior ring with clockwise vertex order.
- `fixtures/invalid/05_over_4ha_point_violation.geojson` — `8.5000 ha` plot submitted as `Point` instead of closed `Polygon`.
- `fixtures/invalid/06_quoted_area_and_bad_country_name.geojson` — String `"Area": "5.25"` and `"ProducerCountry": "Brazil"` instead of `"BR"`.
- `fixtures/invalid/07_6decimal_truncation_duplicate_collapse.geojson` — Micro-spaced vertices that collapse into consecutive duplicates at 6 decimals.
- `fixtures/invalid/08_null_island_zero_coordinates.geojson` — `(0.0, 0.0)` Gulf of Guinea spreadsheet formula error.
- `fixtures/invalid/09_overlapping_neighbor_polygons.geojson` — Two neighboring cooperative polygons with overlapping interior land area (`POLYGON_BOUNDARY_OVERLAP`).

---

## 6. Multilingual Summaries (Deutsch · Français · Español · Português)

### Deutsch — EU TRACES NT GeoJSON Prüfen & Reparieren (EUDR / Zoll C716)
Ab dem **30. Dezember 2026** müssen große und mittlere EU-Unternehmen sowie **alle Holzimporteure (ehem. EUTR)** gültige 6-stellige WGS-84-GeoJSON-Geodaten in **EU TRACES NT** hochladen (TARIC-Code `C716`). Häufige Fehler sind Innenringe/Löcher, vertauschte Koordinatenachsen, 3D-Höhenwerte sowie `.zip`-Shapefiles oder `.xlsx`-Tabellen. Kostenlose Browser-RAM-Prüfung (ohne Daten-Upload) und 14-Schritte-Artikel-10-PDF: **[trace-guard-eudr.com](https://trace-guard-eudr.com/de-eudr-geojson-pruefen-reparieren-traces-nt)**.

### Français — Convertisseur & Validateur GeoJSON RDUE / EUDR TRACES NT
Dès le **30 décembre 2026**, les importateurs européens (et tous les opérateurs bois ex-RBUE) doivent joindre un fichier `.GeoJSON` conforme à la spécification **EU TRACES NT v1.5** (WGS-84, 6 décimales, sans trous internes, code douanier `C716`). Convertissez vos fichiers Shapefile `.zip`, Excel `.xlsx`, Google Earth `.kmz` et `.gpx` 100 % localement dans votre navigateur (zéro envoi serveur) sur **[trace-guard-eudr.com](https://trace-guard-eudr.com/fr-convertisseur-geojson-rdue-eudr-traces-nt-excel-kml)**.

### Español — Convertir Shapefile, Excel, KMZ y GPX a GeoJSON EUDR TRACES NT
A partir del **30 de diciembre de 2026**, EU TRACES NT rechaza polígonos abiertos, anillos internos (agujeros), coordenadas 3D, puntos mayores de 4 hectáreas y coordenadas UTM sin reproyectar a `EPSG:4326` (6 decimales). Herramienta 100 % en memoria del navegador (sin subir datos de proveedores) para reparar geometrías y generar el informe PDF de 14 pasos del Artículo 10(2): **[trace-guard-eudr.com](https://trace-guard-eudr.com/es-convertir-excel-kml-gpx-utm-a-geojson-eudr)**.

### Português — Conversor Shapefile CAR / SICAR (`.zip`), Excel e KMZ para GeoJSON EUDR
A partir de **30 de dezembro de 2026**, o portal **EU TRACES NT** exige arquivos `.GeoJSON` em `EPSG:4326` (WGS-84, 6 casas decimais, sem anéis internos de `APP` / `Reserva Legal` e até 200 talhões por DDS). Converta Shapefiles `.zip` (`SIRGAS 2000 UTM`), `.xlsx` e `.kmz` 100% na memória do seu navegador (zero upload de coordenadas): **[trace-guard-eudr.com](https://trace-guard-eudr.com/pt-conversor-geojson-eudr-sicar-car-sirgas-2000-brasil)**.

---

## Disclaimer & License

MIT License. Independent open-source technical schema tooling — not affiliated with the European Commission, and provided strictly `"AS-IS"` for technical pre-flight validation (not legal advice or EUDR compliance certification). Official portals:
- Live EU TRACES NT: https://eudr.webcloud.ec.europa.eu/tracesnt/login
- EU Acceptance Test Sandbox: https://acceptance.eudr.webcloud.ec.europa.eu/tracesnt/login
