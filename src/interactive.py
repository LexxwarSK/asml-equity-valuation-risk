"""Build a standalone interactive report (Plotly) for GitHub Pages: docs/index.html.

Usage:  python -m src.interactive
"""
import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import config as C
from src import analysis
from src import montecarlo as M

BLUE, RED, GREEN, GREY, ORANGE = "#1f5fa8", "#c0504d", "#3a8a5a", "#8c8c8c", "#e08a3a"
LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Helvetica, Arial, sans-serif", size=13),
              margin=dict(l=40, r=20, t=70, b=40))


def fig_football(o):
    ff = o["football_field"].iloc[::-1]
    f = go.Figure()
    for _, r in ff.iterrows():
        f.add_bar(y=[r["method"]], x=[r["high"] - r["low"]], base=[r["low"]], orientation="h", marker_color=BLUE,
                  showlegend=False, hovertemplate=f"{r['method']}<br>€{r['low']:,.0f} – €{r['high']:,.0f}<extra></extra>")
    f.add_vline(x=o["price"], line_color=RED, annotation_text=f"Price €{o['price']:,.0f}", annotation_position="top right")
    f.add_vline(x=o["target_price"], line_color=GREEN, line_dash="dash",
                annotation_text=f"Target €{o['target_price']:,.0f}", annotation_position="top left")
    return f.update_layout(title="Valuation football field (€ per share)", height=420, **LAYOUT)


def fig_performance(o):
    p = o["prices"][[C.TICKER, C.SECTOR, C.MARKET]].ffill(limit=5).dropna()
    p = (p / p.iloc[0] * 100).rename(columns={C.TICKER: "ASML", C.SECTOR: "PHLX Semiconductor", C.MARKET: "STOXX 600"})
    f = px.line(p, log_y=True, color_discrete_sequence=[BLUE, ORANGE, GREY], labels={"value": "Index (log)", "variable": "", "Date": ""})
    return f.update_layout(title="Price performance since 2019 (indexed to 100)", height=420, hovermode="x unified", **LAYOUT)


def fig_revenue(o):
    fin, fc = o["fin"], o["forecasts"]
    f = go.Figure(go.Bar(x=fin.index, y=fin["net_sales"] / 1000, name="Reported (20-F)", marker_color=BLUE))
    f.add_bar(x=[2026], y=[C.REVENUE_BASE / 1000], name="2026 guidance midpoint", marker_color="#7fb0e0")
    for name, col, dash in [("AI boom", GREEN, "dash"), ("Base", BLUE, "solid"), ("China ban", RED, "dot")]:
        f.add_scatter(x=[2026] + list(fc[name].index), y=[C.REVENUE_BASE / 1000] + list(fc[name]["revenue"] / 1000),
                      name=f"{name} forecast", line=dict(color=col, dash=dash), mode="lines+markers")
    return f.update_layout(title="Net sales: history and scenarios (€ bn)", height=440, **LAYOUT)


def fig_margins(o):
    m = o["fin"][["gross_margin", "operating_margin", "rnd_pct"]] * 100
    m.columns = ["Gross margin", "Operating margin", "R&D % of sales"]
    return px.line(m, markers=True, color_discrete_sequence=[BLUE, ORANGE, GREY], labels={"value": "%", "variable": "", "year": ""}) \
        .update_layout(title="Margins (%)", height=380, **LAYOUT)


def fig_dcf_surface(o):
    sg = o["sens_wacc_g"]
    x, y = [f"{c:.1%}" for c in sg.columns], [f"{i:.1%}" for i in sg.index]
    f = go.Figure(go.Surface(x=x, y=y, z=sg.values, colorscale="RdBu", cmid=o["price"], colorbar=dict(title="€/share"),
                             hovertemplate="g %{x}<br>WACC %{y}<br>€%{z:,.0f}<extra></extra>"))
    f.add_surface(x=x, y=y, z=np.full(sg.shape, o["price"]), opacity=0.3, showscale=False,
                  colorscale=[[0, "black"], [1, "black"]], hoverinfo="skip")
    return f.update_layout(title="3D: DCF value vs WACC and terminal growth (grey plane = share price)", height=620,
                           scene=dict(xaxis_title="Terminal growth", yaxis_title="WACC", zaxis_title="€ per share"), **LAYOUT)


