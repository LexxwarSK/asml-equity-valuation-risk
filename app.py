"""ASML: Equity Valuation & Risk Analysis — interactive dashboard.   Run:  streamlit run app.py"""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config as C
from src import analysis, montecarlo as M, valuation as V

st.set_page_config(page_title="ASML: Equity Valuation & Risk Analysis", layout="wide")
BLUE, RED, GREEN, GREY, ORANGE = "#1f5fa8", "#c0504d", "#3a8a5a", "#8c8c8c", "#e08a3a"


@st.cache_data(show_spinner="Running valuation and risk models...")
def load():
    o = analysis.run(price_paths=False, model_backtests=False)
    o.pop("forecasts_var", None)
    return o


@st.cache_data
def simulate(method: str, n: int, days: int):
    o = load()
    paths = M.simulate_paths(o["returns"], o["price"], days, n, method)
    return paths, M.horizon_risk(paths, o["price"], horizons=[h for h in (1, 10, 21, 63, 126, 252) if h <= days])


def read_csv(name, **kw):
    f = C.OUTPUT_DIR / name
    return pd.read_csv(f, **kw) if f.exists() else None


o = load()
price = o["price"]

# ---------------- header ----------------
st.title("ASML: Equity Valuation & Risk Analysis")
st.caption(f"Prices through {o['price_date']} · Euronext Amsterdam (EUR) · Educational project, not investment advice.")
c = st.columns(6)
c[0].metric("Share price", f"€{price:,.0f}")
c[1].metric("Model target", f"€{o['target_price']:,.0f}", f"{o['upside']:+.0%}")
c[2].metric("Model rating", o["rating"])
c[3].metric("DCF (scenario-weighted)", f"€{o['weighted_value']:,.0f}")
c[4].metric("Implied 5y revenue CAGR", f"{o['implied_growth']:.0%}", help="Growth the price requires at a 42% EBIT margin and the model WACC")
c[5].metric("WACC", f"{o['wacc']:.1%}", help=f"CAPM: rf {C.RISK_FREE:.1%} + adjusted beta {o['beta']:.2f} × ERP {C.EQUITY_RISK_PREMIUM:.1%}")

tabs = st.tabs(["Overview", "Financials", "Valuation", "Monte Carlo 3D", "Market risk", "VaR backtesting",
                "Stress & events", "Methodology"])

# ---------------- overview ----------------
with tabs[0]:
    l, r = st.columns([1.1, 1])
    with l:
        st.subheader("Investment question")
        st.markdown(
            f"""Does ASML's price already reflect the AI-driven demand boom, and how much value is at risk from tighter
China export controls?

- **Demand:** management expects planned supply for 2027–28 to fall short of demand; FY2026 guidance €44–45bn.
- **Price:** at €{price:,.0f} the market implies ~**{o['implied_growth']:.0%} revenue growth a year for five years** at a 42% margin,
  or a cost of capital near 8%.
- **China:** a ban scenario cuts DCF value by **{-o['china_scenario_loss']:.0%}** vs the base case.
- **Monte Carlo DCF:** only **{o['mc_prob_above_price']:.0%}** of 20,000 simulations reach today's price at the model WACC.
- **Conclusion:** the valuation depends mainly on the discount rate and on how long AI-driven growth lasts."""
        )
    with r:
        ff = o["football_field"]
        fig = go.Figure()
        for _, row in ff.iloc[::-1].iterrows():
            fig.add_trace(go.Bar(y=[row["method"]], x=[row["high"] - row["low"]], base=[row["low"]], orientation="h",
                                 marker_color=BLUE, showlegend=False, hovertemplate=f"{row['low']:,.0f} – {row['high']:,.0f}<extra></extra>"))
        fig.add_vline(x=price, line_color=RED, annotation_text=f"Price €{price:,.0f}", annotation_position="top right")
        fig.add_vline(x=o["target_price"], line_color=GREEN, line_dash="dash", annotation_text=f"Target €{o['target_price']:,.0f}",
                      annotation_position="top left")
        fig.update_layout(title="Valuation football field (EUR per share)", height=400, margin=dict(l=10, r=10, t=80, b=10))
        st.plotly_chart(fig, width="stretch")
    p = o["prices"][[C.TICKER, C.SECTOR, C.MARKET]].ffill(limit=5).dropna()
    p = (p / p.iloc[0] * 100).rename(columns={C.TICKER: "ASML", C.SECTOR: "PHLX Semiconductor", C.MARKET: "STOXX 600"})
    st.plotly_chart(px.line(p, log_y=True, title="Price performance since 2019 (indexed to 100, log scale)",
                            labels={"value": "Index", "variable": ""}), width="stretch")

