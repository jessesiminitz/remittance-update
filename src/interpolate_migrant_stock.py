"""Turn the sparse 5-yearly (4-yearly for 2020->2024) UN DESA migrant stock
vintages into a complete annual panel, 2000-2025.

- Years between two known vintages: linear interpolation.
- 2025 (one year past the last vintage, 2024): linear extrapolation using the
  2020->2024 slope, floored at zero.
"""
from pathlib import Path

import numpy as np
import pandas as pd

INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"
VINTAGE_YEARS = [1990, 1995, 2000, 2005, 2010, 2015, 2020, 2024]
TARGET_YEARS = list(range(2000, 2026))


def build_annual_panel() -> pd.DataFrame:
    panel = pd.read_parquet(INTERIM / "migrant_stock_panel.parquet")

    wide = panel.pivot_table(
        index=["dest_iso3", "orig_iso3"], columns="year", values="migrant_stock", fill_value=0
    )
    for y in VINTAGE_YEARS:
        if y not in wide.columns:
            wide[y] = 0
    wide = wide[VINTAGE_YEARS]

    full_years = sorted(set(VINTAGE_YEARS) | set(TARGET_YEARS))
    wide = wide.reindex(columns=full_years)
    wide = wide.interpolate(method="index", axis=1, limit_area="inside")

    slope = (wide[2024] - wide[2020]) / (2024 - 2020)
    wide[2025] = (wide[2024] + slope).clip(lower=0)

    wide = wide[TARGET_YEARS].round(0)
    long = wide.stack().rename("migrant_stock").reset_index()
    long = long[long["migrant_stock"] > 0]
    return long


if __name__ == "__main__":
    annual = build_annual_panel()
    annual.to_parquet(INTERIM / "migrant_stock_annual.parquet", index=False)
    print(annual.shape)
    print(annual.groupby("year").size())
    print(annual.groupby("year")["migrant_stock"].sum())
