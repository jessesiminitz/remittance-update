# Project handoff

Updated: 2026-08-29

## Current state

The repository reconstructs annual bilateral remittance flows for 2000–2025,
using the Ratha–Shaw allocation method, updated World Bank economic inputs,
and UN DESA migrant-stock data. The pipeline and all tracked outputs have been
regenerated after a repository review and methodology hardening pass.

The main deliverable is the standalone dashboard at
`dashboard/remittance_dashboard.html`. It is self-contained: Plotly, compact
chart data, and all 2000–2025 views are embedded, so it opens without a server
or internet connection.

## Changes in this update

- Connected and verified the World Bank provider through economic-data server
  v0.1.0. The tracked 2024–2025 snapshot contains 887 provider-native
  observations that matched the existing cache.
- Added a validated economic-data CSV import and overlay path in
  `src/import_economic_data.py` and `src/load_wdi.py`.
- Hardened trailing WDI gap filling: use the latest consecutive run of up to
  three observations, cap annual growth at +/-20%, compound for at most three
  years, then carry forward.
- Corrected `country_received_2000_2025.csv` to include receipts whose sending
  host is `UNALLOCATED`.
- Made `src/generate_all_years.py` regenerate both the Parquet and named CSV
  bilateral matrices together.
- Added automated pipeline, dashboard-data, and standalone-HTML tests.
- Added World Bank country regions, 2024 nominal country GDP, and 2000–2025
  world GDP under `data/dashboard/`.

## Dashboard

Rebuild:

```bash
source .venv/bin/activate
python3 dashboard/build_html.py
```

Open `dashboard/remittance_dashboard.html` directly in a browser.

The dashboard includes:

- comparison with KNOMAD's final official 2021 bilateral release;
- largest sending and receiving countries;
- a year-selectable, region-to-region Sankey;
- global remittances in US dollars and as a percentage of world GDP.

The Sankey has exactly 14 nodes in every year: seven sending-region nodes and
seven receiving-region nodes. Each regional label names its two largest 2024
nominal-GDP economies, but those countries do not create additional nodes.
The custom regions are North America, South America & LATAM, MENA, Europe &
Central Asia, East Asia & Pacific, South & Southeast Asia, and Sub-Saharan
Africa.

## Key results

- 2025 reconstructed global remittances: $979.6B.
- 2025 remittances as a share of world GDP: 0.83%.
- 2021 reconstruction: $728.4B versus $781.1B official.
- 2021 corridor-level Pearson correlation: 0.963.
- Full matrix: 249,658 unique bilateral rows.
- Country receipt output: 4,717 country-year totals, all reconciled to the
  filled WDI inflow panel within floating-point tolerance.

## Verification

Run:

```bash
source .venv/bin/activate
python3 -m unittest discover -s tests -v
python3 -m compileall -q dashboard src tests
git diff --check
```

At handoff, all 13 tests pass. The standalone HTML contains all 26 years,
has no external script tags, and every Sankey year has 14 nodes.

## Full pipeline

```bash
source .venv/bin/activate
python3 src/load_wdi.py
python3 src/fill_wdi_gaps.py
python3 src/load_migrant_stock.py
python3 src/interpolate_migrant_stock.py
python3 src/load_published_2021.py
python3 src/validate_2021.py
python3 src/generate_all_years.py
python3 dashboard/build_html.py
```

To install a flattened economic-data server export before running the WDI
steps:

```bash
python3 src/import_economic_data.py path/to/economic_data_export.csv
```

## Caveats

- Many 2025 country observations remain estimated, though the extrapolation
  rule is now bounded and tested.
- Migrant-stock coverage narrows in 2024–2025, reducing the number of modeled
  corridors.
- The method is inflow-constrained; WDI outflows are present for validation
  but do not constrain the bilateral allocation.
- The published KNOMAD matrix contains undocumented adjustments that the
  reconstruction cannot reproduce exactly.
- `data/raw/` and `data/interim/` remain gitignored; tracked server snapshots,
  final outputs, dashboard inputs, and the standalone dashboard are committed.
