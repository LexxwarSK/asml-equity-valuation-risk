"""Assumptions and settings. Every number used in the valuation lives here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"

START_DATE = "2019-01-01"
TICKER = "ASML.AS"                       # Euronext Amsterdam, EUR
MARKET = "^STOXX"                        # STOXX Europe 600
SECTOR = "^SOX"                          # PHLX Semiconductor index (USD)
PEERS = {"AMAT": "Applied Materials", "LRCX": "Lam Research",
         "KLAC": "KLA", "8035.T": "Tokyo Electron"}
FX = "EURUSD=X"

SEC_CIK = 937966
SEC_USER_AGENT = "Viacheslav Kosianchuk aghanimuser@gmail.com"

TRADING_DAYS = 252
VAR_LEVELS = (0.95, 0.99)
BACKTEST_WINDOW = 250

# ---------------- valuation (EUR millions) ----------------
SHARES_M = 383.0            # basic shares implied by Q3 2026 EPS (4,960 / 12.95)
NET_CASH = 12_735 - 1_963   # Q3 2026 cash + ST investments minus total debt (Yahoo Finance, latest quarter)
BASE_YEAR = 2026
REVENUE_BASE = 44_500       # FY2026 guidance midpoint (EUR 44-45bn)
TAX_RATE = 0.17             # ~2025 effective rate (2,013 / 11,623)
DA_PCT = 0.025              # D&A as % of revenue (2025: 1,026 / 32,667 = 3.1%, falling with scale)
CAPEX_PCT = 0.045           # capex incl. intangibles as % of revenue (2023-25 avg ~5.6%)
NWC_PCT_OF_DELTA = 0.10     # working capital tied up per EUR of extra revenue

# Cost of capital (CAPM)
RISK_FREE = 0.034           # German 10Y Bund, ~3.4% in Oct-Dec 2026
EQUITY_RISK_PREMIUM = 0.055
BETA_OVERRIDE = None        # None = use the beta estimated vs STOXX 600 from the data
TERMINAL_GROWTH = 0.03
FORECAST_YEARS = [2027, 2028, 2029, 2030, 2031]

# 2027 base growth is anchored to the Q4 2026 run-rate (EUR 14.7bn x 4 = ~59bn) and to the
# market's forward P/E (~23x at ~EUR 1,320 implies 2027 EPS of ~57, i.e. revenue of ~EUR 57-59bn).
SCENARIOS = {
    "Base": {"growth": [0.28, 0.15, 0.08, 0.06, 0.05], "ebit_margin": 0.42, "prob": 0.50,
             "story": "Supply-limited AI demand: 2027 revenue ~EUR 57bn, then normalising growth"},
    "AI boom": {"growth": [0.35, 0.22, 0.12, 0.08, 0.06], "ebit_margin": 0.45, "prob": 0.25,
                "story": "Capacity added beyond plan, High-NA adoption, richer mix"},
    "China ban": {"growth": [0.075, 0.12, 0.08, 0.06, 0.05], "ebit_margin": 0.38, "prob": 0.25,
                  "story": "MATCH Act passes: ~16% of revenue lost vs base (Bernstein worst case), lower utilisation"},
}
BLUME_ADJUST_BETA = True    # adjusted beta = 0.67 x raw + 0.33 (standard practice, pulls beta toward 1)

# Monte Carlo DCF
MC_DCF_SIMS = 20_000
MC_CHINA_BAN_PROB = 0.25
MC_CHINA_REVENUE_HIT = 0.16

# Monte Carlo price paths
MC_PATHS = 10_000
MC_HORIZON_DAYS = 252
