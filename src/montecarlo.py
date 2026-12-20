"""Monte Carlo simulation of ASML price paths, used for multi-day VaR and the 3D distribution chart."""
import numpy as np
import pandas as pd

from src.var_models import ewma_variance, fit_garch, garch_variance


def simulate_paths(r: pd.Series, s0: float, days: int, n: int, method: str = "garch_fhs",
                   seed: int = 11) -> np.ndarray:
    """Return an (n, days+1) array of simulated prices.

    method:
      garch_fhs  GARCH(1,1) volatility that starts at today's level and mean-reverts, with shocks
                 bootstrapped from historical standardised residuals (default, used for the 3D chart)
      gbm        normal returns, volatility = current EWMA estimate (lambda 0.94)
      bootstrap  filtered historical simulation: historical standardised residuals re-scaled to
                 current EWMA volatility, so fat tails and today's volatility level are both kept
    """
    rng = np.random.default_rng(seed)
    x = r.dropna().values
    if method == "garch_fhs":
        # GARCH(1,1) variance that mean-reverts toward its long-run level, shocks drawn from
        # historical standardised residuals (filtered historical simulation)
        prm = fit_garch(x)
        s2_in = garch_variance(x, prm["omega"], prm["alpha"], prm["beta"])
        z_hist = x / np.sqrt(s2_in[:-1])
        z_hist = (z_hist - z_hist.mean()) / z_hist.std()
        s2 = np.full(n, s2_in[-1])
        log_r = np.empty((n, days))
        for d in range(days):
            ret = rng.choice(z_hist, size=n) * np.sqrt(s2)
            log_r[:, d] = np.log1p(np.clip(ret, -0.95, None))
            s2 = prm["omega"] + prm["alpha"] * ret**2 + prm["beta"] * s2
        paths = s0 * np.exp(np.cumsum(log_r, axis=1))
        return np.hstack([np.full((n, 1), s0), paths])
    s2 = ewma_variance(x, 0.94)
    sigma_now = np.sqrt(s2[-1])
    if method == "gbm":
        z = rng.standard_normal((n, days))
        log_r = -0.5 * sigma_now**2 + sigma_now * z
    else:
        std_resid = x / np.sqrt(s2[:-1])
        std_resid = (std_resid - std_resid.mean()) / std_resid.std()
        draws = rng.choice(std_resid, size=(n, days), replace=True)
        log_r = np.log1p(np.clip(draws * sigma_now, -0.95, None))
    paths = s0 * np.exp(np.cumsum(log_r, axis=1))
    return np.hstack([np.full((n, 1), s0), paths])


def horizon_risk(paths: np.ndarray, s0: float, horizons=(1, 10, 21, 63, 126, 252), level=0.99) -> pd.DataFrame:
    rows = []
    for h in horizons:
        ret = paths[:, h] / s0 - 1
        q = np.quantile(ret, 1 - level)
        rows.append({"horizon_days": h, f"VaR_{int(level*100)}": -q, "ES": -ret[ret <= q].mean(),
                     "p5": np.quantile(ret, 0.05), "median": np.median(ret), "p95": np.quantile(ret, 0.95),
                     "prob_loss_20pct": (ret < -0.2).mean()})
    return pd.DataFrame(rows)


def density_surface(paths: np.ndarray, step: int = 5, bins: int = 80, clip=(0.01, 0.99)):
    """Probability density of the price at each horizon: x = day, y = price, z = density."""
    lo, hi = np.quantile(paths[:, -1], clip[0]), np.quantile(paths[:, -1], clip[1])
    lo = min(lo, paths[:, 0].min() * 0.9)
    edges = np.linspace(lo, hi, bins + 1)
    centers = (edges[:-1] + edges[1:]) / 2
    days = np.arange(step, paths.shape[1], step)
    z = np.array([np.histogram(paths[:, d], bins=edges, density=True)[0] for d in days])
    return days, centers, z
