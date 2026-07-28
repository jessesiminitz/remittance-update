"""Fill gaps in the WDI panel (remittance inflows/outflows, GNI per capita PPP).

Rule, applied per country per variable, on the 2000-2025 annual series:
  - Interior gaps: linear interpolation between the two nearest known points.
  - Trailing gaps (including 2025 for most countries): extrapolate using the
    compound annual growth rate observed over the last available run of up to
    3 known points, floored at zero. Falls back to flat carry-forward if only
    one prior point exists.
  - Leading gaps are left as NaN (country/series did not exist yet).
"""
from pathlib import Path

import numpy as np
import pandas as pd

INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"
YEARS = list(range(2000, 2026))
VARS = ["remit_inflow_usd", "remit_outflow_usd", "gni_pc_ppp_current_usd"]


def _fill_series(s: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (filled_values, was_estimated_flag) for one country x variable series indexed by year."""
    s = s.reindex(YEARS)
    known = s.notna()
    if known.sum() == 0:
        return s, pd.Series(False, index=YEARS)

    filled = s.interpolate(method="index", limit_area="inside")

    first_known, last_known = known[known].index.min(), known[known].index.max()
    if last_known < YEARS[-1]:
        tail_known = s.loc[:last_known].dropna()
        recent = tail_known.tail(3)
        if len(recent) >= 2 and recent.iloc[0] > 0:
            n_periods = recent.index[-1] - recent.index[0]
            cagr = (recent.iloc[-1] / recent.iloc[0]) ** (1 / n_periods) - 1 if n_periods > 0 else 0.0
        else:
            cagr = 0.0
        last_val = tail_known.iloc[-1]
        for y in range(last_known + 1, YEARS[-1] + 1):
            last_val = max(last_val * (1 + cagr), 0.0)
            filled.loc[y] = last_val

    estimated = filled.notna() & ~known
    return filled, estimated


def fill_panel() -> pd.DataFrame:
    panel = pd.read_parquet(INTERIM / "wdi_panel.parquet")
    panel = panel[panel["year"].between(2000, 2025)]

    out_frames = []
    for iso3, grp in panel.groupby("iso3"):
        grp = grp.set_index("year")
        row = {"iso3": iso3, "country": grp["country"].iloc[0]}
        cols = {"year": YEARS}
        for var in VARS:
            filled, estimated = _fill_series(grp[var])
            cols[var] = filled.values
            cols[f"{var}_estimated"] = estimated.values
        df = pd.DataFrame(cols)
        df["iso3"] = iso3
        df["country"] = row["country"]
        out_frames.append(df)

    return pd.concat(out_frames, ignore_index=True)


if __name__ == "__main__":
    filled = fill_panel()
    filled.to_parquet(INTERIM / "wdi_panel_filled.parquet", index=False)
    print(filled.shape)
    cov = filled.groupby("year")[VARS].apply(lambda x: x.notna().sum())
    print(cov)
    est_share = filled.groupby("year")[[f"{v}_estimated" for v in VARS]].mean()
    print("\nShare of values that are interpolated/extrapolated, by year:")
    print(est_share.round(2))
