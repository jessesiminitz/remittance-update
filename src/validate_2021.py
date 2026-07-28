"""Corridor-level validation: compare our from-scratch reconstruction of the
2021 matrix against KNOMAD's actually-published 2021 matrix."""
from pathlib import Path

import numpy as np
import pandas as pd

from build_matrix import UNALLOCATED, build_matrix_for_year, load_inputs

INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "output"


def main():
    migrant_stock, wdi = load_inputs()
    ours = build_matrix_for_year(2021, migrant_stock, wdi)
    ours = ours[ours["host_iso3"] != UNALLOCATED].copy()
    ours["remit_musd_ours"] = ours["remit_est_usd"] / 1e6

    published = pd.read_parquet(INTERIM / "published_2021_matrix.parquet")

    merged = ours.merge(published, on=["host_iso3", "home_iso3"], how="outer").fillna(0)

    merged["abs_diff_musd"] = (merged["remit_musd_ours"] - merged["remit_musd_published"]).abs()

    corr = merged[["remit_musd_ours", "remit_musd_published"]].corr().iloc[0, 1]
    total_ours = merged["remit_musd_ours"].sum()
    total_pub = merged["remit_musd_published"].sum()
    mae = merged["abs_diff_musd"].mean()
    corridors_both = ((merged["remit_musd_ours"] > 0) & (merged["remit_musd_published"] > 0)).sum()
    corridors_ours_only = ((merged["remit_musd_ours"] > 0) & (merged["remit_musd_published"] == 0)).sum()
    corridors_pub_only = ((merged["remit_musd_ours"] == 0) & (merged["remit_musd_published"] > 0)).sum()

    print(f"Corridor-level Pearson correlation: {corr:.4f}")
    print(f"Total, our reconstruction:  ${total_ours:,.0f} M")
    print(f"Total, published:           ${total_pub:,.0f} M")
    print(f"Total ratio (ours/published): {total_ours/total_pub:.3f}")
    print(f"Mean absolute corridor difference: ${mae:,.2f} M")
    print(f"Corridors present in both: {corridors_both}")
    print(f"Corridors only in ours: {corridors_ours_only}")
    print(f"Corridors only in published: {corridors_pub_only}")

    print("\nTop 15 corridors by published value, ours vs published (US$ M):")
    top = merged.sort_values("remit_musd_published", ascending=False).head(15)
    print(top[["host_iso3", "home_iso3", "remit_musd_published", "remit_musd_ours"]].to_string(index=False))

    print("\nTop 15 largest absolute differences:")
    top_diff = merged.sort_values("abs_diff_musd", ascending=False).head(15)
    print(top_diff[["host_iso3", "home_iso3", "remit_musd_published", "remit_musd_ours", "abs_diff_musd"]].to_string(index=False))

    # Country-total (home country receiving) comparison
    by_home = merged.groupby("home_iso3")[["remit_musd_ours", "remit_musd_published"]].sum()
    by_home["diff_musd"] = by_home["remit_musd_ours"] - by_home["remit_musd_published"]
    by_home["pct_diff"] = np.where(
        by_home["remit_musd_published"] > 0, by_home["diff_musd"] / by_home["remit_musd_published"] * 100, np.nan
    )
    home_corr = by_home[["remit_musd_ours", "remit_musd_published"]].corr().iloc[0, 1]
    print(f"\nCountry-total (receiving) correlation: {home_corr:.4f}")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    merged.to_csv(OUTPUT / "validation_2021_corridors.csv", index=False)
    by_home.sort_values("remit_musd_published", ascending=False).to_csv(OUTPUT / "validation_2021_by_country.csv")
    print("\nSaved detailed comparison to data/output/validation_2021_corridors.csv and validation_2021_by_country.csv")


if __name__ == "__main__":
    main()