# ---------------- financials ----------------
with tabs[1]:
    fin = o["fin"]
    f1, f2 = st.columns(2)
    fig = go.Figure(go.Bar(x=fin.index, y=fin["net_sales"] / 1000, name="Net sales", marker_color=BLUE))
    fig.add_bar(x=[2026], y=[C.REVENUE_BASE / 1000], name="2026 guidance midpoint", marker_color="#7fb0e0")
    fig.update_layout(title="Net sales, EUR bn", height=360)
    f1.plotly_chart(fig, width="stretch")
    m = fin[["gross_margin", "operating_margin", "rnd_pct"]] * 100
    f2.plotly_chart(px.line(m.rename(columns={"gross_margin": "Gross margin", "operating_margin": "Operating margin", "rnd_pct": "R&D % of sales"}),
                            markers=True, title="Margins, %", labels={"value": "%", "variable": "", "year": ""}).update_layout(height=360),
                    width="stretch")
    cash = fin[["operating_cash_flow", "capex", "free_cash_flow", "buybacks"]] / 1000
    st.plotly_chart(px.bar(cash, barmode="group", title="Cash flow, EUR bn", labels={"value": "EUR bn", "variable": ""}), width="stretch")
    st.subheader("Annual financials (EUR m, SEC 20-F XBRL)")
    show = fin[["net_sales", "sales_growth", "gross_margin", "rnd", "operating_income", "operating_margin", "net_income",
                "operating_cash_flow", "capex", "free_cash_flow", "cash", "equity"]]
    st.dataframe(show.style.format("{:,.0f}").format({"sales_growth": "{:.1%}", "gross_margin": "{:.1%}", "operating_margin": "{:.1%}"}),
                 width="stretch")
    st.subheader("2026 quarters (company releases)")
    st.dataframe(o["quarterly"].drop(columns="source"), hide_index=True, width="stretch")

