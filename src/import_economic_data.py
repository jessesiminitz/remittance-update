"""Validate and install a flattened economic-data server CSV export.

Expected columns mirror ``get_series`` responses after flattening one row per
observation: source, series_id, reference_period, value, fetched_at.
"""
import argparse
from pathlib import Path

import pandas as pd

from load_wdi import ECONOMIC_EXPORT, load_economic_export


def import_export(source: Path, destination: Path = ECONOMIC_EXPORT) -> int:
    exported = pd.read_csv(source)
    required = ["source", "series_id", "reference_period", "value", "fetched_at"]
    missing = set(required) - set(exported.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")
    exported = exported[required].sort_values(["series_id", "reference_period"])
    load_economic_export(source)

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    exported.to_csv(temporary, index=False)
    temporary.replace(destination)
    return len(exported)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="CSV flattened from economic-data get_series responses")
    parser.add_argument("--destination", type=Path, default=ECONOMIC_EXPORT)
    args = parser.parse_args()
    count = import_export(args.export, args.destination)
    print(f"Imported {count:,} observations into {args.destination}")


if __name__ == "__main__":
    main()
