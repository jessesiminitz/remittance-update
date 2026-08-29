"""Data preparation helpers for the remittance dashboard."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
UNALLOCATED = "UNALLOCATED"

REGION_COLORS = {
    "East Asia & Pacific": "#2563EB",
    "Europe & Central Asia": "#7C3AED",
    "South America & LATAM": "#DB2777",
    "MENA": "#EA580C",
    "North America": "#0891B2",
    "South & Southeast Asia": "#16A34A",
    "Sub-Saharan Africa": "#CA8A04",
    "Unclassified": "#64748B",
}

SOUTHEAST_ASIA = {
    "BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM",
}
SOUTH_ASIA = {"AFG", "BGD", "BTN", "IND", "MDV", "NPL", "PAK", "LKA"}


def macro_region(iso3: str, world_bank_region: str) -> str:
    """Map World Bank classifications into the dashboard's seven macro-regions."""
    if iso3 in SOUTH_ASIA | SOUTHEAST_ASIA:
        return "South & Southeast Asia"
    mapping = {
        "East Asia & Pacific": "East Asia & Pacific",
        "Europe & Central Asia": "Europe & Central Asia",
        "Latin America & Caribbean": "South America & LATAM",
        "Middle East, North Africa, Afghanistan & Pakistan": "MENA",
        "North America": "North America",
        "South Asia": "South & Southeast Asia",
        "Sub-Saharan Africa": "Sub-Saharan Africa",
    }
    return mapping.get(world_bank_region, "Unclassified")


def load_dashboard_data(root: Path = ROOT) -> dict[str, pd.DataFrame]:
    output = root / "data" / "output"
    dashboard = root / "data" / "dashboard"
    countries = pd.read_csv(dashboard / "country_regions.csv")
    countries["region"] = countries["region"].str.strip()
    countries["world_bank_region"] = countries["region"]
    countries["region"] = [
        macro_region(iso3, region)
        for iso3, region in zip(countries["iso3"], countries["world_bank_region"])
    ]
    return {
        "panel": pd.read_parquet(output / "bilateral_matrix_2000_2025.parquet"),
        "received": pd.read_csv(output / "country_received_2000_2025.csv"),
        "sent": pd.read_csv(output / "country_sent_2000_2025.csv"),
        "yearly": pd.read_csv(output / "yearly_summary_2000_2025.csv"),
        "validation": pd.read_csv(output / "validation_2021_corridors.csv"),
        "countries": countries,
        "country_gdp": pd.read_csv(dashboard / "country_gdp_2024.csv"),
        "gdp": pd.read_csv(dashboard / "world_gdp.csv"),
    }


def country_lookup(countries: pd.DataFrame) -> pd.DataFrame:
    return countries.drop_duplicates("iso3").set_index("iso3")[["country", "region"]]


