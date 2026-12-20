# ASML: Equity Valuation & Risk Analysis

Equity research and market-risk analysis of **ASML Holding** (Euronext Amsterdam: ASML), the sole maker of EUV lithography machines used to produce the most advanced AI chips.

**Interactive report (rotate the 3D charts, hover for values):** https://lexxwarsk.github.io/asml-equity-valuation-risk/
**Live dashboard with sliders:** https://asml-valuation-risk.streamlit.app

**Excel DCF model with live formulas:** [`excel/ASML_DCF_Model.xlsx`](excel/ASML_DCF_Model.xlsx) (change WACC, growth or scenario and the target price updates).

The images below are static previews. Every chart is interactive in the report and the dashboard.

> **Question:** Does ASML's share price already reflect the AI-driven demand boom, and how much value is at risk from tighter China export controls?

## Key findings (data through 18 December 2026)

| | |
| --- | --- |
| Share price | €1,323 |
| Probability-weighted DCF | €785 |
| Peer forward P/E value | €917 |
| **Model target / rating** | **€851 / Sell (−36%)** |
| Price-implied revenue growth | ~28% a year for 5 years at a 42% EBIT margin |
| China-ban scenario vs base | −25% of DCF value |
| 99% one-day VaR / ES (historical) | 6.2% / 8.4% |

1. **The price embeds very strong growth.** A reverse DCF shows that €1,323 requires about 28% revenue growth a year for five years at a 42% margin, or a cost of capital near 8% instead of the model's 10.6%. Management's own outlook (supply short of demand in 2027–28) supports a strong 2027, but not necessarily five years of it.
2. **Valuation hinges on the discount rate.** About 70% of DCF value is terminal value. At 8% WACC and 3.5% terminal growth the base case reaches about €1,300; at 10.6% it is €785. In a 20,000-run Monte Carlo DCF, only 1% of outcomes exceed today's price.
3. **China is the main fundamental risk.** A MATCH Act–style ban (about 16% of revenue lost, lower margin) cuts value by a quarter versus the base case.
4. **Standard VaR models fail at 99%.** ASML's returns have fat tails (excess kurtosis 3.2). Over about 1,790 days, historical VaR had 27 breaches vs 18 expected; EWMA and normal GARCH did worse (38–40). Only **GARCH filtered historical simulation** passed the Kupiec and Christoffersen tests and sits in the Basel **green** zone. At 95%, EWMA and GARCH pass.
5. **Volatility is elevated.** Current EWMA volatility is about 53% annualised vs a 38% long-run level, so the Monte Carlo one-year 99% VaR (66%) is far above what a constant-volatility model would show for a calm period.
6. **Results days move the stock more than headlines.** The only statistically significant abnormal return among the events studied was around the Q3 2026 results (−9.0% over three days); the December MATCH Act warning produced −1.4%.

![Valuation football field](outputs/charts/03_football_field.png)
![Revenue scenarios](outputs/charts/02_financials.png)
![DCF sensitivity](outputs/charts/04_dcf_sensitivity.png)
![Monte Carlo DCF](outputs/charts/05_mc_dcf.png)
![3D Monte Carlo of price](outputs/charts/06_mc_price_3d.png)
![VaR backtest](outputs/charts/07_var_backtest.png)
![Risk overview](outputs/charts/08_risk_overview.png)
![Event study](outputs/charts/09_event_study.png)

## What is in the project

| Part | Content |
| --- | --- |
| Financials | SEC 20-F data 2018–2025, 2026 quarters, margins, cash flow, buybacks |
| DCF | 5-year FCFF model, CAPM WACC with estimated and Blume-adjusted beta, Gordon terminal value |
| Scenarios | Base, AI boom and China ban with probabilities and narratives |
| Sensitivity | WACC × terminal growth and margin × growth grids, 3D value surface |
| Reverse DCF | Growth the current price requires |
| Comparables | Applied Materials, Lam Research, KLA, Tokyo Electron (forward P/E, EV/Sales, EV/EBITDA) |
| Monte Carlo DCF | 20,000 draws of growth, margin, WACC, terminal growth and a China-ban shock |
| Return statistics | Volatility, Sharpe, Sortino, drawdown, beta, skew, kurtosis, Jarque-Bera |
| VaR / ES | Historical, normal, Student-t, Cornish-Fisher VaR; historical and normal Expected Shortfall |
| Backtesting | Historical, EWMA, GARCH(1,1), GARCH filtered HS; Kupiec, Christoffersen, Basel traffic light |
| Monte Carlo price paths | 10,000 paths with mean-reverting GARCH volatility and bootstrapped shocks; 3D density surface, fan chart, multi-horizon VaR |
| Stress testing | Worst historical windows, beta-based market shocks, China-ban fundamental stress |
| Event study | Market-model abnormal returns around results and export-control news |

The dashboard has eight tabs, all built with Streamlit and Plotly: overview, financials, interactive DCF with sliders, 3D Monte Carlo, market risk, VaR backtesting, stress and events, methodology.

## Data

- Prices: Yahoo Finance (ASML.AS, STOXX Europe 600, PHLX Semiconductor, peers, EUR/USD).
- Annual financials: SEC EDGAR XBRL `companyfacts` (ASML files a 20-F under US GAAP).
- 2026 quarters and guidance: ASML results releases, links in [`data/quarterly_2026.csv`](data/quarterly_2026.csv).
- Event dates and sources: [`data/events.csv`](data/events.csv).
- Assumptions (risk-free rate, ERP, scenarios, tax, capex): [`config.py`](config.py).

## How to run

```bash
pip install -r requirements.txt
python -m src.data        # download prices, SEC financials, peer multiples
python -m src.report      # tables in outputs/, charts in outputs/charts/
python -m pytest -q       # unit tests
streamlit run app.py      # dashboard
```

## Structure

```
config.py            all assumptions
src/data.py          Yahoo Finance + SEC EDGAR download
src/valuation.py     DCF, scenarios, sensitivity, reverse DCF, Monte Carlo DCF
src/risk.py          statistics, VaR/ES, Kupiec, Basel zones, stress, event study
src/var_models.py    EWMA, GARCH(1,1), filtered HS, Christoffersen test
src/montecarlo.py    price-path simulation and 3D density surface
src/analysis.py      runs everything (shared by report and dashboard)
src/report.py        CSV tables, PNG charts, summary.json
app.py               Streamlit dashboard
excel/               formula-driven DCF workbook and the script that builds it
tests/               unit tests
```

## Limitations

- The DCF is very sensitive to WACC and terminal value; small changes move the target by hundreds of euros.
- Scenario probabilities and the China revenue hit are judgement calls, not estimates.
- Beta is estimated against STOXX 600; a global index or sector beta would give a different WACC.
- Peer data from Yahoo Finance can be wrong (Tokyo Electron's forward P/E is excluded as an outlier).
- Monte Carlo paths have no expected-return drift, so they measure risk, not a price forecast.
- Event study covers five events, too few for strong conclusions.

## Disclaimer

Educational project. Not investment advice.
