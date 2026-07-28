"""Reconstruct the bilateral remittance matrix for a given year using the
Ratha & Shaw (2007) methodology used by KNOMAD's Bilateral Remittance Matrix:

For home country i (remittance receiver) and host country j (remittance
sender), weight the allocation of i's total inward remittances across all
hosts j by:

    w(j, i) = M(j, i) * y(j) * min(y(i) / y(j), 1)

  M(j, i)  = migrant stock: people born in i residing in j
  y(j)     = host country j's GNI per capita, PPP  (proxy for what a migrant
             there can afford to send)
  min(y_i/y_j, 1) = cost-of-living / relative-income adjustment -- once the
             home country is as rich or richer than the host, the adjustment
             is capped at 1

Weights are normalized within each home country i and multiplied by i's
known total remittance inflow, so row-home totals reproduce the WDI-reported
(or gap-filled) inflow figure exactly whenever any weight is available.
Home countries with no usable weights get their total inflow parked in an
"UNALLOCATED" host bucket, mirroring how the published matrix behaves when
migrant-stock or income data is missing.
"""
from pathlib import Path

import pandas as pd

INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"
UNALLOCATED = "UNALLOCATED"

# KNOMAD's published methodology note: these corridors are forced to zero
# "given the political economy situations," regardless of migrant stock /
# income data. Replicated here so excluded hosts don't absorb weight for
# these home countries.
ZEROED_CORRIDORS = {
    ("PAK", "IND"), ("IND", "PAK"),
    ("ISR", "LBN"), ("LBN", "ISR"),
    ("ARM", "AZE"), ("AZE", "ARM"),
}


def build_matrix_for_year(year: int, migrant_stock: pd.DataFrame, wdi: pd.DataFrame) -> pd.DataFrame:
    ms = migrant_stock[migrant_stock["year"] == year][["dest_iso3", "orig_iso3", "migrant_stock"]].rename(
        columns={"dest_iso3": "host_iso3", "orig_iso3": "home_iso3"}
    )
    ms = ms[~ms.apply(lambda r: (r["host_iso3"], r["home_iso3"]) in ZEROED_CORRIDORS, axis=1)]

    wdi_y = wdi[wdi["year"] == year][["iso3", "remit_inflow_usd", "gni_pc_ppp_current_usd"]]
    income = wdi_y.set_index("iso3")["gni_pc_ppp_current_usd"]
    inflow = wdi_y.set_index("iso3")["remit_inflow_usd"].dropna()

    df = ms.merge(income.rename("y_host"), left_on="host_iso3", right_index=True, how="left")
    df = df.merge(income.rename("y_home"), left_on="home_iso3", right_index=True, how="left")
    df = df.dropna(subset=["y_host", "y_home"])
    df = df[(df["y_host"] > 0) & (df["migrant_stock"] > 0)]

    df["ratio"] = (df["y_home"] / df["y_host"]).clip(upper=1.0)
    df["weight"] = df["migrant_stock"] * df["y_host"] * df["ratio"]
    df = df[df["weight"] > 0]

    weight_sum = df.groupby("home_iso3")["weight"].transform("sum")
    df["share"] = df["weight"] / weight_sum

    df = df.merge(inflow.rename("total_inflow"), left_on="home_iso3", right_index=True, how="inner")
    df["remit_est_usd"] = df["share"] * df["total_inflow"]

    result = df[["host_iso3", "home_iso3", "remit_est_usd"]].copy()

    allocated_homes = set(result["home_iso3"].unique())
    unallocated = inflow[~inflow.index.isin(allocated_homes)]
    if len(unallocated):
        leftover = pd.DataFrame(
            {"host_iso3": UNALLOCATED, "home_iso3": unallocated.index, "remit_est_usd": unallocated.values}
        )
        result = pd.concat([result, leftover], ignore_index=True)

    result["year"] = year
    return result


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    migrant_stock = pd.read_parquet(INTERIM / "migrant_stock_annual.parquet")
    wdi = pd.read_parquet(INTERIM / "wdi_panel_filled.parquet")
    return migrant_stock, wdi


if __name__ == "__main__":
    migrant_stock, wdi = load_inputs()
    m2021 = build_matrix_for_year(2021, migrant_stock, wdi)
    print(m2021.shape)
    print("Total reconstructed 2021 flows (US$):", m2021["remit_est_usd"].sum())
    print("Of which unallocated:", m2021.loc[m2021.host_iso3 == UNALLOCATED, "remit_est_usd"].sum())
