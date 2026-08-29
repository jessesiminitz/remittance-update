import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

from build_html import build_dashboard, build_payload, render_html  # noqa: E402


class HtmlDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.payload = build_payload(cls.root)

    def test_payload_contains_every_year_and_requested_views(self):
        self.assertEqual(sorted(map(int, self.payload["years"])), list(range(2000, 2026)))
        self.assertEqual(len(self.payload["trend"]), 26)
        self.assertEqual(len(self.payload["official"]["corridors"]), 15)
        self.assertIn("sankey", self.payload["years"]["2025"])
        self.assertTrue(
            all(len(view["sankey"]["labels"]) <= 15 for view in self.payload["years"].values())
        )
        self.assertEqual(len(self.payload["years"]["2025"]["senders"]), 12)
        self.assertEqual(len(self.payload["years"]["2025"]["receivers"]), 12)

    def test_html_is_self_contained_and_has_year_control(self):
        html = render_html(self.payload)
        self.assertIn('id="year-select"', html)
        self.assertIn('id="sankey-chart"', html)
        self.assertIn('id="trend-chart"', html)
        self.assertIn("Plotly.newPlot", html)
        self.assertNotIn('<script src="http', html)

    def test_build_writes_openable_html(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "dashboard.html"
            build_dashboard(output, self.root)
            self.assertTrue(output.read_text(encoding="utf-8").startswith("<!doctype html>"))
            self.assertGreater(output.stat().st_size, 1_000_000)


if __name__ == "__main__":
    unittest.main()
