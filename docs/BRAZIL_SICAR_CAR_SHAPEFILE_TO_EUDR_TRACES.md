# Convert Brazil SICAR / CAR ESRI Shapefile (`.zip`) to EUDR EU TRACES NT GeoJSON (EN / PT-BR)

Technical specification guide for Brazilian exporters, cooperatives, trading houses, and European importers converting **SICAR / CAR (Cadastro Ambiental Rural)** `.zip` ESRI Shapefiles (`AREA_IMOVEL`, talhões produtivos, `RESERVA_LEGAL`, `APP`) into **EU TRACES NT EUDR GeoJSON Specification v1.5** (`EPSG:4326` WGS-84, 6 decimals).

- **100% Browser-RAM SICAR/CAR `.zip` Shapefile Converter (Zero Coordinates Uploaded):**
  - Português (PT-BR): https://trace-guard-eudr.com/pt-conversor-geojson-eudr-sicar-car-sirgas-2000-brasil
  - English (UTM / SIRGAS / Shapefile): https://trace-guard-eudr.com/convert-utm-sirgas-shapefile-to-eudr-wgs84-geojson
  - Free Origin Supplier Pre-Check (`€0`, Portuguese UI): https://trace-guard-eudr.com/?ref=supplier&lang=pt

---

## 1. Four Reasons Raw Brazil SICAR / CAR Shapefiles Fail in EU TRACES NT

### A. Projected `SIRGAS 2000 / UTM Zone 18S–25S` Meters (`EPSG:31978–31985`)
Agronomists and state environmental registries frequently export `.shp` + `.prj` files in projected UTM meters (`Easting` ~ `200,000–800,000 m`, `Northing` ~ `7,000,000–9,900,000 m`) rather than unprojected decimal degrees (`EPSG:4326`). EU TRACES NT immediately rejects any coordinate outside `[-180..180, -90..90]`.

- **Note on `SIRGAS 2000` (`EPSG:4674`) vs. `WGS-84` (`EPSG:4326`):** Horizontal difference between `SIRGAS 2000` and `WGS-84` is negligible (`< 0.1 m`, sub-6-decimal precision), so inverse Transverse Mercator reprojection from `SIRGAS 2000 / UTM Zone 18S–25S` directly produces sub-meter `EPSG:4326` coordinates.
- **CRITICAL Datum Warning — Legacy `SAD69` (`EPSG:4618` / `EPSG:29191–29195`) & `Córrego Alegre`:** Older Brazilian deeds digitized in `SAD69` are shifted **`50 m to 90+ m`** relative to `WGS-84` / `SIRGAS 2000`. Failing to apply the IBGE datum shift (`ΔX = -67.35 m, ΔY = +3.88 m, ΔZ = -38.22 m`) can push a clean coffee or soya field boundary across an adjacent **Reserva Legal** or **APP** river buffer on EU JRC 2020 / Global Forest Watch satellite maps!

