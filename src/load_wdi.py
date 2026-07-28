"""Load raw World Bank WDI API JSON dumps into a clean long-format panel."""
import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"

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


def build_panel() -> pd.DataFrame:
    valid = real_country_codes()
    frames = []
    for code, name in INDICATORS.items():
        df = load_indicator(code)
        df = df[df["iso3"].isin(valid)].copy()
        df = df.rename(columns={"value": name}).drop(columns=["country"])
        frames.append(df.set_index(["iso3", "year"]))
    panel = pd.concat(frames, axis=1).reset_index()

    names = load_indicator("BX.TRF.PWKR.CD.DT")[["iso3", "country"]].drop_duplicates()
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
