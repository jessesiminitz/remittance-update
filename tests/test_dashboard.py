import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

from dashboard_data import build_sankey, global_trend, macro_region, official_comparison  # noqa: E402


class DashboardDataTests(unittest.TestCase):
    def setUp(self):
        self.countries = pd.DataFrame(
            [
                {"iso3": "USA", "country": "United States", "region": "North America"},
                {"iso3": "MEX", "country": "Mexico", "region": "South America & LATAM"},
                {"iso3": "BRA", "country": "Brazil", "region": "South America & LATAM"},
                {"iso3": "IND", "country": "India", "region": "South & Southeast Asia"},
            ]
        )

    def test_sankey_separates_sender_and_receiver_nodes(self):
        panel = pd.DataFrame(
            [
                {"host_iso3": "USA", "home_iso3": "MEX", "year": 2025, "remit_est_usd": 80.0},
                {"host_iso3": "MEX", "home_iso3": "IND", "year": 2025, "remit_est_usd": 20.0},
                {"host_iso3": "BRA", "home_iso3": "IND", "year": 2025, "remit_est_usd": 10.0},
            ]
        )
        gdp = pd.DataFrame(
            [
                {"iso3": "USA", "gdp_current_usd": 1000.0},
                {"iso3": "MEX", "gdp_current_usd": 500.0},
                {"iso3": "BRA", "gdp_current_usd": 400.0},
                {"iso3": "IND", "gdp_current_usd": 800.0},
            ]
        )
        result = build_sankey(panel, self.countries, gdp, 2025, economies_per_region=1)
        self.assertEqual(sum(result["values"]), 110.0)
        self.assertTrue(all(source != target for source, target in zip(result["sources"], result["targets"])))
        self.assertLessEqual(len(result["labels"]), 15)
        self.assertTrue(any("North America<br>U.S." == label for label in result["labels"]))
        self.assertIn("U.S.", result["leaders_by_region"]["North America"])

    def test_custom_macro_regions_split_southeast_asia(self):
        self.assertEqual(macro_region("IDN", "East Asia & Pacific"), "South & Southeast Asia")
        self.assertEqual(macro_region("CHN", "East Asia & Pacific"), "East Asia & Pacific")
        self.assertEqual(
            macro_region("BRA", "Latin America & Caribbean"), "South America & LATAM"
        )

    def test_official_comparison_uses_signed_difference(self):
        validation = pd.DataFrame(
            [{
                "host_iso3": "USA",
                "home_iso3": "MEX",
                "remit_musd_ours": 80.0,
                "remit_musd_published": 100.0,
            }]
        )
        comparison, totals = official_comparison(validation, self.countries)
        self.assertEqual(comparison.loc[0, "difference_musd"], -20.0)
        self.assertEqual(totals["difference_pct"], -20.0)

    def test_global_trend_calculates_world_gdp_share(self):
        yearly = pd.DataFrame(
            [
                {"year": 2024, "total_remit_usd": 100.0, "unallocated_usd": 0.0, "pct_unallocated": 0.0, "n_corridors": 1},
                {"year": 2025, "total_remit_usd": 120.0, "unallocated_usd": 0.0, "pct_unallocated": 0.0, "n_corridors": 1},
            ]
        )
        gdp = pd.DataFrame(
            [{"year": 2024, "world_gdp_current_usd": 10_000.0}, {"year": 2025, "world_gdp_current_usd": 12_000.0}]
        )
        trend = global_trend(yearly, gdp)
        self.assertAlmostEqual(trend.loc[0, "remittance_pct_world_gdp"], 1.0)
        self.assertAlmostEqual(trend.loc[1, "year_over_year_pct"], 20.0)


if __name__ == "__main__":
    unittest.main()