# ---------------- valuation ----------------
with tabs[2]:
    st.subheader("Interactive DCF")
    s1, s2, s3, s4 = st.columns(4)
    w_in = s1.slider("WACC", 0.06, 0.14, float(round(o["wacc"], 3)), 0.0025, format="%.4f")
    g_in = s2.slider("Terminal growth", 0.01, 0.05, C.TERMINAL_GROWTH, 0.0025, format="%.4f")
    m_in = s3.slider("EBIT margin", 0.30, 0.50, C.SCENARIOS["Base"]["ebit_margin"], 0.01)
    shift = s4.slider("Growth vs base (pp per year)", -0.10, 0.10, 0.0, 0.01)
    fc = V.forecast(list(np.array(C.SCENARIOS["Base"]["growth"]) + shift), m_in)
    res = V.dcf(fc, w_in, g_in) if w_in > g_in + 0.005 else None
    if res:
        k = st.columns(4)
        k[0].metric("Value per share", f"€{res['value_per_share']:,.0f}", f"{res['value_per_share'] / price - 1:+.0%} vs price")
        k[1].metric("Enterprise value", f"€{res['enterprise_value'] / 1000:,.0f}bn")
        k[2].metric("Terminal value share", f"{res['terminal_share']:.0%}")
        k[3].metric("2031 revenue", f"€{fc['revenue'].iloc[-1] / 1000:,.0f}bn")
    st.dataframe(fc.style.format("{:,.0f}").format({"growth": "{:.1%}"}), width="stretch")

    st.subheader("Scenarios")
    sc = o["scenarios"][["probability", "story", "revenue_2031", "ebit_margin", "enterprise_value", "value_per_share", "terminal_share"]]
    st.dataframe(sc.style.format({"probability": "{:.0%}", "revenue_2031": "{:,.0f}", "ebit_margin": "{:.0%}",
                                  "enterprise_value": "{:,.0f}", "value_per_share": "€{:,.0f}", "terminal_share": "{:.0%}"}),
                 width="stretch")
    st.caption(f"Probability-weighted value €{o['weighted_value']:,.0f}. Comparables (peer median forward P/E "
               f"{o['peer_median_fpe']:.1f}x × ASML forward EPS €{o['fwd_eps']:.0f}) give €{o['comps_value']:,.0f}. "
               f"Target = 50/50 blend = €{o['target_price']:,.0f}.")

    v1, v2 = st.columns(2)
    sg = o["sens_wacc_g"]
    surf = go.Figure(go.Surface(x=[f"{c:.1%}" for c in sg.columns], y=[f"{i:.1%}" for i in sg.index], z=sg.values,
                                colorscale="RdBu", cmid=price, colorbar=dict(title="€/share")))
    surf.add_trace(go.Surface(x=[f"{c:.1%}" for c in sg.columns], y=[f"{i:.1%}" for i in sg.index],
                              z=np.full(sg.shape, price), opacity=0.35, showscale=False, colorscale=[[0, "black"], [1, "black"]]))
    surf.update_layout(title="3D: DCF value vs WACC and terminal growth (grey plane = price)", height=520,
                       scene=dict(xaxis_title="Terminal growth", yaxis_title="WACC", zaxis_title="€ per share"))
    v1.plotly_chart(surf, width="stretch")
    mg = o["sens_margin_growth"]
    v2.plotly_chart(px.imshow(mg.values, x=[f"{s:+.0%}" for s in mg.columns], y=[f"{m:.0%}" for m in mg.index], text_auto=".0f",
                              color_continuous_scale="RdBu", color_continuous_midpoint=price, aspect="auto",
                              labels=dict(x="Growth vs base, pp/yr", y="EBIT margin", color="€/share"),
                              title="DCF value: EBIT margin × growth").update_layout(height=520), width="stretch")

    st.subheader("Peer multiples")
    peers = o["peers_clean"][["name", "currency", "marketCap", "forwardPE", "trailingPE", "enterpriseToRevenue", "enterpriseToEbitda",
                              "revenueGrowth", "operatingMargins", "beta"]]
    st.dataframe(peers.style.format({"marketCap": "{:,.0f}", "forwardPE": "{:.1f}", "trailingPE": "{:.1f}", "enterpriseToRevenue": "{:.1f}",
                                     "enterpriseToEbitda": "{:.1f}", "revenueGrowth": "{:.0%}", "operatingMargins": "{:.0%}", "beta": "{:.2f}"},
                                    na_rep="n/a"), width="stretch")
    st.caption("Tokyo Electron's forward P/E from Yahoo Finance (<8x) looks like a data error and is excluded from the median.")

