"""Run the Ratha-Shaw allocation for every year 2000-2025 and write out both
the full bilateral panel and country-level (received/sent) summaries."""
from pathlib import Path

import pandas as pd

from build_matrix import UNALLOCATED, build_matrix_for_year, load_inputs

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "output"
YEARS = list(range(2000, 2026))


def build_csv_panel(panel: pd.DataFrame, wdi: pd.DataFrame) -> pd.DataFrame:
    """Add country names and return the stable, human-readable CSV schema."""
    country_names = (
        wdi.dropna(subset=["country"])
        .drop_duplicates("iso3")
        .set_index("iso3")["country"]
        .to_dict()
    )
    csv_panel = panel.copy()
    csv_panel["host_country"] = csv_panel["host_iso3"].map(country_names).fillna("Unallocated")
    csv_panel["home_country"] = csv_panel["home_iso3"].map(country_names)
    if csv_panel["home_country"].isna().any():
        missing = sorted(csv_panel.loc[csv_panel["home_country"].isna(), "home_iso3"].unique())
        raise ValueError(f"Missing country names for home ISO3 codes: {missing}")
    csv_panel["remit_est_usd"] = csv_panel["remit_est_usd"].round().astype("int64")
    return csv_panel[
        ["year", "host_iso3", "host_country", "home_iso3", "home_country", "remit_est_usd"]
    ].sort_values(["year", "host_iso3", "home_iso3"])


def build_country_received(panel: pd.DataFrame) -> pd.DataFrame:
    """Sum all receipts, including amounts whose sending host is unknown."""
    return (
        panel.groupby(["home_iso3", "year"])["remit_est_usd"]
        .sum()
        .reset_index()
        .rename(columns={"remit_est_usd": "total_received_usd"})
    )


def build_country_sent(panel: pd.DataFrame) -> pd.DataFrame:
    """Sum receipts allocated to known sending hosts."""
    return (
        panel[panel.host_iso3 != UNALLOCATED]
        .groupby(["host_iso3", "year"])["remit_est_usd"]
        .sum()
        .reset_index()
        .rename(columns={"remit_est_usd": "total_sent_usd"})
    )


def main():
    migrant_stock, wdi = load_inputs()

    all_years = []
    summary_rows = []
    for year in YEARS:
        m = build_matrix_for_year(year, migrant_stock, wdi)
        all_years.append(m)
        total = m["remit_est_usd"].sum()
        unalloc = m.loc[m.host_iso3 == UNALLOCATED, "remit_est_usd"].sum()
        n_corridors = (m["host_iso3"] != UNALLOCATED).sum()
        summary_rows.append(
            {
                "year": year,
                "total_remit_usd": total,
                "unallocated_usd": unalloc,
                "pct_unallocated": unalloc / total * 100 if total else 0,
                "n_corridors": n_corridors,
            }
        )
        print(f"{year}: total=${total/1e9:,.1f}B  unallocated=${unalloc/1e9:,.2f}B  corridors={n_corridors}")

    panel = pd.concat(all_years, ignore_index=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUTPUT / "bilateral_matrix_2000_2025.parquet", index=False)

    csv_panel = build_csv_panel(panel, wdi)
    csv_panel.to_csv(OUTPUT / "bilateral_matrix_2000_2025.csv", index=False)

    by_home = build_country_received(panel)
    by_home.to_csv(OUTPUT / "country_received_2000_2025.csv", index=False)

    by_host = build_country_sent(panel)
    by_host.to_csv(OUTPUT / "country_sent_2000_2025.csv", index=False)

    summary = pd.DataFrame(summary_rows)
    summary.to_csv(OUTPUT / "yearly_summary_2000_2025.csv", index=False)

    print(f"\nSaved full panel ({panel.shape[0]:,} rows) to Parquet and CSV")
    print("Saved country-level received/sent summaries and yearly_summary_2000_2025.csv")


if __name__ == "__main__":
    main()
