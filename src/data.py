"""Download prices (Yahoo Finance), annual financials (SEC EDGAR XBRL) and peer multiples.

Usage:  python -m src.data
"""
import json
import re

import pandas as pd
import requests

from config import (DATA_DIR, FX, MARKET, PEERS, SEC_CIK, SEC_USER_AGENT, SECTOR,
                    START_DATE, TICKER)

ALL = [TICKER, MARKET, SECTOR, FX, "^GSPC"] + list(PEERS)

ANNUAL_TAGS = {
    "net_sales": "RevenueFromContractWithCustomerExcludingAssessedTax",
    "gross_profit": "GrossProfit",
    "rnd": "ResearchAndDevelopmentExpense",
    "sga": "SellingGeneralAndAdministrativeExpense",
    "operating_income": "OperatingIncomeLoss",
    "income_tax": "IncomeTaxExpenseBenefit",
    "net_income": "NetIncomeLoss",
    "d_and_a": "DepreciationDepletionAndAmortization",
    "operating_cash_flow": "NetCashProvidedByUsedInOperatingActivities",
    "capex_ppe": "PaymentsToAcquirePropertyPlantAndEquipment",
    "capex_intangibles": "PaymentsToAcquireIntangibleAssets",
    "buybacks": "PaymentsForRepurchaseOfCommonStock",
}
INSTANT_TAGS = {
    "cash": "CashAndCashEquivalentsAtCarryingValue",
    "debt_noncurrent": "LongTermDebtNoncurrent",
    "debt_current": "LongTermDebtCurrent",
    "equity": "StockholdersEquity",
}


def fetch_prices() -> tuple[pd.DataFrame, pd.DataFrame]:
    import yfinance as yf
    raw = yf.download(ALL, start=START_DATE, auto_adjust=True, progress=False)
    return raw["Close"].dropna(how="all"), raw["Volume"].dropna(how="all")


def fetch_annual_financials() -> pd.DataFrame:
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{SEC_CIK:010d}.json"
    facts = requests.get(url, headers={"User-Agent": SEC_USER_AGENT}, timeout=60).json()["facts"]["us-gaap"]
    rows = {}
    for name, tag in ANNUAL_TAGS.items():
        for f in facts.get(tag, {}).get("units", {}).get("EUR", []):
            m = re.fullmatch(r"CY(\d{4})", f.get("frame", ""))
            if m:
                rows.setdefault(int(m.group(1)), {})[name] = f["val"] / 1e6
    for name, tag in INSTANT_TAGS.items():
        for f in facts.get(tag, {}).get("units", {}).get("EUR", []):
            m = re.fullmatch(r"CY(\d{4})Q4I", f.get("frame", ""))
            if m:
                rows.setdefault(int(m.group(1)), {})[name] = f["val"] / 1e6
    df = pd.DataFrame(rows).T.sort_index()
    df = df.loc[df.index >= 2018]
    df["gross_margin"] = df["gross_profit"] / df["net_sales"]
    df["operating_margin"] = df["operating_income"] / df["net_sales"]
    df["capex"] = df["capex_ppe"] + df["capex_intangibles"]
    df["free_cash_flow"] = df["operating_cash_flow"] - df["capex"]
    df["sales_growth"] = df["net_sales"].pct_change()
    df["rnd_pct"] = df["rnd"] / df["net_sales"]
    df.index.name = "year"
    return df


def fetch_peer_multiples() -> pd.DataFrame:
    import yfinance as yf
    keys = ["currency", "marketCap", "enterpriseValue", "trailingPE", "forwardPE", "enterpriseToRevenue",
            "enterpriseToEbitda", "revenueGrowth", "grossMargins", "operatingMargins", "beta"]
    rows = []
    for t, name in {TICKER: "ASML", **PEERS}.items():
        info = yf.Ticker(t).info
        rows.append({"ticker": t, "name": name, **{k: info.get(k) for k in keys}})
    return pd.DataFrame(rows).set_index("ticker")


def main():
    DATA_DIR.mkdir(exist_ok=True)
    prices, volumes = fetch_prices()
    prices.to_csv(DATA_DIR / "prices.csv")
    volumes.to_csv(DATA_DIR / "volumes.csv")
    fin = fetch_annual_financials()
    fin.to_csv(DATA_DIR / "financials_annual.csv")
    peers = fetch_peer_multiples()
    peers.to_csv(DATA_DIR / "peers.csv")
    meta = {"prices_through": str(prices.index.max().date())}
    (DATA_DIR / "meta.json").write_text(json.dumps(meta))
    print(f"Prices {prices.shape} through {meta['prices_through']}; financials {fin.index.min()}-{fin.index.max()}; peers {len(peers)}")


if __name__ == "__main__":
    main()
