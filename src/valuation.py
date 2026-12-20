"""DCF valuation: scenarios, sensitivity, reverse DCF, comparables and Monte Carlo DCF."""
import numpy as np
import pandas as pd

import config as C


def adjusted_beta(raw: float) -> float:
    return 0.67 * raw + 0.33 if C.BLUME_ADJUST_BETA else raw


def wacc(beta: float) -> float:
    """ASML is effectively debt-free (net cash), so WACC = cost of equity (CAPM)."""
    return C.RISK_FREE + beta * C.EQUITY_RISK_PREMIUM


def forecast(growth: list[float], ebit_margin: float, revenue_base: float = C.REVENUE_BASE) -> pd.DataFrame:
    rev, prev = [], revenue_base
    for g in growth:
        prev = prev * (1 + g)
        rev.append(prev)
    df = pd.DataFrame({"revenue": rev}, index=C.FORECAST_YEARS)
    df["growth"] = growth
    df["ebit"] = df["revenue"] * ebit_margin
    df["nopat"] = df["ebit"] * (1 - C.TAX_RATE)
    df["d_and_a"] = df["revenue"] * C.DA_PCT
    df["capex"] = df["revenue"] * C.CAPEX_PCT
    df["delta_nwc"] = df["revenue"].diff().fillna(df["revenue"].iloc[0] - revenue_base) * C.NWC_PCT_OF_DELTA
    df["fcff"] = df["nopat"] + df["d_and_a"] - df["capex"] - df["delta_nwc"]
    return df


def dcf(fc: pd.DataFrame, r: float, g: float = C.TERMINAL_GROWTH) -> dict:
    t = np.arange(1, len(fc) + 1)
    disc = (1 + r) ** -t
    pv_fcff = float((fc["fcff"].values * disc).sum())
    tv = fc["fcff"].iloc[-1] * (1 + g) / (r - g)
    pv_tv = tv * disc[-1]
    ev = pv_fcff + pv_tv
    equity = ev + C.NET_CASH
    return {"pv_fcff": pv_fcff, "pv_terminal": pv_tv, "terminal_share": pv_tv / ev,
            "enterprise_value": ev, "equity_value": equity, "value_per_share": equity / C.SHARES_M}


def scenario_table(r: float) -> tuple[pd.DataFrame, dict]:
    rows, forecasts = [], {}
    for name, sc in C.SCENARIOS.items():
        fc = forecast(sc["growth"], sc["ebit_margin"])
        forecasts[name] = fc
        res = dcf(fc, r)
        rows.append({"scenario": name, "probability": sc["prob"], "story": sc["story"],
                     "revenue_2031": fc["revenue"].iloc[-1], "ebit_margin": sc["ebit_margin"], **res})
    df = pd.DataFrame(rows).set_index("scenario")
    return df, forecasts


def sensitivity_grid(fc: pd.DataFrame, waccs, growths) -> pd.DataFrame:
    return pd.DataFrame([[dcf(fc, w, g)["value_per_share"] if w > g + 0.005 else np.nan for g in growths]
                         for w in waccs], index=waccs, columns=growths)


def margin_growth_grid(r: float, margins, growth_shifts) -> pd.DataFrame:
    base = np.array(C.SCENARIOS["Base"]["growth"])
    return pd.DataFrame([[dcf(forecast(list(base + s), m), r)["value_per_share"] for s in growth_shifts]
                         for m in margins], index=margins, columns=growth_shifts)


def reverse_dcf(price: float, r: float, margin: float) -> float:
    """Uniform 5-year revenue growth that justifies the current share price."""
    lo, hi = -0.3, 0.8
    for _ in range(80):
        mid = (lo + hi) / 2
        v = dcf(forecast([mid] * 5, margin), r)["value_per_share"]
        lo, hi = (mid, hi) if v < price else (lo, mid)
    return (lo + hi) / 2


def comparables(peers: pd.DataFrame, fwd_eps_2027: float) -> pd.DataFrame:
    """Peer multiples. Forward P/E below 8x is treated as a data error (excluded from the median)."""
    p = peers.copy()
    p.loc[p["forwardPE"] < 8, "forwardPE"] = np.nan
    return p


def monte_carlo_dcf(r_mean: float, n: int = C.MC_DCF_SIMS, seed: int = 7) -> pd.DataFrame:
    """Vectorised DCF over random draws of growth, margin, WACC, terminal growth and a China-ban shock."""
    rng = np.random.default_rng(seed)
    base = np.array(C.SCENARIOS["Base"]["growth"])
    growth_shift = rng.normal(0.0, 0.04, n)                  # +/- 4pp per year on the base path
    margin = np.clip(rng.normal(C.SCENARIOS["Base"]["ebit_margin"], 0.03, n), 0.28, 0.52)
    r = np.clip(rng.normal(r_mean, 0.01, n), 0.06, 0.16)
    g = rng.uniform(0.02, 0.04, n)
    g = np.minimum(g, r - 0.02)
    china = rng.random(n) < C.MC_CHINA_BAN_PROB

    years = len(base)
    growth = base[None, :] + growth_shift[:, None]
    level = np.cumprod(1 + growth, axis=1) * C.REVENUE_BASE
    level = level * np.where(china, 1 - C.MC_CHINA_REVENUE_HIT, 1.0)[:, None]
    prev = np.concatenate([np.full((n, 1), C.REVENUE_BASE), level[:, :-1]], axis=1)
    nopat = level * margin[:, None] * (1 - C.TAX_RATE)
    fcff = nopat + level * (C.DA_PCT - C.CAPEX_PCT) - (level - prev) * C.NWC_PCT_OF_DELTA
    t = np.arange(1, years + 1)
    disc = (1 + r[:, None]) ** -t[None, :]
    pv = (fcff * disc).sum(axis=1)
    tv = fcff[:, -1] * (1 + g) / (r - g) * disc[:, -1]
    value = (pv + tv + C.NET_CASH) / C.SHARES_M
    return pd.DataFrame({"value_per_share": value, "growth_shift": growth_shift, "ebit_margin": margin,
                         "wacc": r, "terminal_growth": g, "china_ban": china})
