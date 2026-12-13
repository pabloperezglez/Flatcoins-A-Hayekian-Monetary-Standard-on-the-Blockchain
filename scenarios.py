"""
scenarios.py - stress scenarios for the flatcoin.

1. Inflation regimes (Monte Carlo). Monthly log inflation follows an AR(1) process with the
   seasonal pattern of CPI-U NSA, calibrated on 2000-2026 US data:
        x_t = mu + s_{m(t)} + u_t,        u_t = phi * u_{t-1} + sigma * eps_t
   mu = ln(1 + g)/12 sets the regime's average annual inflation g; s_m are calendar-month
   effects; phi and sigma come from the data. The flatcoin price is P_t = exp(sum x).
2. Reserve adequacy (historical). A flatcoin 100% backed by 3-month T-bills: reserves earn
   the T-bill rate, liabilities grow with CPI. Collateral ratio CR_t = R_t / P_t.
   A $1 stablecoin with the same reserves has CR_t = R_t / 1.
3. Deflation. July 2008 - July 2009, the last time US CPI fell for several months.
   Compares the symmetric rule with a $1.00 floor and a "never goes down" ratchet.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from flatcoin_model import flatcoin_price, monthly_inflation

REGIMES = {"Deflation (-2%)": -0.02, "Low (2%)": 0.02, "High (8%)": 0.08, "Very high (20%)": 0.20}


# ----------------------------------------------------------------------------- 1. regimes
def calibrate_inflation(cpi: pd.Series, start: str = "2000-01-01", end: str | None = None) -> dict:
    x = np.log(cpi).diff()
    x = x[(x.index >= pd.Timestamp(start)) & (x.index <= pd.Timestamp(end or x.index[-1]))].dropna()
    seasonal = x.groupby(x.index.month).mean() - x.mean()
    y = x - x.mean() - seasonal.reindex(x.index.month).values
    phi = float(np.sum(y.values[1:] * y.values[:-1]) / np.sum(y.values[:-1] ** 2))
    resid = y.values[1:] - phi * y.values[:-1]
    return {"phi": phi, "sigma": float(resid.std(ddof=1)), "seasonal": seasonal,
            "sample": f"{x.index[0]:%Y-%m} to {x.index[-1]:%Y-%m}",
            "mean_annual_%": 100 * (np.exp(12 * x.mean()) - 1)}


def simulate_inflation(annual_rate: float, calib: dict, months: int = 60, n_paths: int = 10_000,
                       start_month: int = 11, seed: int = 42) -> np.ndarray:
    """Returns an (n_paths, months) array of monthly log inflation rates."""
    rng = np.random.default_rng(seed)
    mu = np.log(1 + annual_rate) / 12
    cal = [(start_month - 1 + k) % 12 + 1 for k in range(months)]
    s = calib["seasonal"].reindex(cal).values
    u = np.zeros(n_paths)
    out = np.empty((n_paths, months))
    for k in range(months):
        u = calib["phi"] * u + calib["sigma"] * rng.standard_normal(n_paths)
        out[:, k] = mu + s[k] + u
    return out


def regime_table(cpi: pd.Series, reserve_yield: float = 0.04, months: int = 60,
                 n_paths: int = 10_000, seed: int = 42) -> tuple[pd.DataFrame, dict, dict]:
    """
    For each regime: flatcoin price after `months`, stablecoin real value, share of months
    with a price cut, and the collateral ratio of reserves earning `reserve_yield` a year.
    Also returns the simulated price paths (for the fan chart).
    """
    calib = calibrate_inflation(cpi)
    rows, paths = [], {}
    growth = (1 + reserve_yield) ** (np.arange(1, months + 1) / 12)
    for name, g in REGIMES.items():
        x = simulate_inflation(g, calib, months, n_paths, seed=seed)
        price = np.exp(np.cumsum(x, axis=1))
        paths[name] = price
        p_end = price[:, -1]
        cr_end = growth[-1] / p_end
        cr_min = (growth / price).min(axis=1)
        rows.append({
            "regime": name,
            "flatcoin_price_end_median_$": np.median(p_end),
            "flatcoin_price_end_p5_$": np.percentile(p_end, 5),
            "flatcoin_price_end_p95_$": np.percentile(p_end, 95),
            "stablecoin_real_value_end_median_%": 100 * np.median(1 / p_end),
            "share_months_price_falls_%": 100 * (x < 0).mean(),
            "breakeven_reserve_yield_%": 100 * (np.median(p_end) ** (12 / months) - 1),
            f"collateral_ratio_end_median_% (yield {reserve_yield:.0%})": 100 * np.median(cr_end),
            "prob_undercollateralised_at_end_%": 100 * (cr_end < 1).mean(),
            "prob_CR_below_90%_at_any_time_%": 100 * (cr_min < 0.9).mean(),
        })
    return pd.DataFrame(rows).set_index("regime"), paths, calib


def collateral_grid(inflations=(-0.02, 0.0, 0.02, 0.04, 0.08, 0.12, 0.20),
                    yields=(0.0, 0.02, 0.04, 0.06, 0.08), years: int = 5) -> pd.DataFrame:
    """Deterministic CR after `years`:  ((1 + y) / (1 + pi)) ** years, in %."""
    g = pd.DataFrame(index=[f"{100*p:+.0f}% inflation" for p in inflations],
                     columns=[f"{100*y:.0f}% yield" for y in yields], dtype=float)
    for p in inflations:
        for y in yields:
            g.loc[f"{100*p:+.0f}% inflation", f"{100*y:.0f}% yield"] = 100 * ((1 + y) / (1 + p)) ** years
    return g


# ----------------------------------------------------------------------------- 2. reserves
def reserve_backtest(cpi: pd.Series, tbill: pd.Series, base: str) -> pd.DataFrame:
    """
    Reserves invested in 3-month T-bills, rolled monthly: r_t = TB3MS_{t-1} / 1200.
    Flatcoin CR = reserves / flatcoin price; stablecoin CR = reserves / $1.
    """
    base = pd.Timestamp(base)
    p = flatcoin_price(cpi, base)
    r = (tbill.shift(1) / 1200).reindex(p.index)
    p = p.loc[(p.index >= base) & (p.index <= tbill.index.max())]
    r = r.loc[p.index].fillna(0.0)
    r.iloc[0] = 0.0
    reserves = (1 + r).cumprod()
    return pd.DataFrame({"flatcoin_price": p, "reserves": reserves,
                         "flatcoin_CR": reserves / p, "stablecoin_CR": reserves / 1.0})


def reserve_summary(bt: pd.DataFrame) -> dict:
    n = len(bt) - 1
    shortfall = (bt["flatcoin_price"].iloc[-1] / bt["reserves"].iloc[-1]) ** (12 / n) - 1
    return {"start": bt.index[0].strftime("%Y-%m"), "end": bt.index[-1].strftime("%Y-%m"),
            "flatcoin_CR_end_%": 100 * bt["flatcoin_CR"].iloc[-1],
            "flatcoin_CR_min_%": 100 * bt["flatcoin_CR"].min(),
            "flatcoin_CR_min_month": bt["flatcoin_CR"].idxmin().strftime("%Y-%m"),
            "stablecoin_CR_end_%": 100 * bt["stablecoin_CR"].iloc[-1],
            "tbill_cumulative_return_%": 100 * (bt["reserves"].iloc[-1] - 1),
            "cpi_cumulative_change_%": 100 * (bt["flatcoin_price"].iloc[-1] - 1),
            "extra_yield_needed_per_year_%": 100 * shortfall}


# ----------------------------------------------------------------------------- 3. deflation
def price_rules(cpi: pd.Series, base: str, end: str | None = None) -> pd.DataFrame:
    """
    symmetric : P_t = P_{t-1}(1 + pi_t)            (the pure rule; can fall below $1)
    par_floor : max(symmetric, $1.00)               (never below the launch price)
    ratchet   : P_t = P_{t-1}(1 + max(pi_t, 0))     (never falls at all)
    """
    base = pd.Timestamp(base)
    pi = monthly_inflation(cpi)
    pi = pi[(pi.index >= base) & (pi.index <= pd.Timestamp(end or pi.index[-1]))]
    sym = flatcoin_price(cpi, base).loc[pi.index]
    ratchet = (1 + pi.clip(lower=0).where(pi.index > base, 0.0)).cumprod()
    return pd.DataFrame({"symmetric": sym, "par_floor": np.maximum(sym, 1.0), "ratchet": ratchet})


def deflation_summary(cpi: pd.Series, base: str = "2008-07-01", end: str = "2009-07-01") -> dict:
    rules = price_rules(cpi, base, end)
    trough = rules["symmetric"].idxmin()
    return {"base": base[:7], "end": end[:7], "trough_month": trough.strftime("%Y-%m"),
            "symmetric_price_at_trough_$": rules.loc[trough, "symmetric"],
            "cpi_fall_to_trough_%": 100 * (rules.loc[trough, "symmetric"] - 1),
            "floor_overpayment_at_trough_%": 100 * (rules.loc[trough, "par_floor"] / rules.loc[trough, "symmetric"] - 1),
            "ratchet_overpayment_at_end_%": 100 * (rules["ratchet"].iloc[-1] / rules["symmetric"].iloc[-1] - 1),
            "months_below_par_symmetric": int((rules["symmetric"] < 1).sum())}


def ratchet_drift(cpi: pd.Series, base: str) -> dict:
    """Over-indexation of a 'never goes down' rule in normal times (NSA seasonal dips)."""
    rules = price_rules(cpi, base)
    return {"base": base[:7], "end": rules.index[-1].strftime("%Y-%m"),
            "ratchet_over_cpi_%": 100 * (rules["ratchet"].iloc[-1] / rules["symmetric"].iloc[-1] - 1)}
