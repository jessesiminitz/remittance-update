"""Load World Bank WDI data into a clean long-format panel.

Raw API JSON files provide the baseline. When present, the tracked economic
data server export overlays provider-native observations so refreshes are
reviewable and reproducible without rewriting the raw source archives.
"""
import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"
ECONOMIC_EXPORT = (
    Path(__file__).resolve().parents[1] / "data" / "economic_data" / "worldbank_observations.csv"
)

INDICATORS = {
    "BX.TRF.PWKR.CD.DT": "remit_inflow_usd",
    "BM.TRF.PWKR.CD.DT": "remit_outflow_usd",
    "NY.GNP.PCAP.PP.CD": "gni_pc_ppp_current_usd",
    "NY.GNP.PCAP.PP.KD": "gni_pc_ppp_constant_usd",
}


def real_country_codes() -> set[str]:
    d = json.loads((RAW / "wdi_countries.json").read_text())
    return {c["id"] for c in d[1] if c["region"]["id"] != "NA"}


def load_indicator(code: str) -> pd.DataFrame:
    d = json.loads((RAW / f"wdi_{code}.json").read_text())
    rows = [
        {
            "iso3": r["countryiso3code"],
            "country": r["country"]["value"],
            "year": int(r["date"]),
            "value": r["value"],
        }
        for r in d[1]
        if r["countryiso3code"]
    ]
    return pd.DataFrame(rows)


def load_economic_export(path: Path = ECONOMIC_EXPORT) -> pd.DataFrame:
    """Load a flattened economic-data server export into indicator columns."""
    columns = ["source", "series_id", "reference_period", "value", "fetched_at"]
    if not path.exists():
        return pd.DataFrame()
    exported = pd.read_csv(path)
    missing = set(columns) - set(exported.columns)
    if missing:
        raise ValueError(f"Economic-data export is missing columns: {sorted(missing)}")
    if not (exported["source"] == "worldbank").all():
        raise ValueError("Economic-data export contains a non-World Bank source")

    identifiers = exported["series_id"].str.extract(r"^(?P<iso3>[A-Z]{3}):(?P<indicator>.+)$")
    if identifiers.isna().any().any():
        raise ValueError("Economic-data export contains invalid series_id values")
    exported = pd.concat([exported, identifiers], axis=1)
    unknown = set(exported["indicator"]) - set(INDICATORS)
    if unknown:
        raise ValueError(f"Economic-data export contains unknown indicators: {sorted(unknown)}")
    exported["value"] = pd.to_numeric(exported["value"], errors="raise")
    if exported["value"].isna().any():
        raise ValueError("Economic-data export contains null values")
    exported["year"] = pd.to_datetime(exported["reference_period"], errors="raise").dt.year
    pd.to_datetime(exported["fetched_at"], errors="raise", utc=True)
    if exported.duplicated(["iso3", "year", "indicator"]).any():
        raise ValueError("Economic-data export contains duplicate observations")
    return exported.pivot(index=["iso3", "year"], columns="indicator", values="value").rename(columns=INDICATORS)


def build_panel(export_path: Path = ECONOMIC_EXPORT) -> pd.DataFrame:
    valid = real_country_codes()
    frames = []
    for code, name in INDICATORS.items():
        df = load_indicator(code)
        df = df[df["iso3"].isin(valid)].copy()
        df = df.rename(columns={"value": name}).drop(columns=["country"])
        frames.append(df.set_index(["iso3", "year"]))
    panel = pd.concat(frames, axis=1)

    export = load_economic_export(export_path)
    if not export.empty:
        export = export[export.index.get_level_values("iso3").isin(valid)]
        panel = export.combine_first(panel)
    panel = panel.reset_index()

    country_data = json.loads((RAW / "wdi_countries.json").read_text())[1]
    names = pd.DataFrame(
        [(c["id"], c["name"]) for c in country_data if c["region"]["id"] != "NA"],
        columns=["iso3", "country"],
    )
    panel = panel.merge(names, on="iso3", how="left")
    return panel


if __name__ == "__main__":
    panel = build_panel()
    INTERIM.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(INTERIM / "wdi_panel.parquet", index=False)
    print(panel.shape)
    print(panel.head())

    print("\nCoverage by year (non-null counts):")
    cov = panel.groupby("year")[list(INDICATORS.values())].apply(lambda x: x.notna().sum())
    print(cov.loc[2000:2025])
