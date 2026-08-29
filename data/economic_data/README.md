# Economic-data server snapshot

This file contains the World Bank observations that can change the model's
2024–2025 outputs:

- `BX.TRF.PWKR.CD.DT`: remittance inflows
- `BM.TRF.PWKR.CD.DT`: remittance outflows
- `NY.GNP.PCAP.PP.CD`: PPP GNI per capita

On 2026-08-28, all 651 country-series combinations were queried through
economic-data server v0.1.0. Every one of the 887 non-null observations
matched the repository's World Bank cache; null-only responses were left absent.
The snapshot records that verified provider-native result and is overlaid by
`src/load_wdi.py`.

The `fetched_at` column is normalized to the completion time of that comparison;
individual server requests completed at slightly different times.
