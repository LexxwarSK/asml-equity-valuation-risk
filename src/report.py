"""Run the analysis, save tables (CSV), charts (PNG) and a summary for the README.

Usage:  python -m src.report
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import cm

import config as C
from src import analysis
from src import montecarlo as M

BLUE, LBLUE, RED, GREY, GREEN, ORANGE = "#1f5fa8", "#7fb0e0", "#c0504d", "#8c8c8c", "#3a8a5a", "#e08a3a"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 150})


def title(ax, t, sub=None):
    ax.set_title(t, loc="left", fontsize=12, fontweight="bold", pad=18 if sub else 8)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=GREY)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(C.CHART_DIR / name, dpi=150)
    plt.close(fig)


def chart_performance(o):
    p = o["prices"][[C.TICKER, C.MARKET, C.SECTOR]].ffill(limit=5).dropna()
    p = p / p.iloc[0] * 100
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for t, c, lab in [(C.TICKER, BLUE, "ASML"), (C.SECTOR, ORANGE, "PHLX Semiconductor (USD)"), (C.MARKET, GREY, "STOXX Europe 600")]:
        ax.plot(p.index, p[t], color=c, lw=1.6, label=lab)
    ax.set_yscale("log")
    ax.set_ylabel("Indexed to 100 (log)")
    title(ax, "ASML vs benchmarks since 2019", f"Total price return, data through {o['price_date']}")
    ax.legend(frameon=False)
    save(fig, "01_performance.png")


def chart_financials(o):
    fin = o["fin"]
    fc = o["forecasts"]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"width_ratios": [1.6, 1]})
    yrs = list(fin.index)
    ax.bar(yrs, fin["net_sales"] / 1000, color=BLUE, label="Reported")
    ax.bar([2026], [C.REVENUE_BASE / 1000], color=LBLUE, label="2026 guidance midpoint")
    for name, col, ls in [("AI boom", GREEN, "--"), ("Base", BLUE, "-"), ("China ban", RED, ":")]:
        ax.plot([2026] + list(fc[name].index), [C.REVENUE_BASE / 1000] + list(fc[name]["revenue"] / 1000),
                color=col, ls=ls, marker="o", ms=3, lw=1.8, label=f"{name} forecast")
    ax.set_ylabel("Net sales, EUR bn")
    title(ax, "Revenue: history and three scenarios", "SEC 20-F data 2018-2025; forecasts 2027-2031")
    ax.legend(frameon=False, fontsize=8)
    ax2.plot(yrs, fin["gross_margin"] * 100, color=BLUE, marker="o", label="Gross margin")
    ax2.plot(yrs, fin["operating_margin"] * 100, color=ORANGE, marker="o", label="Operating margin")
    ax2.plot(yrs, fin["rnd_pct"] * 100, color=GREY, marker="o", label="R&D % of sales")
    ax2.set_ylabel("%")
    title(ax2, "Margins")
    ax2.legend(frameon=False, fontsize=8)
    save(fig, "02_financials.png")


def chart_football(o):
    ff = o["football_field"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 4))
    for i, row in enumerate(ff.itertuples()):
        ax.barh(i, row.high - row.low, left=row.low, color=LBLUE if "trading" in row.method else BLUE, height=0.5)
        ax.text(row.low - 15, i, f"{row.low:,.0f}", ha="right", va="center", fontsize=8)
        ax.text(row.high + 15, i, f"{row.high:,.0f}", ha="left", va="center", fontsize=8)
    ax.set_yticks(range(len(ff)), ff["method"])
    ax.axvline(o["price"], color=RED, lw=1.5)
    ax.text(o["price"], len(ff) - 0.4, f" Price EUR {o['price']:,.0f}", color=RED, fontsize=9)
    ax.axvline(o["target_price"], color=GREEN, lw=1.5, ls="--")
    ax.text(o["target_price"], len(ff) - 0.4, f" Target EUR {o['target_price']:,.0f}", color=GREEN, fontsize=9)
    ax.set_xlim(ff["low"].min() - 120, ff["high"].max() + 120)
    ax.set_xlabel("EUR per share")
    ax.grid(axis="y", visible=False)
    title(ax, "Valuation football field", "Ranges of value per share by method vs current price")
    save(fig, "03_football_field.png")


def chart_sensitivity(o):
    g = o["sens_wacc_g"]
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(g.values / o["price"] - 1, cmap="RdBu", vmin=-0.6, vmax=0.6, aspect="auto")
    ax.set_xticks(range(len(g.columns)), [f"{c:.1%}" for c in g.columns])
    ax.set_yticks(range(len(g.index)), [f"{w:.1%}" for w in g.index])
    for i in range(g.shape[0]):
        for j in range(g.shape[1]):
            ax.text(j, i, f"{g.values[i, j]:,.0f}", ha="center", va="center", fontsize=7)
    ax.set_xlabel("Terminal growth")
    ax.set_ylabel("WACC")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Upside vs current price")
    title(ax, "Base-case DCF value per share (EUR)", f"Model WACC {o['wacc']:.1%}; price EUR {o['price']:,.0f}")
    save(fig, "04_dcf_sensitivity.png")


def chart_mc_dcf(o):
    v = o["mc_dcf"]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.hist(v.loc[~v.china_ban, "value_per_share"], bins=80, color=BLUE, alpha=0.75, label="No China ban")
    ax.hist(v.loc[v.china_ban, "value_per_share"], bins=80, color=RED, alpha=0.6, label="China ban (25% probability)")
    ax.axvline(o["price"], color="black", lw=1.5)
    ax.text(o["price"], ax.get_ylim()[1] * 0.9, f" Price EUR {o['price']:,.0f}\n P(value > price) = {o['mc_prob_above_price']:.1%}", fontsize=9)
    ax.axvline(v["value_per_share"].median(), color=GREEN, ls="--")
    ax.set_xlabel("DCF value per share, EUR")
    title(ax, f"Monte Carlo DCF: {len(v):,} simulations", "Random growth, margin, WACC, terminal growth and China-ban shock")
    ax.legend(frameon=False)
    save(fig, "05_mc_dcf.png")


def chart_mc_paths_3d(o):
    paths = o["paths_garch_fhs"]
    days, prices, z = M.density_surface(paths, step=7, bins=70)
    keep = days >= 21                       # skip the first weeks, whose narrow peak flattens the rest
    days, z = days[keep], z[keep]
    X, Y = np.meshgrid(days, prices)
    fig = plt.figure(figsize=(11, 6.5))
    ax = fig.add_subplot(121, projection="3d")
    ax.plot_surface(X, Y, z.T, cmap=cm.viridis, linewidth=0, antialiased=True, rstride=1, cstride=1)
    ax.set_xlabel("Trading days ahead")
    ax.set_ylabel("Price, EUR")
    ax.set_zlabel("Probability density")
    ax.view_init(elev=28, azim=-60)
    ax.set_title("3D: distribution of simulated price\n(GARCH filtered historical simulation, 10,000 paths)", fontsize=10, loc="left")
    ax2 = fig.add_subplot(122)
    t = np.arange(paths.shape[1])
    for lo, hi, a in [(0.01, 0.99, 0.15), (0.05, 0.95, 0.25), (0.25, 0.75, 0.4)]:
        ax2.fill_between(t, np.quantile(paths, lo, axis=0), np.quantile(paths, hi, axis=0), color=BLUE, alpha=a, lw=0,
                         label=f"{int(lo*100)}-{int(hi*100)}th pct")
    ax2.plot(t, np.median(paths, axis=0), color=BLUE, lw=1.5, label="Median")
    for k in range(25):
        ax2.plot(t, paths[k], color=GREY, lw=0.4, alpha=0.6)
    ax2.axhline(o["target_price"], color=GREEN, ls="--", lw=1)
    ax2.set_xlabel("Trading days ahead")
    ax2.set_ylabel("EUR")
    ax2.legend(frameon=False, fontsize=8, loc="upper left")
    ax2.set_title("Fan chart of the same simulation", fontsize=10, loc="left")
    save(fig, "06_mc_price_3d.png")


def chart_var_backtest(o):
    fc = o["var_forecasts"][0.99]
    tbl = o["model_cmp"][0.99]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [3, 1.2]})
    ax.plot(fc.index, fc["return"] * 100, color="#c8c8c8", lw=0.6, label="Daily return")
    ax.plot(fc.index, -fc["historical"] * 100, color=RED, lw=1.2, label="-VaR historical 250d")
    ax.plot(fc.index, -fc["garch_fhs"] * 100, color=BLUE, lw=1.2, label="-VaR GARCH filtered HS")
    ax.set_ylabel("%")
    ax.legend(frameon=False, fontsize=8, ncol=3)
    title(ax, "99% one-day VaR backtest", "Out-of-sample: each day's VaR uses only past data")
    names = {"historical": "Historical", "ewma": "EWMA", "garch": "GARCH", "garch_fhs": "GARCH-FHS"}
    cols = [GREEN if v == "pass" else RED for v in tbl["verdict"]]
    ax2.barh([names[i] for i in tbl.index], tbl["exceptions"], color=cols)
    ax2.axvline(tbl["expected"].iloc[0], color="black", ls="--", lw=1)
    ax2.invert_yaxis()
    ax2.set_xlabel("Breaches (dashed = expected)")
    title(ax2, "Green = passes tests")
    save(fig, "07_var_backtest.png")


def chart_risk_dashboard(o):
    fig, axs = plt.subplots(2, 2, figsize=(12, 7))
    rv = o["rolling_vol"]
    for t, c, lab in [(C.TICKER, BLUE, "ASML"), (C.SECTOR, ORANGE, "SOX"), (C.MARKET, GREY, "STOXX 600")]:
        axs[0, 0].plot(rv.index, rv[t] * 100, color=c, lw=1, label=lab)
    axs[0, 0].set_ylabel("%")
    title(axs[0, 0], "Rolling 63-day volatility (annualised)")
    axs[0, 0].legend(frameon=False, fontsize=8)
    axs[0, 1].fill_between(o["drawdown"].index, o["drawdown"] * 100, 0, color=RED, alpha=0.5)
    title(axs[0, 1], "Drawdown from peak, %")
    rb = o["rolling_beta"].dropna()
    axs[1, 0].plot(rb.index, rb, color=BLUE)
    axs[1, 0].axhline(1, color=GREY, ls="--")
    title(axs[1, 0], "Rolling 126-day beta vs STOXX 600")
    r = o["returns"]
    axs[1, 1].hist(r * 100, bins=120, density=True, color=LBLUE, label="ASML daily returns")
    x = np.linspace(r.min(), r.max(), 300)
    from scipy import stats
    axs[1, 1].plot(x * 100, stats.norm.pdf(x, r.mean(), r.std()) / 100, color=RED, label="Normal fit")
    axs[1, 1].set_yscale("log")
    axs[1, 1].set_ylim(1e-4, None)
    title(axs[1, 1], f"Fat tails: excess kurtosis {o['stats'].loc[C.TICKER, 'excess_kurtosis']:.1f}")
    axs[1, 1].legend(frameon=False, fontsize=8)
    save(fig, "08_risk_overview.png")


def chart_events(o):
    ev = o["event_study"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    cols = [RED if v < 0 else GREEN for v in ev["CAR_-1_+1"]]
    labels = [f"{d}  {e.split(';')[0]}" for d, e in zip(ev["date"], ev["event"])]
    ax.barh(range(len(ev)), ev["CAR_-1_+1"] * 100, color=cols, height=0.55)
    for i, (v, s) in enumerate(zip(ev["CAR_-1_+1"], ev["significant_5pct"])):
        ax.text(v * 100 + (0.2 if v > 0 else -0.2), i, f"{v:+.1%}{' *' if s else ''}",
                ha="left" if v > 0 else "right", va="center", fontsize=8)
    ax.set_yticks(range(len(ev)), labels, fontsize=8)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlim(min(ev["CAR_-1_+1"].min() * 100 - 2.5, -3), max(ev["CAR_-1_+1"].max() * 100 + 2.5, 3))
    ax.set_xlabel("Cumulative abnormal return, %")
    ax.grid(axis="y", visible=False)
    title(ax, "Event study: abnormal return around results and export-control news",
          "Days -1 to +1, market model vs STOXX 600; * = significant at 5%")
    save(fig, "09_event_study.png")


def main():
    C.OUTPUT_DIR.mkdir(exist_ok=True)
    C.CHART_DIR.mkdir(parents=True, exist_ok=True)
    o = analysis.run()

    o["stats"].to_csv(C.OUTPUT_DIR / "risk_statistics.csv")
    o["scenarios"].to_csv(C.OUTPUT_DIR / "dcf_scenarios.csv")
    for k, fc in o["forecasts"].items():
        fc.to_csv(C.OUTPUT_DIR / f"forecast_{k.lower().replace(' ', '_')}.csv")
    o["sens_wacc_g"].to_csv(C.OUTPUT_DIR / "sensitivity_wacc_growth.csv")
    o["sens_margin_growth"].to_csv(C.OUTPUT_DIR / "sensitivity_margin_growth.csv")
    o["football_field"].to_csv(C.OUTPUT_DIR / "football_field.csv", index=False)
    o["var_table"].to_csv(C.OUTPUT_DIR / "var_es.csv", index=False)
    pd.concat(o["model_cmp"], names=["level"]).to_csv(C.OUTPUT_DIR / "var_model_comparison.csv")
    o["var_forecasts"][0.99].to_csv(C.OUTPUT_DIR / "var_forecasts_99.csv")
    o["hist_stress"].to_csv(C.OUTPUT_DIR / "historical_stress.csv", index=False)
    o["event_study"].to_csv(C.OUTPUT_DIR / "event_study.csv", index=False)
    o["horizon_garch_fhs"].to_csv(C.OUTPUT_DIR / "mc_horizon_risk.csv", index=False)
    o["mc_dcf"]["value_per_share"].describe(percentiles=[.05, .25, .5, .75, .95]).to_csv(C.OUTPUT_DIR / "mc_dcf_summary.csv")
    o["peers_clean"].to_csv(C.OUTPUT_DIR / "peers.csv")

    for fn in [chart_performance, chart_financials, chart_football, chart_sensitivity, chart_mc_dcf,
               chart_mc_paths_3d, chart_var_backtest, chart_risk_dashboard, chart_events]:
        fn(o)

    s = o["stats"].loc[C.TICKER]
    cmp99 = o["model_cmp"][0.99]
    summary = {
        "price_date": str(o["price_date"]), "price": round(o["price"], 2),
        "rating": o["rating"], "target_price": round(o["target_price"], 0), "upside": round(o["upside"], 4),
        "dcf_weighted": round(o["weighted_value"], 0), "comps_value": round(o["comps_value"], 0),
        "peer_median_forward_pe": round(o["peer_median_fpe"], 1), "asml_forward_pe": round(o["price"] / o["fwd_eps"], 1),
        "wacc": round(o["wacc"], 4), "raw_beta": round(o["raw_beta"], 2), "adjusted_beta": round(o["beta"], 2),
        "implied_growth_5y": round(o["implied_growth"], 4),
        "mc_prob_above_price": round(o["mc_prob_above_price"], 4),
        "china_ban_value_hit": round(o["china_scenario_loss"], 4),
        "vol_annual": round(s["vol_annual"], 4), "max_drawdown": round(s["max_drawdown"], 4),
        "excess_kurtosis": round(s["excess_kurtosis"], 2), "ytd": round(s["ytd_return"], 4),
        "var99_hist": round(o["var_table"].query("level==0.99 and method=='Historical'")["var_1d"].iloc[0], 4),
        "es99_hist": round(o["var_table"].query("level==0.99 and method=='ES historical'")["var_1d"].iloc[0], 4),
        "breaches_hist_99": int(cmp99.loc["historical", "exceptions"]), "breaches_fhs_99": int(cmp99.loc["garch_fhs", "exceptions"]),
        "expected_99": round(float(cmp99["expected"].iloc[0]), 1),
        "mc_var99_1y": round(float(o["horizon_garch_fhs"].query("horizon_days==252")["VaR_99"].iloc[0]), 4),
        "mc_prob_loss_20_1y": round(float(o["horizon_garch_fhs"].query("horizon_days==252")["prob_loss_20pct"].iloc[0]), 4),
    }
    (C.OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