### B. Interior Polygon Holes (`Reserva Legal` / `APP` Enclaves) Forbidden by TRACES v1.5
When a farm production plot (`talhão`) surrounds an unharvested **APP** spring, riparian forest strip, or **Reserva Legal** enclave, QGIS/ArcGIS exports a valid RFC 7946 `Polygon` containing `coordinates[0]` (exterior ring) and `coordinates[1..N]` (interior holes).
- **EU TRACES NT v1.5 rejects interior holes.**
- **Never blindly delete the hole ring:** Stripping `coordinates[1..N]` without splitting the outer polygon falsely declares protected native forest inside your harvested production area — triggering false Global Forest Watch (`2021–2025`) or EU JRC (`2020`) canopy-overlap flags during customs risk checks.
- **Correct Fix:** Split the doughnut polygon along a clean half-plane cut through the enclave into two non-overlapping, hole-free `Polygon` features so `sum(Area)` equals the true net harvested area ([automated in browser RAM](https://trace-guard-eudr.com/eudr-traces-nt-error-interior-hole-ring-fix)).

### C. Property Boundary (`AREA_IMOVEL`) vs. Actual Commodity Production Plot (`Talhão`)
Under **Regulation (EU) 2023/1115 Article 9(1)(d)**, operators must submit the geolocation of the **plots of land where the relevant commodity was produced**. Submitting an entire `2,500 ha` `AREA_IMOVEL` perimeter that includes selective logging, pasture clearing, or fire scars outside the actual `80 ha` soya/coffee talhão creates avoidable Article 10/11 mitigation blocks.

### D. MultiPolygon Shapes, 3D `PolygonZ`, & Non-ASCII `.dbf` Producer Names
ESRI Shapefiles use **clockwise** exterior ring winding (the exact opposite of GeoJSON RFC 7946 **counter-clockwise** exterior winding), often pack disconnected talhões into a single multi-part Shape record, or encode `.dbf` attributes (`Fazenda São João`) in `ISO-8859-1` / `CP1252` rather than `UTF-8`.

---

## 2. Brazilian Commodity Scope Update (Reg. 2025/2650 & Delegated Reg. 2026/2102)

| Brazilian Export Commodity | HS / CN Heading | EUDR Status & Wave 1 Enforcement Date |
| :--- | :--- | :--- |
| **Green & Roasted Coffee** | `0901` | **In Scope — Dec 30, 2026** (Large & Medium EU importers; `C716` DDS required) |
| **Soluble / Instant Coffee** | `2101 11 00` | **Phased In Dec 30, 2027** under Delegated Reg. (EU) 2026/2102 |
| **Soya Beans, Meal & Oil** | `1201`, `1507`, `2304` | **In Scope — Dec 30, 2026** *(Exception: `1201 10 00` soya beans for sowing removed Sept 18, 2026)* |
| **Wood, Pulp, Paper & Furniture** | `Ch. 44, 47, 48, 94` | **In Scope — Dec 30, 2026** *(All legacy EUTR timber importers require `C716` from Dec 30, 2026; Ch. 49 printed books exempt)* |
| **Fresh & Frozen Beef** | `0201`, `0202` | **In Scope — Dec 30, 2026** *(Cattle establishments may use `Point` geolocation per Art. 9(1)(d); frozen tongues `ex 0206 21 00` phase in Dec 30, 2027)* |
| **Raw Cattle Hides & Leather (Wet-Blue / Crust)** | `4101`, `4104`, `4107` | **EXEMPT (Removed Sept 18, 2026)** under Delegated Reg. (EU) 2026/2102 — zero TRACES DDS required |
| **Cocoa Beans, Paste, Butter & Powder** | `1801–1806` | **In Scope — Dec 30, 2026** |

---

## 3. Resumo em Português (PT-BR) — Como Converter Shapefile CAR / SICAR para GeoJSON EUDR

1. **Não envie o polígono bruto `AREA_IMOVEL` se houver áreas não produtivas com supressão vegetal pós-2020:** Exporte preferencialmente os **talhões efetivos de produção** (café, soja, cacau, madeira plantada/manejo ou estabelecimentos pecuários).
2. **Converta `.zip` Shapefile (`SIRGAS 2000 UTM` ou `WGS-84`) 100% no navegador (sem upload):**
   - Acesse **https://trace-guard-eudr.com/?ref=supplier&lang=pt**
   - Arraste o arquivo `.zip` do Shapefile (contendo `.shp` + `.dbf` + `.prj`), planilha `.xlsx` ou `.kmz` do Google Earth.
   - O navegador converte automaticamente `SIRGAS 2000 UTM` para `EPSG:4326` (6 casas decimais), corrige a orientação dos vértices (`CCW`), alerta sobre `SAD69` e divide buracos internos (`APP` / `Reserva Legal`) sem inflar a área declarada.
