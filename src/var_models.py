"""Volatility-adaptive VaR models and their validation.

Models compared (all one-day, forecast for day t using data up to t-1):
    historical   rolling-window historical simulation (the baseline that fails)
    ewma         RiskMetrics EWMA volatility, normal quantile
    garch        GARCH(1,1) volatility (own QMLE fit), normal quantile
    garch_fhs    filtered historical simulation: GARCH volatility x empirical
                 quantile of standardised residuals (keeps fat tails)

Validation: Kupiec unconditional coverage, Christoffersen independence and
conditional coverage tests.
"""
import numpy as np
import pandas as pd
from scipy import optimize, stats

from src.risk import kupiec_pof  # noqa: E402


# ---------- volatility models ----------

def ewma_variance(r: np.ndarray, lam: float = 0.94, init: float | None = None) -> np.ndarray:
    """sigma2[t] is the variance forecast for day t using returns up to t-1."""
    sigma2 = np.empty(len(r) + 1)
    sigma2[0] = init if init is not None else np.var(r[:30])
    for t in range(len(r)):
        sigma2[t + 1] = lam * sigma2[t] + (1 - lam) * r[t] ** 2
    return sigma2


def garch_variance(r: np.ndarray, omega: float, alpha: float, beta: float) -> np.ndarray:
    """GARCH(1,1) filter. sigma2[t] is the forecast for day t (length len(r)+1)."""
    sigma2 = np.empty(len(r) + 1)
    sigma2[0] = np.var(r)
    for t in range(len(r)):
        sigma2[t + 1] = omega + alpha * r[t] ** 2 + beta * sigma2[t]
    return sigma2


def fit_garch(r: np.ndarray) -> dict:
    """Gaussian quasi-maximum-likelihood fit of a zero-mean GARCH(1,1)."""
    r = np.asarray(r, dtype=float)
    var = np.var(r)

    def nll(params):
        omega, alpha, beta = params
        if omega <= 0 or alpha < 0 or beta < 0 or alpha + beta >= 0.999:
            return 1e10
        s2 = garch_variance(r, omega, alpha, beta)[:-1]
        return 0.5 * np.sum(np.log(s2) + r**2 / s2)

    best = None
    for a0, b0 in [(0.05, 0.90), (0.10, 0.85), (0.15, 0.75)]:
        x0 = [var * (1 - a0 - b0), a0, b0]
        res = optimize.minimize(nll, x0, method="Nelder-Mead",
                                options={"xatol": 1e-10, "fatol": 1e-8, "maxiter": 4000})
        if best is None or res.fun < best.fun:
            best = res
    omega, alpha, beta = best.x
    return {"omega": omega, "alpha": alpha, "beta": beta,
            "persistence": alpha + beta,
            "long_run_vol_annual": np.sqrt(omega / (1 - alpha - beta) * 252)}


# ---------- rolling VaR forecasts ----------

def var_forecasts(returns: pd.Series, level: float, window: int = 250,
                  refit_every: int = 21, lam: float = 0.94) -> pd.DataFrame:
    """Out-of-sample one-day VaR (positive number = loss) for each model."""
    r = returns.dropna()
    x = r.values
    n = len(x)
    q = 1 - level
    z = stats.norm.ppf(q)

    out = {name: np.full(n, np.nan) for name in ["historical", "ewma", "garch", "garch_fhs"]}

    # EWMA run once over the whole sample (it only uses the past)
    ewma_s2 = ewma_variance(x, lam)

    params, resid_q = None, None
    for t in range(window, n):
        past = x[t - window:t]
        out["historical"][t] = -np.quantile(past, q)
        out["ewma"][t] = -z * np.sqrt(ewma_s2[t])

        if params is None or (t - window) % refit_every == 0:
            # expanding estimation sample: GARCH needs more data than one year
            params = fit_garch(x[:t])
            s2_in = garch_variance(x[:t], params["omega"], params["alpha"], params["beta"])
            std_resid = x[:t] / np.sqrt(s2_in[:-1])
            resid_q = np.quantile(std_resid[-window * 2:], q)
        s2 = garch_variance(x[:t], params["omega"], params["alpha"], params["beta"])[-1]
        out["garch"][t] = -z * np.sqrt(s2)
        out["garch_fhs"][t] = -resid_q * np.sqrt(s2)

    df = pd.DataFrame(out, index=r.index)
    df["return"] = r
    return df.iloc[window:]


# ---------- validation tests ----------

def christoffersen(exceptions: np.ndarray, level: float) -> dict:
    """Independence test (do breaches cluster?) and conditional coverage test."""
    e = np.asarray(exceptions, dtype=int)
    prev, curr = e[:-1], e[1:]
    n00 = np.sum((prev == 0) & (curr == 0))
    n01 = np.sum((prev == 0) & (curr == 1))
    n10 = np.sum((prev == 1) & (curr == 0))
    n11 = np.sum((prev == 1) & (curr == 1))
    pi0 = n01 / (n00 + n01) if (n00 + n01) else 0.0
    pi1 = n11 / (n10 + n11) if (n10 + n11) else 0.0
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)

    def ll(p, a, b):  # a failures-of-0 count, b successes count, guarded logs
        return (a * np.log(1 - p) if a and p < 1 else 0.0) + (b * np.log(p) if b and p > 0 else 0.0)

    lr_ind = -2 * (ll(pi, n00 + n10, n01 + n11) - ll(pi0, n00, n01) - ll(pi1, n10, n11))
    lr_ind = max(lr_ind, 0.0)
    kup = kupiec_pof(int(e.sum()), len(e), level)
    lr_cc = kup["LR"] + lr_ind
    return {"LR_ind": lr_ind, "p_independence": float(1 - stats.chi2.cdf(lr_ind, 1)),
            "LR_cc": lr_cc, "p_conditional_coverage": float(1 - stats.chi2.cdf(lr_cc, 2)),
            "breach_after_breach": n11}


def compare_models(returns: pd.Series, level: float, window: int = 250) -> tuple[pd.DataFrame, pd.DataFrame]:
    fc = var_forecasts(returns, level, window)
    rows = []
    for model in ["historical", "ewma", "garch", "garch_fhs"]:
        exc = (-fc["return"] > fc[model]).values
        kup = kupiec_pof(int(exc.sum()), len(exc), level)
        chr_ = christoffersen(exc, level)
        passed = kup["p_value"] >= 0.05 and chr_["p_independence"] >= 0.05
        rows.append({"model": model, "exceptions": kup["exceptions"], "expected": kup["expected"],
                     "exception_rate": kup["exceptions"] / kup["observations"],
                     "p_kupiec": kup["p_value"], "p_independence": chr_["p_independence"],
                     "p_conditional_coverage": chr_["p_conditional_coverage"],
                     "avg_VaR": fc[model].mean(),
                     "verdict": "pass" if passed else "fail"})
    return pd.DataFrame(rows).set_index("model"), fc
