"""
hayek_basket.py - the Hayekian alternative: a token redeemable in a fixed basket of raw
materials (Hayek 1943) instead of one indexed to the CPI.

The basket unit holds fixed quantities q_i of N commodities, chosen so that each is worth
1/N of the unit in the base month:   q_i = (1/N) / p_{i,0}
Dollar price of the unit:            B_t = sum_i q_i * p_{i,t}      (B_0 = 1)
Value share of commodity i at t:     w_{i,t} = q_i * p_{i,t} / B_t

A supply shock that raises commodity j's price by s moves the basket by w_{j,t} * s
(diversification), a single-commodity standard by s, and the CPI only through
pass-through, which we estimate for oil by OLS on US data:
    dln I_t = a + month effects + b0 * dln oil_t + b1 * dln oil_{t-1} + b2 * dln oil_{t-2} + e_t
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BASKET = ["wheat", "maize", "sugar", "cotton", "copper", "rubber", "oil"]


def build_basket(prices: pd.DataFrame, base: str, members=BASKET) -> tuple[pd.Series, pd.DataFrame]:
    base = pd.Timestamp(base)
    p = prices.loc[prices.index >= base, list(members)].dropna()
    q = (1.0 / len(members)) / p.iloc[0]
    value = p * q
    basket = value.sum(axis=1).rename("Hayek basket")
    shares = value.div(basket, axis=0)
    return basket, shares


def index_from(series: pd.Series, base: str) -> pd.Series:
    s = series[series.index >= pd.Timestamp(base)].dropna()
    return s / s.iloc[0]


def annual_vol(series: pd.Series) -> float:
    return float(np.log(series.dropna()).diff().std() * np.sqrt(12))


def diversification(prices: pd.DataFrame, basket: pd.Series, members=BASKET) -> dict:
    vols = {m: annual_vol(prices[m].loc[basket.index]) for m in members}
    avg = float(np.mean(list(vols.values())))
    b = annual_vol(basket)
    return {"average_single_commodity_vol_%": 100 * avg, "basket_vol_%": 100 * b,
            "vol_reduction_%": 100 * (1 - b / avg),
            **{f"vol_{m}_%": 100 * v for m, v in vols.items()}}


def oil_passthrough(cpi: pd.Series, oil: pd.Series, start: str = "2014-02-01", lags: int = 2) -> dict:
    """OLS of monthly CPI log change on current and lagged oil log changes + month dummies."""
    df = pd.DataFrame({"dcpi": np.log(cpi).diff(), "doil": np.log(oil).diff()})
    for k in range(1, lags + 1):
        df[f"doil_l{k}"] = df["doil"].shift(k)
    df = df[(df.index >= pd.Timestamp(start))].dropna()
    oil_cols = ["doil"] + [f"doil_l{k}" for k in range(1, lags + 1)]
    month_d = pd.get_dummies(df.index.month, prefix="m", drop_first=True).astype(float)
    X = np.column_stack([np.ones(len(df)), df[oil_cols].values, month_d.values])
    y = df["dcpi"].values
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    s2 = resid @ resid / (len(y) - X.shape[1])
    cov = s2 * np.linalg.inv(X.T @ X)
    w = np.zeros(X.shape[1]); w[1:1 + len(oil_cols)] = 1
    b_sum = float(w @ beta)
    se = float(np.sqrt(w @ cov @ w))
    r2 = 1 - resid.var() / y.var()
    return {"sample": f"{df.index[0]:%Y-%m} to {df.index[-1]:%Y-%m}", "n": len(y),
            "passthrough_sum": b_sum, "se": se, "r2": float(r2)}


def oil_shock(shares: pd.DataFrame, passthrough: float, shock: float = 1.0) -> dict:
    """Immediate % impact on each standard of oil rising by `shock` (1.0 = doubling)."""
    w_oil = float(shares["oil"].iloc[-1])
    return {"oil_shock_%": 100 * shock,
            "oil_value_share_in_basket_%": 100 * w_oil,
            "CPI_flatcoin_%": 100 * (np.exp(passthrough * np.log(1 + shock)) - 1),
            "Hayek_basket_coin_%": 100 * w_oil * shock,
            "oil_only_coin_%": 100 * shock,
            "gold_coin_%": 0.0}


def episode(series: dict, start: str, end: str) -> pd.DataFrame:
    rows = []
    for name, s in series.items():
        a, b = s.loc[pd.Timestamp(start)], s.loc[pd.Timestamp(end)]
        rows.append({"asset": name, f"change_{start[:7]}_to_{end[:7]}_%": 100 * (b / a - 1)})
    return pd.DataFrame(rows).set_index("asset")