# ---------------- Monte Carlo ----------------
with tabs[3]:
    a, b, cc = st.columns(3)
    method = a.selectbox("Simulation model", ["garch_fhs", "bootstrap", "gbm"],
                         format_func={"garch_fhs": "GARCH filtered historical simulation (mean-reverting volatility)",
                                      "bootstrap": "Filtered HS at today's volatility (constant)",
                                      "gbm": "Normal returns (GBM) at today's volatility"}.get)
    n = b.select_slider("Paths", [1000, 2500, 5000, 10000, 20000], 10000)
    days = cc.select_slider("Horizon (trading days)", [21, 63, 126, 252], 252)
    paths, hr = simulate(method, n, days)
    d, prices_grid, z = M.density_surface(paths, step=max(days // 40, 2), bins=70)
    keep = d >= max(5, days // 12)
    fig3d = go.Figure(go.Surface(x=d[keep], y=prices_grid, z=z[keep].T, colorscale="Viridis", colorbar=dict(title="density")))
    fig3d.update_layout(title=f"3D Monte Carlo: probability density of ASML price over time ({n:,} paths)", height=620,
                        scene=dict(xaxis_title="Trading days ahead", yaxis_title="Price, €", zaxis_title="Density",
                                   camera=dict(eye=dict(x=1.6, y=-1.6, z=0.9))))
    st.plotly_chart(fig3d, width="stretch")

    t = np.arange(paths.shape[1])
    fan = go.Figure()
    for lo, hi, op in [(0.01, 0.99, 0.15), (0.05, 0.95, 0.25), (0.25, 0.75, 0.4)]:
        fan.add_trace(go.Scatter(x=np.r_[t, t[::-1]], y=np.r_[np.quantile(paths, hi, axis=0), np.quantile(paths, lo, axis=0)[::-1]],
                                 fill="toself", fillcolor=f"rgba(31,95,168,{op})", line=dict(width=0), name=f"{int(lo*100)}–{int(hi*100)}th pct"))
    fan.add_trace(go.Scatter(x=t, y=np.median(paths, axis=0), line=dict(color=BLUE), name="Median"))
    for i in range(15):
        fan.add_trace(go.Scatter(x=t, y=paths[i], line=dict(color="grey", width=0.5), showlegend=False, hoverinfo="skip"))
    fan.add_hline(y=o["target_price"], line_dash="dash", line_color=GREEN, annotation_text="Model target")
    fan.update_layout(title="Fan chart", height=420, xaxis_title="Trading days ahead", yaxis_title="€")
    st.plotly_chart(fan, width="stretch")
    st.subheader("Multi-horizon risk from the simulation")
    st.dataframe(hr.style.format({c: "{:.1%}" for c in hr.columns if c != "horizon_days"}), hide_index=True, width="stretch")

    st.subheader("Monte Carlo DCF")
    mc = o["mc_dcf"]
    h = px.histogram(mc, x="value_per_share", color=mc["china_ban"].map({True: "China ban", False: "No ban"}), nbins=120,
                     barmode="overlay", opacity=0.7, color_discrete_map={"China ban": RED, "No ban": BLUE},
                     labels={"value_per_share": "Value per share, €", "color": ""})
    h.add_vline(x=price, line_color="black", annotation_text=f"Price · P(value>price)={o['mc_prob_above_price']:.1%}")
    st.plotly_chart(h.update_layout(height=380, title=f"{len(mc):,} simulated DCF valuations"), width="stretch")
    smp = mc.sample(3000, random_state=1)
    sc3 = px.scatter_3d(smp, x="wacc", y="ebit_margin", z="value_per_share", color="china_ban",
                        color_discrete_map={True: RED, False: BLUE}, opacity=0.6,
                        labels={"wacc": "WACC", "ebit_margin": "EBIT margin", "value_per_share": "€/share", "china_ban": "China ban"},
                        title="3D: what drives the DCF value (3,000 of the simulations)")
    st.plotly_chart(sc3.update_traces(marker_size=2).update_layout(height=600), width="stretch")

# ---------------- market risk ----------------
with tabs[4]:
    s = o["stats"]
    st.subheader("Return statistics")
    fmt = {k: "{:.1%}" for k in ["ytd_return", "cagr", "vol_annual", "max_drawdown", "worst_day", "best_day"]}
    fmt.update({k: "{:.2f}" for k in ["sharpe", "sortino", "skew", "excess_kurtosis", "beta_vs_stoxx600", "last_price"]})
    fmt.update({"mean_daily": "{:.3%}", "vol_daily": "{:.2%}", "jarque_bera_p": "{:.3f}"})
    s_show = s.rename(index={C.TICKER: "ASML", C.MARKET: "STOXX 600", C.SECTOR: "PHLX Semiconductor"}).copy()
    for col in s_show.columns:
        f = fmt.get(col)
        s_show[col] = [f.format(v) if f and not isinstance(v, str) else str(v) for v in s_show[col]]
    st.dataframe(s_show.T, width="stretch")
    st.subheader("Value at Risk and Expected Shortfall (one day, €100,000 position)")
    vt = o["var_table"]
    st.dataframe(vt.style.format({"level": "{:.0%}", "var_1d": "{:.2%}", "var_10d_sqrt": "{:.2%}", "var_1d_eur": "€{:,.0f}"}),
                 hide_index=True, width="stretch")
    st.caption("10-day figures use the square-root-of-time rule, which assumes independent returns; the Monte Carlo tab shows multi-day risk without it.")
    g1, g2 = st.columns(2)
    rv = o["rolling_vol"].rename(columns={C.TICKER: "ASML", C.MARKET: "STOXX 600", C.SECTOR: "PHLX Semiconductor"}) * 100
    g1.plotly_chart(px.line(rv, title="Rolling 63-day volatility, % annualised", labels={"value": "%", "variable": ""}), width="stretch")
    g2.plotly_chart(px.area(o["drawdown"] * 100, title="Drawdown from peak, %", labels={"value": "%"}).update_traces(line_color=RED)
                    .update_layout(showlegend=False), width="stretch")
    g3, g4 = st.columns(2)
    g3.plotly_chart(px.line(o["rolling_beta"], title="Rolling 126-day beta vs STOXX 600").update_layout(showlegend=False), width="stretch")
    rr = o["returns"]
    hist = px.histogram(rr * 100, nbins=150, histnorm="probability density", log_y=True, title="Return distribution vs normal (log scale)")
    x = np.linspace(rr.min(), rr.max(), 300)
    from scipy import stats as sps
    hist.add_scatter(x=x * 100, y=sps.norm.pdf(x, rr.mean(), rr.std()) / 100, line=dict(color=RED), name="Normal")
    g4.plotly_chart(hist.update_layout(showlegend=False), width="stretch")

# ---------------- backtesting ----------------
with tabs[5]:
    cmp = read_csv("var_model_comparison.csv")
    fcv = read_csv("var_forecasts_99.csv", index_col=0, parse_dates=True)
    if cmp is None:
        st.info("Run `python -m src.report` to compute the backtests.")
    else:
        st.markdown("Each model forecasts tomorrow's VaR using only past data. A model **passes** when the Kupiec test (breach count) "
                    "and the Christoffersen test (no clustering) both have p ≥ 0.05. The Basel traffic light counts 99% breaches "
                    "in the last 250 days (Green ≤ 4, Yellow 5–9, Red ≥ 10).")
        st.dataframe(cmp.style.format({"level": "{:.0%}", "expected": "{:.1f}", "exception_rate": "{:.2%}", "p_kupiec": "{:.3f}",
                                       "p_independence": "{:.3f}", "p_conditional_coverage": "{:.3f}", "avg_VaR": "{:.2%}"}, na_rep=""),
                     hide_index=True, width="stretch")
        fig = go.Figure()
        fig.add_scatter(x=fcv.index, y=fcv["return"] * 100, mode="lines", line=dict(color="#c8c8c8", width=1), name="Daily return")
        for mname, col in [("historical", RED), ("ewma", ORANGE), ("garch_fhs", BLUE)]:
            fig.add_scatter(x=fcv.index, y=-fcv[mname] * 100, mode="lines", line=dict(color=col, width=1.3), name=f"-VaR {mname}")
        exc = fcv[-fcv["return"] > fcv["historical"]]
        fig.add_scatter(x=exc.index, y=exc["return"] * 100, mode="markers", marker=dict(color=RED, size=5), name="Breach (historical)")
        st.plotly_chart(fig.update_layout(title="99% VaR backtest", height=480, yaxis_title="%"), width="stretch")
        cmp["model_level"] = cmp["model"] + " @ " + (cmp["level"] * 100).astype(int).astype(str) + "%"
        bars = px.bar(cmp, x="exceptions", y="model_level", orientation="h", color="verdict",
                      color_discrete_map={"pass": GREEN, "fail": RED}, title="Breaches by model (marker = expected)")
        bars.add_scatter(x=cmp["expected"], y=cmp["model_level"], mode="markers", marker=dict(color="black", symbol="line-ns-open", size=18),
                         name="Expected")
        st.plotly_chart(bars.update_layout(height=420, yaxis_title=""), width="stretch")

# ---------------- stress & events ----------------
with tabs[6]:
    a, b = st.columns(2)
    a.subheader("Worst historical windows")
    a.dataframe(o["hist_stress"].style.format({"worst_return": "{:.1%}"}), hide_index=True, width="stretch")
    b.subheader("Market-shock scenarios (beta-based)")
    b.dataframe(o["beta_stress"].style.format("{:.1%}"), hide_index=True, width="stretch")
    st.subheader("Fundamental stress: China export ban")
    sc = o["scenarios"]
    st.markdown(f"Base-case DCF €{sc.loc['Base', 'value_per_share']:,.0f} → China-ban €{sc.loc['China ban', 'value_per_share']:,.0f} "
                f"(**{o['china_scenario_loss']:.0%}**), from losing ~16% of revenue and a lower margin.")
    st.subheader("Event study (market model vs STOXX 600)")
    ev = o["event_study"]
    st.plotly_chart(px.bar(ev, x="CAR_-1_+1", y="event", orientation="h", color=ev["CAR_-1_+1"] > 0,
                           color_discrete_map={True: GREEN, False: RED}, title="Cumulative abnormal return, days -1 to +1")
                    .update_layout(showlegend=False, height=380, xaxis_tickformat=".0%"), width="stretch")
    st.dataframe(ev.style.format({"raw_return_day0": "{:.2%}", "abnormal_day0": "{:.2%}", "CAR_-1_+1": "{:.2%}", "t_stat": "{:.2f}"}),
                 hide_index=True, width="stretch")
    st.subheader("Ten largest daily moves")
    st.dataframe(o["largest_moves"].style.format("{:.2%}"), width="stretch")

# ---------------- methodology ----------------
with tabs[7]:
    st.markdown(f"""
**Data.** Prices: Yahoo Finance (ASML.AS, STOXX 600, PHLX Semiconductor, peers). Annual financials 2018–2025: SEC EDGAR XBRL (20-F, US GAAP).
2026 quarters and guidance: ASML results releases (links in `data/quarterly_2026.csv`). Event dates: `data/events.csv`.

**Valuation.** Five-year FCFF DCF (2027–2031) from 2026 guidance (€{C.REVENUE_BASE/1000:.1f}bn), tax {C.TAX_RATE:.0%}, D&A {C.DA_PCT:.1%} and capex
{C.CAPEX_PCT:.1%} of sales, working capital {C.NWC_PCT_OF_DELTA:.0%} of incremental sales, Gordon terminal value at {C.TERMINAL_GROWTH:.0%}.
WACC = cost of equity (net cash): rf {C.RISK_FREE:.1%} (German 10Y Bund) + Blume-adjusted beta {o['beta']:.2f} (raw {o['raw_beta']:.2f} vs STOXX 600)
× ERP {C.EQUITY_RISK_PREMIUM:.1%}. Three probability-weighted scenarios; Monte Carlo DCF over growth, margin, WACC, terminal growth and a
25%-probability China ban. Target price = 50% DCF + 50% peer forward P/E. Rating: Buy above +10%, Sell below −10%.

**Risk.** Historical, normal, Student-t and Cornish-Fisher VaR; historical and normal ES. Out-of-sample backtests of historical, EWMA,
GARCH(1,1) and GARCH filtered historical simulation with Kupiec, Christoffersen and Basel traffic-light tests. Monte Carlo price paths
with mean-reverting GARCH volatility. Event study with a market model (estimation window −250 to −20 days).

**Limitations.** The DCF is very sensitive to WACC and terminal assumptions (about 70% of value is terminal). Scenario probabilities and
the China revenue hit are judgement-based. Peer data from Yahoo Finance may contain errors. Not investment advice.
""")
