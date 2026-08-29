"""Build a standalone, self-contained HTML remittance dashboard."""
import json
import math
from pathlib import Path

from plotly.offline import get_plotlyjs

from dashboard_data import (
    REGION_COLORS,
    build_sankey,
    country_rankings,
    global_trend,
    load_dashboard_data,
    official_comparison,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).resolve().parent / "remittance_dashboard.html"


def _number(value):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return float(value)


def build_payload(root: Path = ROOT) -> dict:
    data = load_dashboard_data(root)
    comparison, official = official_comparison(data["validation"], data["countries"])
    trend = global_trend(data["yearly"], data["gdp"])

    largest = comparison.nlargest(15, "abs_difference_musd").sort_values("difference_musd")
    official_rows = [
        {
            "corridor": row.corridor,
            "reconstructed_billion": row.remit_musd_ours / 1e3,
            "official_billion": row.remit_musd_published / 1e3,
            "difference_billion": row.difference_musd / 1e3,
        }
        for row in largest.itertuples()
    ]

    trend_rows = [
        {
            "year": int(row.year),
            "remittance_billions": float(row.remittance_billions),
            "remittance_pct_world_gdp": float(row.remittance_pct_world_gdp),
            "year_over_year_pct": _number(row.year_over_year_pct),
        }
        for row in trend.itertuples()
    ]

    yearly = {}
    for summary in trend.itertuples():
        year = int(summary.year)
        senders, receivers = country_rankings(
            data["received"], data["sent"], data["countries"], year, limit=12
        )
        sankey = build_sankey(
            data["panel"], data["countries"], data["country_gdp"], year, economies_per_region=2
        )
        yearly[str(year)] = {
            "summary": {
                "total_remit_usd": float(summary.total_remit_usd),
                "year_over_year_pct": _number(summary.year_over_year_pct),
                "remittance_pct_world_gdp": float(summary.remittance_pct_world_gdp),
                "n_corridors": int(summary.n_corridors),
                "unallocated_usd": float(summary.unallocated_usd),
                "pct_unallocated": float(summary.pct_unallocated),
            },
            "senders": [
                {
                    "country": row.country,
                    "region": row.region,
                    "value": float(row.total_sent_usd),
                }
                for row in senders.itertuples()
            ],
            "receivers": [
                {
                    "country": row.country,
                    "region": row.region,
                    "value": float(row.total_received_usd),
                }
                for row in receivers.itertuples()
            ],
            "sankey": {
                key: sankey[key]
                for key in (
                    "labels",
                    "node_colors",
                    "node_regions",
                    "node_sides",
                    "node_leaders",
                    "sources",
                    "targets",
                    "values",
                    "link_colors",
                )
            },
        }

    return {
        "years": yearly,
        "trend": trend_rows,
        "official": {
            "reconstructed_billion": float(official["ours_musd"] / 1e3),
            "official_billion": float(official["official_musd"] / 1e3),
            "difference_billion": float(official["difference_musd"] / 1e3),
            "difference_pct": float(official["difference_pct"]),
            "correlation": float(official["correlation"]),
            "corridors": official_rows,
        },
        "region_colors": REGION_COLORS,
    }


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Global Remittance Flows</title>
  <style>
    :root {
      --ink: #0f172a;
      --muted: #64748b;
      --line: #e2e8f0;
      --panel: #ffffff;
      --wash: #f8fafc;
      --accent: #0f766e;
    }
    * { box-sizing: border-box; }
    body { margin: 0; color: var(--ink); background: #f1f5f9; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .shell { width: min(1500px, calc(100% - 32px)); margin: 0 auto; padding: 34px 0 64px; }
    header { padding: 28px 32px; border: 1px solid var(--line); border-radius: 18px; background: linear-gradient(135deg, #fff 0%, #ecfeff 100%); box-shadow: 0 18px 45px rgba(15, 23, 42, .06); }
    .eyebrow { color: var(--accent); font-size: 12px; font-weight: 800; letter-spacing: .14em; text-transform: uppercase; }
    h1 { margin: 8px 0 10px; font-size: clamp(34px, 5vw, 58px); line-height: 1; letter-spacing: -.04em; }
    h2 { margin: 0 0 5px; font-size: 27px; letter-spacing: -.02em; }
    p { color: var(--muted); line-height: 1.55; }
    .controls { display: flex; gap: 14px; align-items: end; margin-top: 22px; }
    label { display: grid; gap: 6px; color: #334155; font-size: 13px; font-weight: 700; }
    select { min-width: 150px; padding: 10px 34px 10px 12px; border: 1px solid #cbd5e1; border-radius: 9px; background: white; color: var(--ink); font: inherit; }
    .section { margin-top: 26px; padding: 26px; border: 1px solid var(--line); border-radius: 16px; background: var(--panel); box-shadow: 0 8px 28px rgba(15, 23, 42, .045); }
    .section-note { margin: 0 0 18px; }
    .metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 22px; }
    .metric { min-height: 106px; padding: 16px; border: 1px solid var(--line); border-radius: 12px; background: var(--wash); }
    .metric-label { color: var(--muted); font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
    .metric-value { margin-top: 8px; font-size: clamp(22px, 3vw, 31px); font-weight: 750; letter-spacing: -.035em; }
    .metric-delta { margin-top: 5px; color: var(--muted); font-size: 13px; }
    .charts-two { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
    .chart { width: 100%; min-height: 440px; }
    #sankey-chart { min-height: 760px; }
    .legend { display: flex; flex-wrap: wrap; gap: 8px 18px; color: #475569; font-size: 12px; }
    .legend span { white-space: nowrap; }
    .dot { font-size: 18px; vertical-align: -1px; }
    .estimate-note { display: none; margin: 14px 0 0; padding: 10px 12px; border-left: 3px solid #d97706; background: #fffbeb; color: #92400e; font-size: 13px; }
    footer { padding: 24px 4px 0; color: var(--muted); font-size: 12px; }
    @media (max-width: 900px) {
      .metrics, .charts-two { grid-template-columns: 1fr 1fr; }
      .section { padding: 18px; }
    }
    @media (max-width: 600px) {
      .shell { width: min(100% - 18px, 1500px); padding-top: 10px; }
      header { padding: 22px 18px; }
      .metrics, .charts-two { grid-template-columns: 1fr; }
      #sankey-chart { min-height: 900px; }
    }
  </style>
  <script>__PLOTLY_JS__</script>
</head>
<body>
  <main class="shell">
    <header>
      <div class="eyebrow">Bilateral remittance matrix · 2000–2025</div>
      <h1>Where the world’s remittances move</h1>
      <p>Reconstructed bilateral flows, comparison with KNOMAD’s final official release, and the countries and regions shaping the network.</p>
      <div class="controls">
        <label>Flow year
          <select id="year-select" aria-label="Flow year"></select>
        </label>
      </div>
      <div class="metrics">
        <div class="metric"><div class="metric-label" id="global-label">Global flows</div><div class="metric-value" id="global-value"></div><div class="metric-delta" id="global-delta"></div></div>
        <div class="metric"><div class="metric-label">Share of world GDP</div><div class="metric-value" id="gdp-share"></div><div class="metric-delta">Current-dollar basis</div></div>
        <div class="metric"><div class="metric-label">Allocated corridors</div><div class="metric-value" id="corridors"></div><div class="metric-delta">Positive bilateral estimates</div></div>
        <div class="metric"><div class="metric-label">Unallocated</div><div class="metric-value" id="unallocated"></div><div class="metric-delta" id="unallocated-share"></div></div>
      </div>
      <div class="estimate-note" id="estimate-note">2025 includes gap-filled remittance inputs; estimated observations are flagged in the underlying WDI panel.</div>
    </header>

    <section class="section">
      <h2>Last official release: where the reconstruction differs</h2>
      <p class="section-note">KNOMAD 2021 versus the reconstructed 2021 corridor matrix. Positive values mean this reconstruction is higher.</p>
      <div class="metrics">
        <div class="metric"><div class="metric-label">Reconstructed 2021</div><div class="metric-value" id="official-ours"></div></div>
        <div class="metric"><div class="metric-label">Official 2021</div><div class="metric-value" id="official-published"></div></div>
        <div class="metric"><div class="metric-label">Net difference</div><div class="metric-value" id="official-difference"></div><div class="metric-delta" id="official-difference-pct"></div></div>
        <div class="metric"><div class="metric-label">Corridor correlation</div><div class="metric-value" id="official-correlation"></div></div>
      </div>
      <div id="difference-chart" class="chart"></div>
    </section>

    <section class="section">
      <h2 id="ranking-heading">Major sending and receiving countries</h2>
      <p class="section-note">Estimated remittance flows allocated across the bilateral matrix.</p>
      <div class="charts-two">
        <div id="senders-chart" class="chart"></div>
        <div id="receivers-chart" class="chart"></div>
      </div>
    </section>

    <section class="section">
      <h2 id="sankey-heading">Sender-to-receiver flows</h2>
      <p class="section-note">Fourteen nodes show seven sending and seven receiving regions. Each node names its two largest economies by 2024 nominal GDP.</p>
      <div id="sankey-chart" class="chart"></div>
      <div class="legend" id="region-legend"></div>
    </section>

    <section class="section">
      <h2>Global remittances in dollars and as a share of GDP</h2>
      <p class="section-note">World GDP is the World Bank current-US-dollar series fetched through the economic-data server.</p>
      <div id="trend-chart" class="chart"></div>
    </section>

    <footer>Sources: reconstructed bilateral matrix; KNOMAD Bilateral Remittance Matrix 2021; World Bank WDI and country classifications; UN DESA migrant stock.</footer>
  </main>
  <script>
    const dashboard = __PAYLOAD__;
    const plotConfig = {responsive: true, displaylogo: false, modeBarButtonsToRemove: ["lasso2d", "select2d"]};
    const layoutBase = {paper_bgcolor: "#ffffff", plot_bgcolor: "#ffffff", font: {family: "Inter, ui-sans-serif, system-ui", color: "#0f172a"}, margin: {l: 20, r: 20, t: 55, b: 45}};
    const moneyB = value => `$${(value / 1e9).toLocaleString(undefined, {minimumFractionDigits: 1, maximumFractionDigits: 1})}B`;
    const signed = (value, digits = 1) => `${value >= 0 ? "+" : ""}${value.toFixed(digits)}`;

    function rankingChart(element, rows, valueKey, title) {
      const ordered = [...rows].sort((a, b) => a[valueKey] - b[valueKey]);
      Plotly.react(element, [{
        type: "bar", orientation: "h",
        x: ordered.map(row => row[valueKey] / 1e9),
        y: ordered.map(row => row.country),
        marker: {color: ordered.map(row => dashboard.region_colors[row.region] || dashboard.region_colors.Unclassified)},
        customdata: ordered.map(row => [row.region]),
        hovertemplate: "%{y}<br>$%{x:,.1f}B<br>%{customdata[0]}<extra></extra>"
      }], {...layoutBase, title, xaxis: {title: "US$ billions", rangemode: "tozero"}, yaxis: {automargin: true}, height: 440}, plotConfig);
    }

    function drawYear(year) {
      const view = dashboard.years[String(year)];
      const summary = view.summary;
      document.getElementById("global-label").textContent = `Global flows · ${year}`;
      document.getElementById("global-value").textContent = moneyB(summary.total_remit_usd);
      document.getElementById("global-delta").textContent = summary.year_over_year_pct == null ? "First year in series" : `${signed(summary.year_over_year_pct)}% year over year`;
      document.getElementById("gdp-share").textContent = `${summary.remittance_pct_world_gdp.toFixed(2)}%`;
      document.getElementById("corridors").textContent = summary.n_corridors.toLocaleString();
      document.getElementById("unallocated").textContent = moneyB(summary.unallocated_usd);
      document.getElementById("unallocated-share").textContent = `${summary.pct_unallocated.toFixed(2)}% of total`;
      document.getElementById("estimate-note").style.display = Number(year) === 2025 ? "block" : "none";
      document.getElementById("ranking-heading").textContent = `Major sending and receiving countries · ${year}`;
      document.getElementById("sankey-heading").textContent = `Sender-to-receiver flows · ${year}`;

      rankingChart("senders-chart", view.senders, "value", "Largest sending countries");
      rankingChart("receivers-chart", view.receivers, "value", "Largest receiving countries");

      const sankey = view.sankey;
      Plotly.react("sankey-chart", [{
        type: "sankey", arrangement: "snap",
        node: {
          pad: 13, thickness: 18,
          line: {color: "rgba(15,23,42,.25)", width: .5},
          label: sankey.labels, color: sankey.node_colors,
          customdata: sankey.node_sides.map((side, index) => [side, sankey.node_regions[index], sankey.node_leaders[index]]),
          hovertemplate: "%{customdata[1]}<br>%{customdata[0]}<br>Largest economies: %{customdata[2]}<extra></extra>"
        },
        link: {
          source: sankey.sources, target: sankey.targets, value: sankey.values, color: sankey.link_colors,
          hovertemplate: "$%{value:,.0f}<extra></extra>"
        }
      }], {...layoutBase, height: 760, margin: {l: 10, r: 10, t: 25, b: 10}}, plotConfig);
    }

    function drawOfficial() {
      const official = dashboard.official;
      document.getElementById("official-ours").textContent = `$${official.reconstructed_billion.toFixed(1)}B`;
      document.getElementById("official-published").textContent = `$${official.official_billion.toFixed(1)}B`;
      document.getElementById("official-difference").textContent = `${official.difference_billion < 0 ? "−" : "+"}$${Math.abs(official.difference_billion).toFixed(1)}B`;
      document.getElementById("official-difference-pct").textContent = `${signed(official.difference_pct)}%`;
      document.getElementById("official-correlation").textContent = official.correlation.toFixed(3);
      const rows = official.corridors;
      Plotly.newPlot("difference-chart", [{
        type: "bar", orientation: "h",
        x: rows.map(row => row.difference_billion), y: rows.map(row => row.corridor),
        marker: {color: rows.map(row => row.difference_billion >= 0 ? "#0f766e" : "#c2410c")},
        customdata: rows.map(row => [row.reconstructed_billion, row.official_billion]),
        hovertemplate: "%{y}<br>Difference: $%{x:+,.1f}B<br>Reconstructed: $%{customdata[0]:,.1f}B<br>Official: $%{customdata[1]:,.1f}B<extra></extra>"
      }], {...layoutBase, height: 520, xaxis: {title: "Reconstruction minus official · US$ billions", zeroline: true, zerolinecolor: "#94a3b8"}, yaxis: {automargin: true}}, plotConfig);
    }

    function drawTrend() {
      const rows = dashboard.trend;
      Plotly.newPlot("trend-chart", [
        {
          type: "scatter", mode: "lines+markers", name: "Remittances · US$B",
          x: rows.map(row => row.year), y: rows.map(row => row.remittance_billions),
          line: {color: "#0f766e", width: 3}, yaxis: "y",
          customdata: rows.map(row => [row.year_over_year_pct]),
          hovertemplate: "%{x}<br>$%{y:,.1f}B<br>%{customdata[0]:+.1f}% YoY<extra></extra>"
        },
        {
          type: "scatter", mode: "lines+markers", name: "Remittances · % world GDP",
          x: rows.map(row => row.year), y: rows.map(row => row.remittance_pct_world_gdp),
          line: {color: "#7c3aed", width: 3}, yaxis: "y2",
          hovertemplate: "%{x}<br>%{y:.2f}% of world GDP<extra></extra>"
        }
      ], {
        ...layoutBase, height: 520, hovermode: "x unified",
        legend: {orientation: "h", y: 1.12},
        xaxis: {dtick: 2},
        yaxis: {title: "US$ billions", rangemode: "tozero"},
        yaxis2: {title: "Percent of world GDP", ticksuffix: "%", overlaying: "y", side: "right", rangemode: "tozero"}
      }, plotConfig);
    }

    const select = document.getElementById("year-select");
    Object.keys(dashboard.years).map(Number).sort((a, b) => b - a).forEach(year => {
      const option = document.createElement("option"); option.value = year; option.textContent = year; select.appendChild(option);
    });
    select.addEventListener("change", event => drawYear(event.target.value));
    document.getElementById("region-legend").innerHTML = Object.entries(dashboard.region_colors)
      .filter(([region]) => region !== "Unclassified")
      .map(([region, color]) => `<span><span class="dot" style="color:${color}">●</span> ${region}</span>`).join("");
    drawOfficial(); drawTrend(); drawYear(select.value);
  </script>
</body>
</html>
"""


def render_html(payload: dict) -> str:
    payload_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    plotly_js = get_plotlyjs()
    html = HTML_TEMPLATE.replace("__PLOTLY_JS__", plotly_js).replace("__PAYLOAD__", payload_json)
    return "\n".join(line.rstrip() for line in html.splitlines()) + "\n"


def build_dashboard(output: Path = OUTPUT, root: Path = ROOT) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html(build_payload(root)), encoding="utf-8")
    return output


if __name__ == "__main__":
    path = build_dashboard()
    print(f"Built standalone dashboard: {path} ({path.stat().st_size / 1e6:,.1f} MB)")