def fig_heatmap(o):
    mg = o["sens_margin_growth"]
    return px.imshow(mg.values, x=[f"{s:+.0%}" for s in mg.columns], y=[f"{m:.0%}" for m in mg.index], text_auto=".0f",
                     color_continuous_scale="RdBu", color_continuous_midpoint=o["price"], aspect="auto",
                     labels=dict(x="Revenue growth vs base (pp per year)", y="EBIT margin", color="€/share")) \
        .update_layout(title="DCF value: EBIT margin × growth", height=460, **LAYOUT)


def fig_mc_3d(o):
    paths = o["paths_garch_fhs"]
    d, pr, z = M.density_surface(paths, step=6, bins=70)
    keep = d >= 18
    f = go.Figure(go.Surface(x=d[keep], y=pr, z=z[keep].T, colorscale="Viridis", colorbar=dict(title="density"),
                             hovertemplate="day %{x}<br>€%{y:,.0f}<br>density %{z:.5f}<extra></extra>"))
    return f.update_layout(title=f"3D Monte Carlo: probability density of ASML price ({paths.shape[0]:,} GARCH-FHS paths)", height=680,
                           scene=dict(xaxis_title="Trading days ahead", yaxis_title="Price, €", zaxis_title="Density",
                                      camera=dict(eye=dict(x=1.6, y=-1.6, z=0.9))), **LAYOUT)


def fig_fan(o):
    paths = o["paths_garch_fhs"]
    t = np.arange(paths.shape[1])
    f = go.Figure()
    for lo, hi, op in [(0.01, 0.99, 0.15), (0.05, 0.95, 0.25), (0.25, 0.75, 0.4)]:
        f.add_scatter(x=np.r_[t, t[::-1]], y=np.r_[np.quantile(paths, hi, axis=0), np.quantile(paths, lo, axis=0)[::-1]],
                      fill="toself", fillcolor=f"rgba(31,95,168,{op})", line=dict(width=0), name=f"{int(lo*100)}–{int(hi*100)}th pct")
    f.add_scatter(x=t, y=np.median(paths, axis=0), line=dict(color=BLUE), name="Median")
    for i in range(12):
        f.add_scatter(x=t, y=paths[i], line=dict(color="grey", width=0.6), showlegend=False, hoverinfo="skip")
    f.add_hline(y=o["target_price"], line_dash="dash", line_color=GREEN, annotation_text="Model target")
    return f.update_layout(title="Monte Carlo fan chart (one year)", height=460, xaxis_title="Trading days ahead", yaxis_title="€", **LAYOUT)


def fig_mc_dcf(o):
    mc = o["mc_dcf"].copy()
    mc["case"] = mc["china_ban"].map({True: "China ban", False: "No ban"})
    f = px.histogram(mc, x="value_per_share", color="case", nbins=120, barmode="overlay", opacity=0.7,
                     color_discrete_map={"China ban": RED, "No ban": BLUE}, labels={"value_per_share": "DCF value per share, €", "case": ""})
    f.add_vline(x=o["price"], line_color="black", annotation_text=f"Price · P(value > price) = {o['mc_prob_above_price']:.1%}")
    return f.update_layout(title=f"Monte Carlo DCF: {len(mc):,} simulations", height=420, **LAYOUT)


def fig_mc_scatter(o):
    smp = o["mc_dcf"].sample(3000, random_state=1).copy()
    smp["case"] = smp["china_ban"].map({True: "China ban", False: "No ban"})
    f = px.scatter_3d(smp, x="wacc", y="ebit_margin", z="value_per_share", color="case", opacity=0.6,
                      color_discrete_map={"China ban": RED, "No ban": BLUE},
                      labels={"wacc": "WACC", "ebit_margin": "EBIT margin", "value_per_share": "€/share", "case": ""})
    return f.update_traces(marker_size=2).update_layout(title="3D: drivers of DCF value (3,000 simulations)", height=620, **LAYOUT)


def fig_backtest(o):
    fc = o["var_forecasts"][0.99]
    f = go.Figure()
    f.add_scatter(x=fc.index, y=fc["return"] * 100, mode="lines", line=dict(color="#c8c8c8", width=1), name="Daily return")
    for m, col in [("historical", RED), ("ewma", ORANGE), ("garch_fhs", BLUE)]:
        f.add_scatter(x=fc.index, y=-fc[m] * 100, mode="lines", line=dict(color=col, width=1.3), name=f"−VaR {m}")
    exc = fc[-fc["return"] > fc["historical"]]
    f.add_scatter(x=exc.index, y=exc["return"] * 100, mode="markers", marker=dict(color=RED, size=6), name="Breach (historical)")
    return f.update_layout(title="99% one-day VaR backtest (out of sample)", height=480, yaxis_title="%", hovermode="x", **LAYOUT)


