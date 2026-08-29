# Bilateral Remittance Matrix, Reconstructed 2000-2025

KNOMAD (the World Bank-hosted Global Knowledge Partnership on Migration and
Development) published an annual **Bilateral Remittance Matrix** estimating,
for every host-home country pair, how much migrants in the host country send
back to the home country. KNOMAD was wound down in 2024 and its last matrix
covers **2021**. This project reconstructs the matrix for **every year from
2000 to 2025** using KNOMAD's own published methodology, run on updated
underlying data (including UN DESA's 2024 migrant stock release), and
validates the reconstruction against the actual published 2021 matrix.

## Methodology

Reproduces Ratha & Shaw (2007), "South-South Migration and Remittances,"
which is the method KNOMAD itself cites. For home country *i* and host
country *j*:

```
weight(j, i) = migrant_stock(j, i) * gni_pc_ppp(j) * min(gni_pc_ppp(i) / gni_pc_ppp(j), 1)
```

Weights are normalized across all hosts *j* for a fixed home country *i* and
multiplied by *i*'s known total remittance inflow, so each home country's
row reproduces its actual (or gap-filled) reported inflow total exactly.
Three corridor pairs are forced to zero per KNOMAD's published notes
regardless of the formula: India-Pakistan, Lebanon-Israel, Armenia-Azerbaijan
(both directions each).

Home countries with no usable migrant-stock/income weights have their total
inflow parked under `UNALLOCATED`, mirroring how the published matrix
implicitly handles missing data.

## Data sources

| Input | Source | Notes |
|---|---|---|
| Bilateral migrant stock | UN DESA *International Migrant Stock*, 2020 and 2024 revisions (`Table 1`, both sexes) | Vintages: 1990/95/2000/05/10/15/20/24. Linearly interpolated for in-between years; 2025 extrapolated from the 2020->2024 slope. |
| GNI per capita, PPP | World Bank WDI `NY.GNP.PCAP.PP.CD`, via API | Annual, 2000-2025. Gaps interpolated/extrapolated (see below). |
| Total remittance inflows | World Bank WDI `BX.TRF.PWKR.CD.DT`, via API | Same gap-filling. This is the constraint each home country's row is normalized to. |
| Total remittance outflows | World Bank WDI `BM.TRF.PWKR.CD.DT`, via API | Downloaded for future cross-validation; not currently used in the allocation formula (KNOMAD's own method is inflow-driven only). |
| Published 2021 matrix (ground truth) | KNOMAD Bilateral Remittance Matrix, Dec 2022 vintage | Used only for validation, `data/raw/bilateral_remittance_matrix_2021.xlsx`. |

Country-name-to-ISO3 matching for the published matrix uses WDI's official
names plus a manual override table (`NAME_OVERRIDES` in
`src/load_published_2021.py`) for KNOMAD's non-standard naming (e.g. "Korea,
Rep.", "Turkiye" vs "Turkey").

### Gap-filling rule (WDI series)

Per country per variable: interior gaps are linearly interpolated; trailing
gaps (including most of 2025, which is still being reported) are extrapolated
using the compound annual growth rate over the last consecutive run of up to
3 points. The rate is capped at +/-20% and applied for at most 3 years; later
years carry the last estimate forward. Leading gaps (country didn't report
yet / didn't exist) are left blank rather than backfilled. Every filled cell
is flagged in a companion `*_estimated` boolean column in
`data/interim/wdi_panel_filled.parquet`.

## Validation against the published 2021 matrix

Run `src/validate_2021.py`. Headline results:

- Corridor-level Pearson correlation: **0.963**
- Total flows: our reconstruction **$728.4B** vs published **$781.1B** (**93.3%** of published total)
- Country-total (amount received) correlation: **0.957**
- Full corridor-by-corridor diffs: `data/output/validation_2021_corridors.csv`
- Country-level diffs: `data/output/validation_2021_by_country.csv`

Known sources of remaining divergence (largest gaps are in these corridors):
USA-China and Hong Kong-China (our migrant-stock vintage differs from
whatever KNOMAD used), and a handful of corridors where KNOMAD applies
additional undocumented adjustments beyond the three named political-zero
pairs. These are estimation-methodology gaps inherent to reconstructing a
black-box process from published notes, not bugs in the pipeline logic.

## Outputs (`data/output/`)

- `bilateral_matrix_2000_2025.parquet` -- full panel: `host_iso3, home_iso3, year, remit_est_usd` (plus `UNALLOCATED` host rows)
- `bilateral_matrix_2000_2025.csv` -- the same panel with country names and whole-dollar values
- `country_received_2000_2025.csv` -- total received per home country per year
- `country_sent_2000_2025.csv` -- total sent per host country per year
- `yearly_summary_2000_2025.csv` -- global totals, % unallocated, corridor counts by year
- `validation_2021_corridors.csv`, `validation_2021_by_country.csv` -- comparison vs published 2021

## Known limitations

- **2024/2025 migrant-stock coverage is narrower.** UN DESA's 2024 vintage
  reports explicit bilateral cells for fewer country pairs (~9.3K) than
  earlier vintages (~12.3K), so corridor counts drop noticeably for 2024-2025
  even though country-level totals stay pinned to reported inflows.
- **2025 relies heavily on extrapolation.** As of this run, well under half
  of countries had 2025 remittance-inflow data in WDI; the rest are
  CAGR-extrapolated (flagged in `wdi_panel_filled.parquet`).
- **World total from bilateral pairs undercounts** the UN's own published
  world migrant total (our summed pairs come in ~7% under UN DESA's reported
  304M for 2024), because migrants with "unknown"/unmatched origin
  aggregates are dropped rather than allocated.
- Outward (sent) remittance totals were downloaded but are not yet
  cross-validated against the column sums of the reconstructed matrix --
  a natural next check.
- No informal-channel adjustment, second-generation-migrant adjustment, or
  other qualitative caveats KNOMAD lists in its own methodology notes are
  modeled here; they weren't quantified in the source documentation either.

## Reproducing

```
cd ~/remittance-update
source .venv/bin/activate
python3 src/load_wdi.py                # build data/interim/wdi_panel.parquet
python3 src/fill_wdi_gaps.py            # -> wdi_panel_filled.parquet
python3 src/load_migrant_stock.py       # parse UN DESA vintages
python3 src/interpolate_migrant_stock.py  # -> migrant_stock_annual.parquet
python3 src/load_published_2021.py      # parse ground-truth 2021 matrix
python3 src/validate_2021.py            # corridor-level validation report
python3 src/generate_all_years.py       # full 2000-2025 matrix + summaries
```

To refresh WDI inputs through the economic-data server, flatten `get_series`
responses into a CSV with `source, series_id, reference_period, value,
fetched_at`, then run:

```
python3 src/import_economic_data.py path/to/economic_data_export.csv
python3 src/load_wdi.py
```

The validated export is stored at
`data/economic_data/worldbank_observations.csv` and takes precedence over the
archived WDI JSON values. This makes the exact server observations used for a
refresh reviewable and repeatable.

Raw source files live in `data/raw/` (downloaded from World Bank WDI API,
UN DESA, and the Wayback Machine mirror of KNOMAD's now-delinked files since
the live knomad.org site no longer serves them post-shutdown).

## Dashboard

The standalone HTML dashboard compares the reconstruction with the last
official 2021 release, ranks sending and receiving countries, provides a
year-selectable regional Sankey, and charts global remittances in dollars and
as a share of world GDP. Plotly and the compact chart data are embedded in the
HTML, so the finished dashboard needs neither a server nor an internet
connection.

The Sankey uses fourteen nodes: seven sending regions and seven receiving
regions. Each regional node names its two largest economies, ranked by 2024
nominal GDP, without splitting those countries into additional nodes.

```
python3 -m pip install -r requirements.txt
python3 dashboard/build_html.py
```

Then open `dashboard/remittance_dashboard.html` in a browser.

The GDP denominator and country-region classifications used by the dashboard
are tracked in `data/dashboard/`.
