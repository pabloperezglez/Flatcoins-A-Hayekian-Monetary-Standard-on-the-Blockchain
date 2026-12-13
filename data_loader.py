"""
data_loader.py - every dataset used in the flatcoin experiment.

Each loader reads a cached CSV from ./data. With refresh=True it first downloads a fresh
copy from the original public source, so the whole experiment can be updated to the
latest CPI release with:   python run_all.py --refresh

Sources (all free, no API key needed)
-------------------------------------
CPI-U, all items, NOT seasonally adjusted (BLS series CUUR0000SA0, FRED id CPIAUCNS).
    The same index Frax FPI uses.
3-month Treasury bill rate, secondary market (FRED id TB3MS) - the yield a fully
    reserved issuer could earn on its collateral.
IMF primary commodity prices (FRED): wheat, maize, sugar, cotton, copper, rubber.
Gold (monthly, USD/oz) and WTI crude oil (monthly, USD/bbl): GitHub "datasets" mirrors.
Crypto prices (USDC, Bitcoin, Frax Price Index): DefiLlama coins API, which serves
    CoinGecko prices with full history for free (CoinGecko's free API only gives 365 days).
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"
LLAMA_URL = "https://coins.llama.fi/chart/coingecko:{coin}?start={start}&span={span}&period=730h"
GITHUB_URLS = {
    "gold": "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv",
    "wti": "https://raw.githubusercontent.com/datasets/oil-prices/main/data/wti-monthly.csv",
}

# Hayek (1943) proposed a unit defined as "so much wheat, plus so much sugar, plus so much
# copper ...". We use six IMF series of storable, internationally traded raw materials,
# plus crude oil.
COMMODITY_IDS = {
    "wheat": "PWHEAMTUSDM",
    "maize": "PMAIZMTUSDM",
    "sugar": "PSUGAISAUSDM",
    "cotton": "PCOTTINDUSDM",
    "copper": "PCOPPUSDM",
    "rubber": "PRUBBUSDM",
}
COINS = {"usdc": ("usd-coin", "2018-10-31"),
         "btc": ("bitcoin", "2014-12-31"),
         "fpi": ("frax-price-index", "2022-04-30")}


# ----------------------------------------------------------------------------- helpers
def _download(url: str) -> str:
    import requests  # imported here so the cached run works without requests installed
    r = requests.get(url, timeout=60, headers={"User-Agent": "flatcoin-student-project"})
    r.raise_for_status()
    return r.text


def _refresh(path: Path, fetch) -> None:
    """Download a fresh copy into `path`; if that fails, keep the cached file and say so."""
    try:
        fetch()
    except Exception as exc:  # network down, site changed, rate limit ...
        if not path.exists():
            raise
        print(f"[data] could not refresh {path.name} ({exc.__class__.__name__}); using the cached copy")


def _month_start(idx) -> pd.DatetimeIndex:
    """Label every observation by the first day of its calendar month (FRED convention)."""
    return pd.DatetimeIndex(idx).to_period("M").to_timestamp()


# ----------------------------------------------------------------------------- FRED
def fred(series_id: str, start: str = "2014-01-01", refresh: bool = False) -> pd.Series:
    """Monthly FRED series as a float Series indexed by month start. Blank values -> NaN."""
    path = DATA_DIR / f"fred_{series_id}.csv"
    if refresh or not path.exists():
        _refresh(path, lambda: path.write_text(_download(FRED_URL.format(sid=series_id, start=start))))
    df = pd.read_csv(path)
    date_col = df.columns[0]
    s = pd.to_numeric(df[series_id], errors="coerce")
    s.index = _month_start(pd.to_datetime(df[date_col]))
    s.name = series_id
    return s.sort_index()


def load_cpi(refresh: bool = False) -> tuple[pd.Series, list[pd.Timestamp]]:
    """
    CPI-U NSA. Returns (cpi, filled_months).

    BLS never published an October 2025 index (data collection stopped during the
    2025 federal government shutdown). We fill such gaps by geometric interpolation
    between the neighbouring months and report which months were filled.
    """
    cpi = fred("CPIAUCNS", start="1990-01-01", refresh=refresh)
    cpi = cpi[cpi.index >= "1990-01-01"]
    full = pd.date_range(cpi.index.min(), cpi.last_valid_index(), freq="MS")
    cpi = cpi.reindex(full)
    missing = list(cpi.index[cpi.isna()])
    cpi = np.exp(np.log(cpi).interpolate())   # geometric interpolation
    cpi.name = "CPI-U NSA"
    return cpi, missing


def load_tbill(refresh: bool = False) -> pd.Series:
    """3-month T-bill rate, % per year."""
    return fred("TB3MS", refresh=refresh)


# ----------------------------------------------------------------------------- commodities
def _github_monthly(name: str, refresh: bool = False) -> pd.Series:
    path = DATA_DIR / f"github_{name}_monthly.csv"
    if refresh or not path.exists():
        def fetch():
            df = pd.read_csv(io.StringIO(_download(GITHUB_URLS[name])))
            df[df["Date"] >= "2007-01"].to_csv(path, index=False)
        _refresh(path, fetch)
    df = pd.read_csv(path)
    s = pd.Series(df["Price"].astype(float).values, index=_month_start(pd.to_datetime(df["Date"])))
    s.name = name
    return s.groupby(level=0).last().sort_index()


def load_commodities(refresh: bool = False) -> pd.DataFrame:
    """Monthly USD prices: wheat, maize, sugar, cotton, copper, rubber, oil (WTI), gold."""
    cols = {name: fred(sid, refresh=refresh) for name, sid in COMMODITY_IDS.items()}
    cols["oil"] = _github_monthly("wti", refresh)
    cols["gold"] = _github_monthly("gold", refresh)
    df = pd.DataFrame(cols)
    return df[df.index >= "2014-01-01"]


# ----------------------------------------------------------------------------- crypto
def _assign_nearest_month_end(ts: pd.Series) -> pd.Series:
    """
    DefiLlama returns one price roughly every 730 hours (= 1/12 year). Assign each
    observation to the calendar month whose last day is nearest, keep one price per
    month, and forward-fill a month that received none.
    """
    t = pd.to_datetime(ts.index, unit="s", utc=True).tz_localize(None)
    this_end = t.to_period("M").to_timestamp(how="end").normalize()
    prev_end = (t.to_period("M") - 1).to_timestamp(how="end").normalize()
    use_prev = (t - prev_end) < (this_end - t)
    month = np.where(use_prev, (t.to_period("M") - 1).to_timestamp(), t.to_period("M").to_timestamp())
    dist = np.where(use_prev, (t - prev_end).days, (this_end - t).days)
    df = pd.DataFrame({"month": month, "dist": dist, "price": ts.values})
    df = df.sort_values(["month", "dist"]).groupby("month").first()
    s = df["price"]
    full = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    return s.reindex(full).ffill()


def load_coin(key: str, refresh: bool = False, end: str = "2026-11-30") -> pd.Series:
    """Month-end USD price of a token (usdc, btc, fpi), indexed by month start."""
    coin, start = COINS[key]
    path = DATA_DIR / f"llama_{coin}.csv"
    if refresh or not path.exists():
        def fetch():
            import json
            t0 = int(pd.Timestamp(start, tz="UTC").timestamp())
            span = int((pd.Timestamp.now(tz="UTC") - pd.Timestamp(start, tz="UTC")).days / 30.4167)
            payload = json.loads(_download(LLAMA_URL.format(coin=coin, start=t0, span=span)))
            prices = payload["coins"][f"coingecko:{coin}"]["prices"]
            pd.DataFrame(prices)[["timestamp", "price"]].to_csv(path, index=False)
        _refresh(path, fetch)
    df = pd.read_csv(path)
    s = pd.Series(df["price"].astype(float).values, index=df["timestamp"].astype("int64").values)
    out = _assign_nearest_month_end(s)
    out.name = key
    return out


def load_usdc_svb_daily() -> pd.Series:
    """Daily USDC prices 6-19 March 2023 (Silicon Valley Bank failure), cached only."""
    df = pd.read_csv(DATA_DIR / "llama_usd-coin_daily_2023-03.csv")
    s = pd.Series(df["price"].values, index=pd.DatetimeIndex(pd.to_datetime(df["timestamp"], unit="s")).normalize())
    s.name = "USDC daily"
    return s


# ----------------------------------------------------------------------------- everything
def load_all(refresh: bool = False) -> dict:
    cpi, filled = load_cpi(refresh)
    return {
        "cpi": cpi,
        "cpi_filled_months": filled,
        "tbill": load_tbill(refresh),
        "commodities": load_commodities(refresh),
        "usdc": load_coin("usdc", refresh),
        "btc": load_coin("btc", refresh),
        "fpi": load_coin("fpi", refresh),
        "usdc_svb": load_usdc_svb_daily(),
    }


if __name__ == "__main__":
    d = load_all()
    print("CPI:", d["cpi"].index.min().date(), "->", d["cpi"].index.max().date(),
          "| filled:", [m.strftime("%Y-%m") for m in d["cpi_filled_months"]])
    for k in ("tbill", "usdc", "btc", "fpi"):
        print(f"{k}: {d[k].index.min().date()} -> {d[k].index.max().date()}  n={d[k].size}")
    print(d["commodities"].tail(3))