def fig_breaches(o):
    rows = []
    for lvl, t in o["model_cmp"].items():
        for m, r in t.iterrows():
            rows.append({"model": f"{m} @ {lvl:.0%}", "breaches": r["exceptions"], "expected": r["expected"], "verdict": r["verdict"]})
    d = pd.DataFrame(rows)
    f = px.bar(d, x="breaches", y="model", orientation="h", color="verdict", color_discrete_map={"pass": GREEN, "fail": RED})
    f.add_scatter(x=d["expected"], y=d["model"], mode="markers", marker=dict(color="black", symbol="line-ns-open", size=18), name="Expected")
    return f.update_layout(title="VaR breaches by model (Kupiec + Christoffersen)", height=440, yaxis_title="", **LAYOUT)


def fig_risk_panels(o):
    f = make_subplots(rows=2, cols=2, subplot_titles=("Rolling 63-day volatility (%)", "Drawdown from peak (%)",
                                                      "Rolling 126-day beta vs STOXX 600", "Return distribution vs normal"))
    rv = o["rolling_vol"]
    for t, c, n in [(C.TICKER, BLUE, "ASML"), (C.SECTOR, ORANGE, "SOX"), (C.MARKET, GREY, "STOXX 600")]:
        f.add_scatter(x=rv.index, y=rv[t] * 100, line=dict(color=c, width=1), name=n, row=1, col=1)
    f.add_scatter(x=o["drawdown"].index, y=o["drawdown"] * 100, fill="tozeroy", line=dict(color=RED, width=1), name="Drawdown", row=1, col=2)
    rb = o["rolling_beta"].dropna()
    f.add_scatter(x=rb.index, y=rb, line=dict(color=BLUE, width=1), name="Beta", row=2, col=1)
    r = o["returns"]
    f.add_histogram(x=r * 100, nbinsx=150, histnorm="probability density", marker_color="#7fb0e0", name="ASML returns", row=2, col=2)
    from scipy import stats
    x = np.linspace(r.min(), r.max(), 300)
    f.add_scatter(x=x * 100, y=stats.norm.pdf(x, r.mean(), r.std()) / 100, line=dict(color=RED), name="Normal", row=2, col=2)
    f.update_yaxes(type="log", row=2, col=2)
    return f.update_layout(title="Market risk overview", height=720, showlegend=False, **LAYOUT)


def fig_events(o):
    ev = o["event_study"].copy()
    ev["label"] = ev["date"].astype(str) + "  " + ev["event"].str.split(";").str[0]
    f = px.bar(ev, x="CAR_-1_+1", y="label", orientation="h", color=ev["CAR_-1_+1"] > 0, color_discrete_map={True: GREEN, False: RED},
               hover_data={"event": True, "t_stat": ":.2f", "abnormal_day0": ":.2%", "label": False})
    return f.update_layout(title="Event study: abnormal return, days −1 to +1 (vs STOXX 600)", height=420, showlegend=False,
                           xaxis_tickformat=".0%", yaxis_title="", **LAYOUT)


def table_html(df: pd.DataFrame) -> str:
    return df.to_html(classes="tbl", border=0, na_rep="")


