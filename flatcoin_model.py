"""
flatcoin_model.py - the theoretical flatcoin and the metrics used to compare assets.

THE MODEL
---------
I_t      CPI-U index (not seasonally adjusted) in month t
pi_t     monthly inflation           pi_t = I_t / I_{t-1} - 1
P_t      flatcoin redemption price   P_t = P_{t-1} * (1 + pi_t),   P_0 = $1.00
         which solves to             P_t = I_t / I_0
V_t      real value (purchasing power, in base-month dollars) of holding one unit of an
         asset whose dollar price is X_t:     V_t = (X_t / X_0) / (I_t / I_0)

For the flatcoin X_t = P_t, so V_t = 1 in every month: one token always buys the same CPI
basket. For cash X_t = 1; for a dollar stablecoin X_t = its market price (about $1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ----------------------------------------------------------------------------- core model
def monthly_inflation(cpi: pd.Series) -> pd.Series:
    """pi_t = I_t / I_{t-1} - 1"""
    return cpi.pct_change()


def flatcoin_price(cpi: pd.Series, base: str, p0: float = 1.0) -> pd.Series:
    """
    Redemption price of the theoretical flatcoin, applied month by month exactly as a
    smart contract would:  P_t = P_{t-1} * (1 + pi_t), starting at p0 in the base month.
    """
    base = pd.Timestamp(base)
    pi = monthly_inflation(cpi)[cpi.index >= base]
    prices, p = [], p0
    for t, rate in pi.items():
        if t > base:
            p = p * (1.0 + rate)
        prices.append(p)
    return pd.Series(prices, index=pi.index, name="Flatcoin price ($)")


def real_value(nominal: pd.Series, cpi: pd.Series, base: str) -> pd.Series:
    """Purchasing power of one unit bought in the base month, in base-month dollars."""
    base = pd.Timestamp(base)
    idx = nominal.index[(nominal.index >= base) & nominal.index.isin(cpi.index)]
    x = nominal.loc[idx]
    i = cpi.loc[idx]
    return (x / x.iloc[0]) / (i / i.iloc[0])


def constant(value: float, index: pd.Index, name: str) -> pd.Series:
    return pd.Series(value, index=index, name=name)


# ----------------------------------------------------------------------------- metrics
def asset_metrics(real: pd.Series) -> dict:
    """
    real: purchasing-power series V_t that starts at 1.
    purchasing_power_preserved  V_T, in %
    annualised_real_return      V_T^(12/n) - 1, in %
    max_real_drawdown           worst fall from a previous peak of V, in %
    real_volatility             st. dev. of monthly log changes of V x sqrt(12), in %
    """
    real = real.dropna()
    n = len(real) - 1
    v_end = real.iloc[-1] / real.iloc[0]
    dd = real / real.cummax() - 1
    vol = np.log(real).diff().std() * np.sqrt(12)
    return {
        "start": real.index[0].strftime("%Y-%m"),
        "end": real.index[-1].strftime("%Y-%m"),
        "months": n,
        "purchasing_power_preserved_%": 100 * v_end,
        "annualised_real_return_%": 100 * (v_end ** (12 / n) - 1) if n > 0 else np.nan,
        "max_real_drawdown_%": 100 * dd.min(),
        "real_volatility_%": 100 * (0.0 if np.isnan(vol) else vol),
    }


def tracking_vs_flatcoin(asset_price: pd.Series, cpi: pd.Series) -> tuple[pd.DataFrame, dict]:
    """
    Compare a real CPI-linked token with a theoretical flatcoin launched in the same month at
    the token's own first observed price:  target_t = X_0 * I_t / I_0.

    gap_t           X_t / target_t - 1  (negative = token worth less than it should)
    tracking error  annualised st. dev. of (monthly token return - monthly CPI inflation)
    """
    idx = asset_price.dropna().index.intersection(cpi.index)
    x = asset_price.loc[idx]
    target = x.iloc[0] * cpi.loc[idx] / cpi.loc[idx].iloc[0]
    gap = x / target - 1
    diff = x.pct_change() - cpi.loc[idx].pct_change()
    df = pd.DataFrame({"token_price": x, "flatcoin_target": target, "gap": gap})
    stats = {
        "start": idx[0].strftime("%Y-%m"),
        "end": idx[-1].strftime("%Y-%m"),
        "tracking_error_annual_%": 100 * diff.std() * np.sqrt(12),
        "mean_gap_%": 100 * gap.mean(),
        "mean_abs_gap_%": 100 * gap.abs().mean(),
        "max_abs_gap_%": 100 * gap.abs().max(),
        "final_gap_%": 100 * gap.iloc[-1],
        "token_change_%": 100 * (x.iloc[-1] / x.iloc[0] - 1),
        "cpi_change_%": 100 * (cpi.loc[idx].iloc[-1] / cpi.loc[idx].iloc[0] - 1),
    }
    return df, stats


def negative_adjustment_share(cpi: pd.Series, start: str, end: str | None = None) -> dict:
    """How often the flatcoin's monthly price adjustment is negative (NSA seasonality)."""
    pi = monthly_inflation(cpi)
    pi = pi[(pi.index > pd.Timestamp(start)) & (pi.index <= pd.Timestamp(end or pi.index[-1]))]
    neg = pi[pi < 0]
    return {"months": len(pi), "negative_months": len(neg),
            "share_negative_%": 100 * len(neg) / len(pi),
            "largest_cut_%": 100 * pi.min(), "largest_rise_%": 100 * pi.max(),
            "mean_abs_adjustment_%": 100 * pi.abs().mean()}


# ----------------------------------------------------------------------------- self-test
def self_test() -> None:
    """Checks that the code implements the model exactly. Raises AssertionError if not."""
    idx = pd.date_range("2020-01-01", periods=5, freq="MS")
    cpi = pd.Series([100.0, 101.0, 100.5, 103.0, 104.0], index=idx)
    p = flatcoin_price(cpi, "2020-01-01")
    assert np.allclose(p.values, cpi.values / 100.0), "recursive rule must equal I_t/I_0"
    v = real_value(p, cpi, "2020-01-01")
    assert np.allclose(v.values, 1.0), "flatcoin real value must be exactly 1"
    cash = real_value(constant(1.0, idx, "cash"), cpi, "2020-01-01")
    assert np.isclose(cash.iloc[-1], 100 / 104), "cash loses 1 - I_0/I_T"
    m = asset_metrics(v)
    assert np.isclose(m["purchasing_power_preserved_%"], 100) and np.isclose(m["max_real_drawdown_%"], 0)
    df, st = tracking_vs_flatcoin(p * 1.0, cpi)
    assert np.isclose(st["max_abs_gap_%"], 0), "a perfect tracker has zero gap"


if __name__ == "__main__":
    self_test()
    print("flatcoin_model self-test passed")
