"""One function that runs every calculation; shared by the report and the dashboard."""
import json

import numpy as np
import pandas as pd

import config as C
from src import montecarlo as M
from src import risk, valuation as V, var_models as VM


def run(price_paths: bool = True, model_backtests: bool = True) -> dict:
    p = risk.load_prices(C.DATA_DIR)
    fin = pd.read_csv(C.DATA_DIR / "financials_annual.csv", index_col=0)
    q = pd.read_csv(C.DATA_DIR / "quarterly_2026.csv")
    peers = pd.read_csv(C.DATA_DIR / "peers.csv", index_col=0)
    events = pd.read_csv(C.DATA_DIR / "events.csv")
    meta = json.loads((C.DATA_DIR / "meta.json").read_text())

    asml = p[C.TICKER].dropna()
    price = float(asml.iloc[-1])
    r = risk.returns(asml)
    year = asml.index.max().year

    out = {"prices": p, "fin": fin, "quarterly": q, "peers": peers, "meta": meta, "price": price,
           "returns": r, "price_date": asml.index.max().date()}

    # ----- risk statistics -----
    out["stats"] = risk.stats_table(p, C.RISK_FREE, f"{year}-01-01")
    raw_beta = float(out["stats"].loc[C.TICKER, "beta_vs_stoxx600"])
    beta = V.adjusted_beta(raw_beta)
    wacc = V.wacc(beta)
    out.update(raw_beta=raw_beta, beta=beta, wacc=wacc)

    # ----- valuation -----
    sc, fcs = V.scenario_table(wacc)
    out["scenarios"], out["forecasts"] = sc, fcs
    out["weighted_value"] = float((sc["value_per_share"] * sc["probability"]).sum())
    out["implied_growth"] = V.reverse_dcf(price, wacc, C.SCENARIOS["Base"]["ebit_margin"])
    waccs = np.round(np.arange(0.075, 0.1275, 0.005), 4)
    growths = np.round(np.arange(0.02, 0.0451, 0.005), 4)
    out["sens_wacc_g"] = V.sensitivity_grid(fcs["Base"], waccs, growths)
    out["sens_margin_growth"] = V.margin_growth_grid(wacc, np.round(np.arange(0.34, 0.4801, 0.02), 2),
                                                     np.round(np.arange(-0.06, 0.0601, 0.02), 2))
    mc = V.monte_carlo_dcf(wacc)
    out["mc_dcf"] = mc
    out["mc_prob_above_price"] = float((mc["value_per_share"] > price).mean())

    peers_c = peers.copy()
    peers_c.loc[peers_c["forwardPE"] < 8, "forwardPE"] = np.nan          # data error filter (Tokyo Electron)
    peer_only = peers_c.drop(index=C.TICKER)
    fwd_eps = price / peers.loc[C.TICKER, "forwardPE"]
    out["fwd_eps"] = fwd_eps
    out["peer_median_fpe"] = float(peer_only["forwardPE"].median())
    out["peer_median_ev_sales"] = float(peer_only["enterpriseToRevenue"].median())
    out["comps_value"] = out["peer_median_fpe"] * fwd_eps
    out["peers_clean"] = peers_c
    out["target_price"] = 0.5 * out["weighted_value"] + 0.5 * out["comps_value"]
    up = out["target_price"] / price - 1
    out["upside"] = up
    out["rating"] = "Buy" if up > 0.10 else ("Sell" if up < -0.10 else "Hold")
    out["football_field"] = pd.DataFrame([
        {"method": "52-week trading range", "low": asml.iloc[-252:].min(), "high": asml.iloc[-252:].max()},
        {"method": "DCF scenarios (China ban - AI boom)", "low": sc["value_per_share"].min(), "high": sc["value_per_share"].max()},
        {"method": "Monte Carlo DCF (5th-95th pct)", "low": mc["value_per_share"].quantile(0.05), "high": mc["value_per_share"].quantile(0.95)},
        {"method": "DCF WACC 9-12%, g 2.5-3.5%", "low": out["sens_wacc_g"].loc[0.12, 0.025], "high": out["sens_wacc_g"].loc[0.09, 0.035]},
        {"method": "Peer forward P/E (min-max)", "low": peer_only["forwardPE"].min() * fwd_eps, "high": peer_only["forwardPE"].max() * fwd_eps},
    ])

    # ----- market risk -----
    position = 100_000
    out["var_table"] = risk.var_table(r, C.VAR_LEVELS, position)
    out["hist_stress"] = risk.historical_stress(r)
    out["beta_stress"] = risk.beta_stress(raw_beta)
    out["rolling_vol"] = pd.DataFrame({t: risk.rolling_vol(p[t]) for t in [C.TICKER, C.MARKET, C.SECTOR]})
    out["rolling_beta"] = risk.rolling_beta(p)
    out["drawdown"] = asml / asml.cummax() - 1
    out["event_study"] = risk.event_study(p, events)
    out["largest_moves"] = risk.largest_moves(p)
    out["china_scenario_loss"] = sc.loc["China ban", "value_per_share"] / sc.loc["Base", "value_per_share"] - 1

    if model_backtests:
        cmp, fcs_var = {}, {}
        for lvl in C.VAR_LEVELS:
            cmp[lvl], fcs_var[lvl] = VM.compare_models(r, lvl, C.BACKTEST_WINDOW)
            last = fcs_var[lvl].iloc[-250:]
            cmp[lvl]["breaches_last_250d"] = [int((-last["return"] > last[m]).sum()) for m in cmp[lvl].index]
            if lvl == 0.99:
                cmp[lvl]["basel_zone"] = cmp[lvl]["breaches_last_250d"].map(risk.basel_traffic_light)
        out["model_cmp"], out["var_forecasts"] = cmp, fcs_var
        out["garch"] = VM.fit_garch(r.values)

    if price_paths:
        for method in ["garch_fhs", "bootstrap", "gbm"]:
            paths = M.simulate_paths(r, price, C.MC_HORIZON_DAYS, C.MC_PATHS, method)
            out[f"paths_{method}"] = paths
            out[f"horizon_{method}"] = M.horizon_risk(paths, price)
    return out
