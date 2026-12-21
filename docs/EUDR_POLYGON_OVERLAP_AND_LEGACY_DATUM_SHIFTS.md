# EUDR Polygon Boundary Overlaps & Legacy Datum Shifts (`SAD69` · `PSAD56` · `Arc 1960` · `Adindan` → `WGS-84`)

Technical guide for EU operators, GIS teams, and origin cooperatives screening multi-plot **Regulation (EU) 2023/1115 (EUDR)** batches ahead of **EU TRACES NT** submission.

- **100% Browser-RAM Overlap Detector & 1-Click Legacy Datum Shift Tool (Zero Coordinates Uploaded):**
  - Web App: https://trace-guard-eudr.com/
  - Invalid CRS & Legacy Datum Fix Guide: https://trace-guard-eudr.com/eudr-traces-nt-error-crs-not-epsg-4326-wgs84-fix

---

## 1. Overlapping Neighbor Polygons vs. Clean Shared Fence Borders

In 50-to-250-farm smallholder cooperative batches (cocoa, coffee, natural rubber, timber), handheld Garmin/Android perimeter walks routinely drift 10–35 meters across a neighbor's boundary, or two cooperative rows accidentally claim overlapping subsections of the same plantation.

- **Why naive segment-intersection scripts fail on cadastral exports:** Clean GIS cadastre exports (QGIS, ArcGIS, Brazil SICAR/CAR) frequently contain adjacent parcels that **share an exact boundary line or corner vertex** (`0.0000 ha` interior overlap). Treating shared fence lines as intersections floods compliance teams with false alarms.
- **Correct interior-overlap test (implemented in `v1.2.0` of `lint_traces_geojson.py` & `lint_traces_geojson.mjs` and live in [TraceGuard EUDR](https://trace-guard-eudr.com/)):**
  1. Fast bounding-box (`AABB`) exclusion with `1e-6°` (`~11 cm`) tolerance.
  2. Exclude points/endpoints lying within `1.5e-6°` (`~16 cm`) of the neighboring polygon's perimeter segments so shared vertices and collinear fence lines never false-trigger.
  3. Flag strictly interior edge crossings (`cross-product` opposite-side test) and strictly interior point containment (testing centroids, vertices, and edge midpoints).

---

## 2. Legacy Regional Ellipsoid Datum Shifts (`50 m` to `400 m` Offset Risk)

Even when UTM meter coordinates are inverted into decimal degrees, surveys digitized on pre-satellite regional ellipsoids sit **`60 m` to `400 m`** away from true **WGS-84 (`EPSG:4326`)** satellite imagery — pushing clean farms across adjacent gallery forests or protected buffers on EU JRC 2020 (`10 m`) and Global Forest Watch (`30 m`) maps!

| Legacy Regional Datum | Common Origin Countries | Source Ellipsoid (`a`, `1/f`) | Standard Geocentric Shift to `WGS-84` (`ΔX, ΔY, ΔZ`) | Typical Horizontal Offset |
| :--- | :--- | :--- | :--- | :--- |
| **`SAD69`** (`EPSG:4618` / `291xx`) | Brazil (older deeds / pre-SIRGAS 2000) | GRS 1967 Modified (`6378160.0`, `298.25`) | `ΔX = -67.35 m, ΔY = +3.88 m, ΔZ = -38.22 m` *(IBGE)* | **`~65–80 m`** |
| **`Córrego Alegre`** (`EPSG:4225` / `225xx`) | Brazil (historical surveys) | International 1924 (`6378388.0`, `297.0`) | `ΔX = -205.57 m, ΔY = +168.77 m, ΔZ = -4.12 m` *(IBGE)* | **`~260–275 m`** |
| **`PSAD56`** (`EPSG:4248` / `248xx`) | Peru, Colombia, Ecuador, Bolivia, Venezuela | International 1924 (`6378388.0`, `297.0`) | `ΔX = -288.0 m, ΔY = +175.0 m, ΔZ = -376.0 m` *(NIMA mean)* | **`~360–430 m`** |
| **`Arc 1960`** (`EPSG:4210` / `21035–37`) | Kenya, Tanzania, Uganda | Clarke 1880 RGS (`6378249.145`, `293.465`) | `ΔX = -160.0 m, ΔY = -6.0 m, ΔZ = -302.0 m` *(NIMA mean)* | **`~300–345 m`** |
| **`Adindan`** (`EPSG:4201` / `2013x`) | Ethiopia, Sudan | Clarke 1880 RGS (`6378249.145`, `293.465`) | `ΔX = -166.0 m, ΔY = -15.0 m, ΔZ = +204.0 m` *(NIMA mean)* | **`~220–265 m`** |

**[TraceGuard EUDR](https://trace-guard-eudr.com/)** automatically detects `.prj` / CRS declarations for `SAD69`, `Córrego Alegre`, `PSAD56`, `Arc 1960`, and `Adindan`, provides a **1-click 3-parameter ECEF geocentric datum shift** in browser RAM (locked against double-shifting), and renders the pre-shift red dashed outline beside the shifted green `WGS-84` border over satellite imagery so operators can verify road and field alignment visually.
