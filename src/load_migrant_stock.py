"""Parse UN DESA International Migrant Stock (destination x origin) workbooks
into a long-format country-pair panel, for the 2020 and 2024 vintages.

Both workbooks' "Table 1" hold three side-by-side blocks (both sexes, male,
female) of year columns; we only need "both sexes". Row-level entries mix
country and region/aggregate totals, distinguished by whether the M49
location code maps to a real ISO3 country in the crosswalk.
"""
from pathlib import Path

import openpyxl
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
INTERIM = Path(__file__).resolve().parents[1] / "data" / "interim"


def m49_to_iso3() -> dict[int, str]:
    cw = pd.read_csv(RAW / "iso3166_m49_crosswalk.csv", dtype=str)
    return dict(zip(cw["country-code"].astype(int), cw["alpha-3"]))


def parse_vintage(path: Path, years: list[int], dest_code_col: int, orig_code_col: int) -> pd.DataFrame:
    code_map = m49_to_iso3()
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["Table 1"]
    n_years = len(years)

    records = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i <= 10:
            continue
        dest_code = row[dest_code_col]
        orig_code = row[orig_code_col]
        if dest_code is None or orig_code is None:
            continue
        dest_iso3 = code_map.get(int(dest_code)) if str(dest_code).isdigit() or isinstance(dest_code, (int, float)) else None
        orig_iso3 = code_map.get(int(orig_code)) if str(orig_code).isdigit() or isinstance(orig_code, (int, float)) else None
        if not dest_iso3 or not orig_iso3 or dest_iso3 == orig_iso3:
            continue
        values = row[7 : 7 + n_years]
        for yr, val in zip(years, values):
            if val is None:
                continue
            records.append((dest_iso3, orig_iso3, yr, val))
    wb.close()
    return pd.DataFrame(records, columns=["dest_iso3", "orig_iso3", "year", "migrant_stock"])


def build_migrant_stock_panel() -> pd.DataFrame:
    v2020 = parse_vintage(
        RAW / "un_migrant_stock_2020.xlsx",
        years=[1990, 1995, 2000, 2005, 2010, 2015, 2020],
        dest_code_col=3,
        orig_code_col=6,
    )
    v2024 = parse_vintage(
        RAW / "un_migrant_stock_2024.xlsx",
        years=[1990, 1995, 2000, 2005, 2010, 2015, 2020, 2024],
        dest_code_col=4,
        orig_code_col=6,
    )
    # 2024 vintage supersedes 2020 for overlapping years (revised estimates);
    # keep 2024's version of 1990-2020 and add its new 2024 column.
    combined = pd.concat([v2020, v2024], ignore_index=True)
    combined = combined.drop_duplicates(subset=["dest_iso3", "orig_iso3", "year"], keep="last")
    return combined.sort_values(["dest_iso3", "orig_iso3", "year"]).reset_index(drop=True)


if __name__ == "__main__":
    panel = build_migrant_stock_panel()
    INTERIM.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(INTERIM / "migrant_stock_panel.parquet", index=False)
    print(panel.shape)
    print(panel["year"].value_counts().sort_index())
    print(panel.head())
