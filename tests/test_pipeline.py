import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fill_wdi_gaps import _fill_series  # noqa: E402
from generate_all_years import build_country_received, build_csv_panel  # noqa: E402
from load_wdi import load_economic_export  # noqa: E402


class FillWdiGapsTests(unittest.TestCase):
    def test_caps_growth_at_twenty_percent(self):
        values = pd.Series({2022: 100.0, 2023: 200.0, 2024: 400.0})
        filled, estimated = _fill_series(values)
        self.assertEqual(filled.loc[2025], 480.0)
        self.assertTrue(estimated.loc[2025])

    def test_stops_compounding_after_three_years(self):
        values = pd.Series({2000: 100.0, 2001: 110.0, 2002: 121.0})
        filled, _ = _fill_series(values)
        self.assertAlmostEqual(filled.loc[2005], 161.051)
        self.assertAlmostEqual(filled.loc[2025], 161.051)

    def test_nonconsecutive_tail_uses_flat_carry_forward(self):
        values = pd.Series({2022: 100.0, 2024: 400.0})
        filled, _ = _fill_series(values)
        self.assertEqual(filled.loc[2025], 400.0)


class EconomicExportTests(unittest.TestCase):
    def test_loads_provider_native_export(self):
        rows = pd.DataFrame(
            [{
                "source": "worldbank",
                "series_id": "USA:BX.TRF.PWKR.CD.DT",
                "reference_period": "2025-01-01",
                "value": 123.0,
                "fetched_at": "2026-08-28T00:00:00Z",
            }]
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            rows.to_csv(path, index=False)
            loaded = load_economic_export(path)
        self.assertEqual(loaded.loc[("USA", 2025), "remit_inflow_usd"], 123.0)


class OutputTests(unittest.TestCase):
    def test_received_totals_include_unallocated_host(self):
        panel = pd.DataFrame(
            [
                {"host_iso3": "USA", "home_iso3": "MEX", "year": 2025, "remit_est_usd": 80.0},
                {"host_iso3": "UNALLOCATED", "home_iso3": "MEX", "year": 2025, "remit_est_usd": 20.0},
            ]
        )
        received = build_country_received(panel)
        self.assertEqual(received.loc[0, "total_received_usd"], 100.0)

    def test_csv_panel_has_names_and_whole_dollars(self):
        panel = pd.DataFrame(
            [{"host_iso3": "UNALLOCATED", "home_iso3": "MEX", "year": 2025, "remit_est_usd": 20.4}]
        )
        wdi = pd.DataFrame([{"iso3": "MEX", "country": "Mexico"}])
        csv_panel = build_csv_panel(panel, wdi)
        self.assertEqual(csv_panel.loc[0, "host_country"], "Unallocated")
        self.assertEqual(csv_panel.loc[0, "home_country"], "Mexico")
        self.assertEqual(csv_panel.loc[0, "remit_est_usd"], 20)


if __name__ == "__main__":
    unittest.main()