def main():
    o = analysis.run()
    s = json.loads((C.OUTPUT_DIR / "summary.json").read_text()) if (C.OUTPUT_DIR / "summary.json").exists() else {}
    figs = [
        ("Valuation", [fig_football(o), fig_performance(o), fig_revenue(o), fig_margins(o)]),
        ("DCF sensitivity", [fig_dcf_surface(o), fig_heatmap(o)]),
        ("Monte Carlo", [fig_mc_3d(o), fig_fan(o), fig_mc_dcf(o), fig_mc_scatter(o)]),
        ("Market risk and VaR backtesting", [fig_risk_panels(o), fig_backtest(o), fig_breaches(o)]),
        ("Events", [fig_events(o)]),
    ]
    sc = o["scenarios"][["probability", "revenue_2031", "ebit_margin", "value_per_share"]].copy()
    sc["probability"] = sc["probability"].map("{:.0%}".format)
    sc["revenue_2031"] = sc["revenue_2031"].map("€{:,.0f}m".format)
    sc["ebit_margin"] = sc["ebit_margin"].map("{:.0%}".format)
    sc["value_per_share"] = sc["value_per_share"].map("€{:,.0f}".format)
    vt = o["var_table"].copy()
    vt = vt[vt["level"] == 0.99][["method", "var_1d", "var_1d_eur"]]
    vt["var_1d"] = vt["var_1d"].map("{:.2%}".format)
    vt["var_1d_eur"] = vt["var_1d_eur"].map("€{:,.0f}".format)
    vt.columns = ["Method (99%, one day)", "Loss", "On €100,000"]

    parts, first = [], True
    for section, fl in figs:
        parts.append(f"<h2>{section}</h2>")
        for f in fl:
            parts.append(f.to_html(full_html=False, include_plotlyjs="cdn" if first else False, config={"displaylogo": False}))
            first = False
        if section == "Valuation":
            parts.append("<h3>Scenarios</h3>" + table_html(sc))
        if section == "Market risk and VaR backtesting":
            parts.append("<h3>Value at Risk and Expected Shortfall</h3>" + vt.to_html(classes="tbl", border=0, index=False))

    kpis = [("Share price", f"€{o['price']:,.0f}"), ("Model target", f"€{o['target_price']:,.0f} ({o['upside']:+.0%})"),
            ("Rating", o["rating"]), ("DCF weighted", f"€{o['weighted_value']:,.0f}"),
            ("Implied 5y growth", f"{o['implied_growth']:.0%}"), ("WACC", f"{o['wacc']:.1%}")]
    kpi_html = "".join(f"<div class='kpi'><div class='k'>{k}</div><div class='v'>{v}</div></div>" for k, v in kpis)
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ASML: Equity Valuation &amp; Risk Analysis</title>
<style>
:root{{--bg:#ffffff;--fg:#1d2330;--muted:#6b7280;--line:#e5e7eb;--card:#f6f8fb}}
body{{margin:0;background:var(--bg);color:var(--fg);font-family:Inter,Helvetica,Arial,sans-serif;line-height:1.5}}
main{{max-width:1180px;margin:0 auto;padding:32px 16px 64px}}
h1{{font-size:2rem;margin:0 0 4px}} h2{{margin:48px 0 8px;border-bottom:1px solid var(--line);padding-bottom:6px}}
.sub{{color:var(--muted)}} .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:24px 0}}
.kpi{{background:var(--card);border-radius:10px;padding:14px}} .k{{color:var(--muted);font-size:.85rem}} .v{{font-size:1.4rem;font-weight:600}}
.tbl{{border-collapse:collapse;margin:8px 0 24px;font-size:.92rem}} .tbl th,.tbl td{{padding:6px 12px;border-bottom:1px solid var(--line);text-align:right}}
.tbl th:first-child,.tbl td:first-child{{text-align:left}} a{{color:#1f5fa8}}
ul li{{margin:4px 0}}
</style></head><body><main>
<h1>ASML: Equity Valuation &amp; Risk Analysis</h1>
<div class="sub">Data through {o['price_date']} · Interactive charts: drag to rotate the 3D plots, hover for values, double-click to reset ·
<a href="https://github.com/LexxwarSK/asml-equity-valuation-risk">Code on GitHub</a> · Educational project, not investment advice.</div>
<div class="kpis">{kpi_html}</div>
<h2>Key findings</h2>
<ul>
<li>At €{o['price']:,.0f} the price requires about <b>{o['implied_growth']:.0%} revenue growth a year for five years</b> at a 42% EBIT margin, or a cost of capital near 8%.</li>
<li>Probability-weighted DCF €{o['weighted_value']:,.0f}; peer forward P/E value €{o['comps_value']:,.0f}; only {o['mc_prob_above_price']:.0%} of 20,000 Monte Carlo DCF runs exceed the price.</li>
<li>A China export ban cuts DCF value by {-o['china_scenario_loss']:.0%} versus the base case.</li>
<li>At 99%, historical, EWMA and normal GARCH VaR fail backtesting; only GARCH filtered historical simulation passes and sits in the Basel green zone.</li>
</ul>
{''.join(parts)}
<h2>Method</h2>
<p>Five-year FCFF DCF from FY2026 guidance, CAPM WACC (rf {C.RISK_FREE:.1%}, Blume-adjusted beta {o['beta']:.2f}, ERP {C.EQUITY_RISK_PREMIUM:.1%}),
three probability-weighted scenarios, Monte Carlo DCF, peer multiples. Risk: VaR/ES by four methods, out-of-sample backtests with Kupiec,
Christoffersen and Basel tests, Monte Carlo price paths with mean-reverting GARCH volatility, stress tests, event study.
Full assumptions and code: <a href="https://github.com/LexxwarSK/asml-equity-valuation-risk">GitHub</a>.</p>
</main></body></html>"""
    out = C.ROOT / "docs"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(html)
    print(f"Wrote {out / 'index.html'} ({(out / 'index.html').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
