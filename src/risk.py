"""Single-stock risk analytics for ASML: statistics, VaR/ES, backtests, stress, event study."""
import numpy as np
import pandas as pd
from scipy import stats

from config import MARKET, SECTOR, TICKER, TRADING_DAYS


def load_prices(data_dir) -> pd.DataFrame:
    return pd.read_csv(data_dir / "prices.csv", index_col=0, parse_dates=True).sort_index()


def returns(prices: pd.Series) -> pd.Series:
    return prices.dropna().pct_change().dropna()


def aligned_returns(prices: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """Returns of two series on common trading days (forward-fill holidays, max 5 days)."""
    p = prices[[a, b]].ffill(limit=5).dropna()
    return p.pct_change().dropna()


# ---------- descriptive statistics ----------

def max_drawdown(p: pd.Series) -> tuple[float, pd.Timestamp, pd.Timestamp]:
    p = p.dropna()
    dd = p / p.cummax() - 1
    trough = dd.idxmin()
    peak = p.loc[:trough].idxmax()
    return float(dd.min()), peak, trough


def beta(prices: pd.DataFrame, asset: str, bench: str) -> float:
    r = aligned_returns(prices, asset, bench)
    c = np.cov(r[asset], r[bench])
    return float(c[0, 1] / c[1, 1])


def stats_table(prices: pd.DataFrame, rf: float, ytd_start: str) -> pd.DataFrame:
    rows = []
    for t in [TICKER, MARKET, SECTOR]:
        p = prices[t].dropna()
        r = returns(p)
        mdd, peak, trough = max_drawdown(p)
        vol = r.std() * np.sqrt(TRADING_DAYS)
        ann = r.mean() * TRADING_DAYS
        before = p[p.index < ytd_start]
        rows.append({
            "series": t, "last_price": p.iloc[-1],
            "ytd_return": p.iloc[-1] / before.iloc[-1] - 1 if len(before) else np.nan,
            "cagr": (p.iloc[-1] / p.iloc[0]) ** (TRADING_DAYS / len(r)) - 1,
            "mean_daily": r.mean(), "vol_daily": r.std(), "vol_annual": vol,
            "sharpe": (ann - rf) / vol, "sortino": (ann - rf) / (r[r < 0].std() * np.sqrt(TRADING_DAYS)),
            "max_drawdown": mdd, "mdd_peak": peak.date(), "mdd_trough": trough.date(),
            "skew": stats.skew(r), "excess_kurtosis": stats.kurtosis(r),
            "worst_day": r.min(), "worst_day_date": r.idxmin().date(),
            "best_day": r.max(), "best_day_date": r.idxmax().date(),
            "beta_vs_stoxx600": beta(prices, t, MARKET) if t != MARKET else 1.0,
            "jarque_bera_p": stats.jarque_bera(r).pvalue,
        })
    return pd.DataFrame(rows).set_index("series")


def rolling_vol(prices: pd.Series, window: int = 63) -> pd.Series:
    return returns(prices).rolling(window).std() * np.sqrt(TRADING_DAYS)


def rolling_beta(prices: pd.DataFrame, window: int = 126) -> pd.Series:
    r = aligned_returns(prices, TICKER, MARKET)
    return r[TICKER].rolling(window).cov(r[MARKET]) / r[MARKET].rolling(window).var()


# ---------- VaR / ES ----------

def var_hist(r, level):
    return float(-np.quantile(r, 1 - level))


def es_hist(r, level):
    cut = np.quantile(r, 1 - level)
    return float(-r[r <= cut].mean())


def var_normal(r, level):
    return float(-(r.mean() + stats.norm.ppf(1 - level) * r.std()))


def es_normal(r, level):
    z = stats.norm.ppf(1 - level)
    return float(-(r.mean() - r.std() * stats.norm.pdf(z) / (1 - level)))


def var_student_t(r, level):
    df, loc, scale = stats.t.fit(r)
    return float(-stats.t.ppf(1 - level, df, loc, scale))


def var_cornish_fisher(r, level):
    z = stats.norm.ppf(1 - level)
    s, k = stats.skew(r), stats.kurtosis(r)
    zc = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36
    v = float(-(r.mean() + zc * r.std()))
    return v if v > 0 else np.nan


def var_table(r: pd.Series, levels, position_eur: float) -> pd.DataFrame:
    rows = []
    for lvl in levels:
        for name, fn in [("Historical", var_hist), ("Normal", var_normal),
                         ("Student-t", var_student_t), ("Cornish-Fisher", var_cornish_fisher)]:
            v = fn(r, lvl)
            rows.append({"level": lvl, "method": name, "var_1d": v, "var_10d_sqrt": v * np.sqrt(10),
                         "var_1d_eur": v * position_eur})
        rows.append({"level": lvl, "method": "ES historical", "var_1d": es_hist(r, lvl),
                     "var_10d_sqrt": es_hist(r, lvl) * np.sqrt(10), "var_1d_eur": es_hist(r, lvl) * position_eur})
        rows.append({"level": lvl, "method": "ES normal", "var_1d": es_normal(r, lvl),
                     "var_10d_sqrt": es_normal(r, lvl) * np.sqrt(10), "var_1d_eur": es_normal(r, lvl) * position_eur})
    return pd.DataFrame(rows)


def kupiec_pof(x: int, n: int, level: float) -> dict:
    p = 1 - level
    if n == 0:
        return {"exceptions": 0, "observations": 0, "expected": 0.0, "LR": np.nan, "p_value": np.nan}
    ph = x / n
    ll0 = (n - x) * np.log(1 - p) + x * np.log(p)
    ll1 = ((n - x) * np.log(1 - ph) if ph < 1 else 0) + (x * np.log(ph) if x > 0 else 0)
    lr = -2 * (ll0 - ll1)
    return {"exceptions": x, "observations": n, "expected": n * p, "LR": lr,
            "p_value": float(1 - stats.chi2.cdf(lr, 1))}


def basel_traffic_light(exceptions_250: int) -> str:
    """Basel Committee traffic-light zones for a 99% VaR over 250 days."""
    if exceptions_250 <= 4:
        return "Green"
    if exceptions_250 <= 9:
        return "Yellow"
    return "Red"


# ---------- stress ----------

def historical_stress(r: pd.Series, horizons=(1, 5, 20, 60)) -> pd.DataFrame:
    w = (1 + r).cumprod()
    rows = []
    for h in horizons:
        x = w / w.shift(h) - 1
        rows.append({"horizon_days": h, "worst_return": float(x.min()), "window_end": x.idxmin().date()})
    return pd.DataFrame(rows)


def beta_stress(beta_mkt: float, shocks=(-0.05, -0.10, -0.20, -0.30)) -> pd.DataFrame:
    return pd.DataFrame({"market_shock": shocks, "asml_expected": [beta_mkt * s for s in shocks]})


# ---------- event study ----------

def event_study(prices: pd.DataFrame, events: pd.DataFrame, est_window=(-250, -20),
                car_window=(-1, 1)) -> pd.DataFrame:
    """Market-model abnormal returns (vs STOXX 600) around each event date."""
    r = aligned_returns(prices, TICKER, MARKET)
    out = []
    for _, ev in events.iterrows():
        d = pd.Timestamp(ev["date"])
        pos = r.index.searchsorted(d)
        if pos >= len(r) or pos + est_window[0] < 0:
            continue
        est = r.iloc[pos + est_window[0]: pos + est_window[1]]
        b, a = np.polyfit(est[MARKET], est[TICKER], 1)
        resid_sd = (est[TICKER] - (a + b * est[MARKET])).std()
        win = r.iloc[max(pos + car_window[0], 0): pos + car_window[1] + 1]
        ar = win[TICKER] - (a + b * win[MARKET])
        day0 = r.iloc[pos]
        ar0 = day0[TICKER] - (a + b * day0[MARKET])
        car = ar.sum()
        t_stat = car / (resid_sd * np.sqrt(len(win)))
        out.append({"date": r.index[pos].date(), "event": ev["event"], "type": ev["type"],
                    "raw_return_day0": day0[TICKER], "abnormal_day0": ar0, "CAR_-1_+1": car,
                    "t_stat": t_stat, "significant_5pct": abs(t_stat) > 1.96})
    return pd.DataFrame(out)


def largest_moves(prices: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    r = aligned_returns(prices, TICKER, MARKET)
    idx = r[TICKER].abs().nlargest(n).index
    return pd.DataFrame({"asml": r.loc[idx, TICKER], "stoxx600": r.loc[idx, MARKET]}).sort_index()
