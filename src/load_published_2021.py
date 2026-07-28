"""Parse the published KNOMAD 2021 bilateral remittance matrix (ground truth
for validation) into long format with ISO3 codes.

Sheet layout: row 1 = receiving-country column headers, column A = sending
country (row label), values in millions of current US$.
"""
import difflib
import json
from pathlib import Path

import openpyxl
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"

# Manual overrides for names in the KNOMAD workbook that don't auto-match
# WDI's official short names via fuzzy matching.
NAME_OVERRIDES = {
    "Bahamas, The": "BHS",
    "Congo, Dem. Rep.": "COD",
    "Congo, Rep.": "COG",
    "Egypt, Arab Rep.": "EGY",
    "Gambia, The": "GMB",
    "Iran, Islamic Rep.": "IRN",
    "Korea, Rep.": "KOR",
    "Korea, Dem. People's Rep.": "PRK",
    "Kyrgyz Republic": "KGZ",
    "Lao PDR": "LAO",
    "Macao SAR, China": "MAC",
    "Hong Kong SAR, China": "HKG",
    "Micronesia, Fed. Sts.": "FSM",
    "Russian Federation": "RUS",
    "Slovak Republic": "SVK",
    "St. Kitts and Nevis": "KNA",
    "St. Lucia": "LCA",
    "St. Vincent and the Grenadines": "VCT",
    "Syrian Arab Republic": "SYR",
    "Taiwan, China": None,
    "Turkiye": "TUR",
    "Turkey": "TUR",
    "Vietnam": "VNM",
    "Somalia": "SOM",
    "Puerto Rico": "PRI",
    "Korea, Dem. Rep.": "PRK",
    "Venezuela, RB": "VEN",
    "Viet Nam": "VNM",
    "Yemen, Rep.": "YEM",
    "West Bank and Gaza": "PSE",
    "Cabo Verde": "CPV",
    "Brunei Darussalam": "BRN",
    "Cote d'Ivoire": "CIV",
    "Curacao": "CUW",
    "Eswatini": "SWZ",
    "North Macedonia": "MKD",
    "Sao Tome and Principe": "STP",
    "Timor-Leste": "TLS",
    "United States": "USA",
    "United Kingdom": "GBR",
    "Bolivia": "BOL",
    "China (Mainland)": "CHN",
    "China": "CHN",
    "United Republic of Tanzania": "TZA",
    "Tanzania": "TZA",
    "Czech Republic": "CZE",
    "Czechia": "CZE",
    "Republic of Moldova": "MDA",
    "Moldova": "MDA",
    "occupied Palestinian territory": "PSE",
    "Not specified": None,
    "Other": None,
    "Total": None,
}


def country_name_to_iso3() -> dict[str, str]:
    countries = json.loads((RAW / "wdi_countries.json").read_text())[1]
    mapping = {c["name"]: c["id"] for c in countries if c["region"]["id"] != "NA"}
    mapping.update({k: v for k, v in NAME_OVERRIDES.items() if v})
    return mapping


def match_name(name: str, lookup: dict[str, str]) -> str | None:
    if name in NAME_OVERRIDES:
        return NAME_OVERRIDES[name]
    if name in lookup:
        return lookup[name]
    close = difflib.get_close_matches(name, lookup.keys(), n=1, cutoff=0.82)
    return lookup[close[0]] if close else None


def load_published_2021() -> pd.DataFrame:
    lookup = country_name_to_iso3()
    wb = openpyxl.load_workbook(RAW / "bilateral_remittance_matrix_2021.xlsx", read_only=True, data_only=True)
    ws = wb["FINAL BRM 2021 "]

    rows_iter = ws.iter_rows(values_only=True)
    next(rows_iter)  # row 0: title string, not data
    header = next(rows_iter)  # row 1: actual column headers (receiving countries)
    col_names = header[1:]
    col_iso3 = [match_name(str(c).strip(), lookup) if c else None for c in col_names]

    unmatched_cols = {c for c, i in zip(col_names, col_iso3) if c and i is None and str(c).strip() not in NAME_OVERRIDES}

    records = []
    unmatched_rows = set()
    for row in rows_iter:
        row_name = row[0]
        if not row_name or str(row_name).strip() in ("", "Total"):
            continue
        row_iso3 = match_name(str(row_name).strip(), lookup)
        if row_iso3 is None:
            if str(row_name).strip() not in NAME_OVERRIDES:
                unmatched_rows.add(row_name)
            continue
        for name, iso3, val in zip(col_names, col_iso3, row[1:]):
            if iso3 is None or val is None or val == 0:
                continue
            records.append((row_iso3, iso3, val))
    wb.close()

    df = pd.DataFrame(records, columns=["host_iso3", "home_iso3", "remit_musd_published"])
    df = df.groupby(["host_iso3", "home_iso3"], as_index=False)["remit_musd_published"].sum()

    if unmatched_cols or unmatched_rows:
        print(f"WARNING: unmatched column names ({len(unmatched_cols)}): {sorted(unmatched_cols)[:20]}")
        print(f"WARNING: unmatched row names ({len(unmatched_rows)}): {sorted(unmatched_rows)[:20]}")

    return df


if __name__ == "__main__":
    df = load_published_2021()
    INTERIM.mkdir(parents=True, exist_ok=True)
    df.to_parquet(INTERIM / "published_2021_matrix.parquet", index=False)
    print(df.shape)
    print("Total 2021 published bilateral remittances (US$ M):", df["remit_musd_published"].sum())
    print(df.head())