def official_comparison(validation: pd.DataFrame, countries: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    lookup = country_lookup(countries)
    comparison = validation.copy()
    comparison[["remit_musd_ours", "remit_musd_published"]] = comparison[
        ["remit_musd_ours", "remit_musd_published"]
    ].fillna(0)
    comparison["difference_musd"] = comparison["remit_musd_ours"] - comparison["remit_musd_published"]
    comparison["abs_difference_musd"] = comparison["difference_musd"].abs()
    comparison["host_country"] = comparison["host_iso3"].map(lookup["country"]).fillna(comparison["host_iso3"])
    comparison["home_country"] = comparison["home_iso3"].map(lookup["country"]).fillna(comparison["home_iso3"])
    comparison["corridor"] = comparison["host_country"] + " → " + comparison["home_country"]

    totals = {
        "ours_musd": comparison["remit_musd_ours"].sum(),
        "official_musd": comparison["remit_musd_published"].sum(),
        "correlation": comparison[["remit_musd_ours", "remit_musd_published"]].corr().iloc[0, 1],
    }
    totals["difference_musd"] = totals["ours_musd"] - totals["official_musd"]
    totals["difference_pct"] = totals["difference_musd"] / totals["official_musd"] * 100
    return comparison, totals


def country_rankings(
    received: pd.DataFrame,
    sent: pd.DataFrame,
    countries: pd.DataFrame,
    year: int,
    limit: int = 12,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    lookup = country_lookup(countries)
    receivers = received[received["year"] == year].nlargest(limit, "total_received_usd").copy()
    senders = sent[sent["year"] == year].nlargest(limit, "total_sent_usd").copy()
    receivers["country"] = receivers["home_iso3"].map(lookup["country"]).fillna(receivers["home_iso3"])
    senders["country"] = senders["host_iso3"].map(lookup["country"]).fillna(senders["host_iso3"])
    receivers["region"] = receivers["home_iso3"].map(lookup["region"]).fillna("Unclassified")
    senders["region"] = senders["host_iso3"].map(lookup["region"]).fillna("Unclassified")
    return senders, receivers


def _rgba(hex_color: str, alpha: float) -> str:
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return f"rgba({red},{green},{blue},{alpha})"


def _short_country_name(country: str) -> str:
    return {
        "United States": "U.S.",
        "United Kingdom": "U.K.",
        "United Arab Emirates": "UAE",
    }.get(country, country)


def build_sankey(
    panel: pd.DataFrame,
    countries: pd.DataFrame,
    country_gdp: pd.DataFrame,
    year: int,
    economies_per_region: int = 2,
) -> dict:
    """Aggregate flows into seven nodes per side and annotate regional GDP leaders."""
    lookup = country_lookup(countries)
    flows = panel[
        (panel["year"] == year)
        & (panel["host_iso3"] != UNALLOCATED)
        & (panel["remit_est_usd"] > 0)
    ].copy()
    if flows.empty:
        raise ValueError(f"No allocated remittance flows are available for {year}")

    economy_rank = country_gdp[["iso3", "gdp_current_usd"]].merge(
        countries[["iso3", "country", "region"]].drop_duplicates("iso3"), on="iso3", how="left"
    ).dropna(subset=["region", "gdp_current_usd"])
    leader_rows = (
        economy_rank.sort_values("gdp_current_usd", ascending=False)
        .groupby("region", sort=False)
        .head(economies_per_region)
    )
    leaders_by_region = (
        leader_rows.groupby("region")["country"]
        .apply(lambda values: " · ".join(_short_country_name(value) for value in values))
        .to_dict()
    )

    flows["source_region"] = flows["host_iso3"].map(lookup["region"]).fillna("Unclassified")
    flows["target_region"] = flows["home_iso3"].map(lookup["region"]).fillna("Unclassified")

    flows["source_key"] = "S:" + flows["source_region"]
    flows["target_key"] = "T:" + flows["target_region"]
    flows["source_label"] = flows["source_region"].map(
        lambda region: f"{region}<br>{leaders_by_region.get(region, '')}"
    )
    flows["target_label"] = flows["target_region"].map(
        lambda region: f"{region}<br>{leaders_by_region.get(region, '')}"
    )

    links = (
        flows.groupby(
            ["source_key", "source_label", "source_region", "target_key", "target_label", "target_region"],
            as_index=False,
        )["remit_est_usd"]
        .sum()
        .sort_values("remit_est_usd", ascending=False)
    )
    source_nodes = links[["source_key", "source_label", "source_region"]].drop_duplicates().rename(
        columns={"source_key": "key", "source_label": "label", "source_region": "region"}
    )
    source_nodes["side"] = "Sender"
    target_nodes = links[["target_key", "target_label", "target_region"]].drop_duplicates().rename(
        columns={"target_key": "key", "target_label": "label", "target_region": "region"}
    )
    target_nodes["side"] = "Receiver"
    nodes = pd.concat([source_nodes, target_nodes], ignore_index=True)
    nodes["leaders"] = nodes["region"].map(leaders_by_region).fillna("Not available")
    node_index = {key: index for index, key in enumerate(nodes["key"])}

    return {
        "labels": nodes["label"].tolist(),
        "node_colors": nodes["region"].map(REGION_COLORS).fillna(REGION_COLORS["Unclassified"]).tolist(),
        "node_regions": nodes["region"].tolist(),
        "node_sides": nodes["side"].tolist(),
        "node_leaders": nodes["leaders"].tolist(),
        "node_x": [0.01 if side == "Sender" else 0.99 for side in nodes["side"]],
        "sources": links["source_key"].map(node_index).tolist(),
        "targets": links["target_key"].map(node_index).tolist(),
        "values": links["remit_est_usd"].tolist(),
        "link_colors": links["source_region"].map(REGION_COLORS).fillna(REGION_COLORS["Unclassified"]).map(
            lambda color: _rgba(color, 0.24)
        ).tolist(),
        "links": links,
        "leaders_by_region": leaders_by_region,
    }


def global_trend(yearly: pd.DataFrame, gdp: pd.DataFrame) -> pd.DataFrame:
    trend = yearly.merge(gdp[["year", "world_gdp_current_usd"]], on="year", how="left").sort_values("year")
    trend["remittance_billions"] = trend["total_remit_usd"] / 1e9
    trend["remittance_pct_world_gdp"] = trend["total_remit_usd"] / trend["world_gdp_current_usd"] * 100
    trend["year_over_year_pct"] = trend["total_remit_usd"].pct_change() * 100
    return trend
