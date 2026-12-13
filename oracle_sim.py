"""
oracle_sim.py - what happens to the flatcoin when its CPI oracle is late, down or attacked.

The smart contract can only use the index value the oracle has committed on-chain, I^o_t.
The on-chain price is P^o_t = I^o_t / I_0, while the "true" flatcoin price is P_t = I_t / I_0.
Pricing error:   e_t = P^o_t / P_t - 1 = I^o_t / I_t - 1
(e_t < 0: the token redeems for less than the true cost of the basket; holders lose,
 e_t > 0: it redeems for more; the reserves lose.)

Experiments
-----------
1. Reporting lag      I^o_t = I_{t-L}. L = 1 is the unavoidable case: CPI for month t is
                      published around the middle of month t+1. L = 2, 3 = a slower oracle.
2. Outage             the oracle stops updating for k months, then catches up in one step.
3. Predictable steps  a monthly step that is public before it is applied lets traders mint
                      just before the update and redeem just after.
4. Manipulation       N independent oracle nodes report the CPI print; k of them are corrupt
                      and report it (1 + delta) too high. The contract aggregates the N
                      reports by their mean or their median (Monte Carlo).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ----------------------------------------------------------------------------- 1. lag
def lagged_error(cpi: pd.Series, base: str, lag: int) -> pd.Series:
    """e_t = I_{t-L} / I_t - 1 for months from base onward."""
    e = cpi.shift(lag) / cpi - 1
    return e[e.index >= pd.Timestamp(base)].rename(f"lag {lag}m")


def lag_table(cpi: pd.Series, lags=(1, 2, 3),
              windows=(("2015-01", "2019-12", "2015-2019 (low inflation)"),
                       ("2021-01", "2022-12", "2021-2022 (inflation surge)"),
                       ("2023-01", None, "2023-2026"))) -> pd.DataFrame:
    rows = []
    for lag in lags:
        e = cpi.shift(lag) / cpi - 1
        for a, b, label in windows:
            w = e[(e.index >= pd.Timestamp(a)) & (e.index <= pd.Timestamp(b or e.index[-1]))]
            rows.append({"lag_months": lag, "window": label,
                         "rmse_%": 100 * np.sqrt((w ** 2).mean()),
                         "worst_error_%": 100 * w.min(),
                         "worst_month": w.idxmin().strftime("%Y-%m")})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- 2. outage
def outage_error(cpi: pd.Series, base: str, outage_start: str, months: int, lag: int = 1) -> pd.Series:
    """Normal lag-L oracle that freezes for `months` months from outage_start, then catches up."""
    onchain = cpi.shift(lag)
    s = pd.Timestamp(outage_start)
    frozen = (onchain.index >= s) & (onchain.index < s + pd.DateOffset(months=months))
    onchain = onchain.where(~frozen).ffill()
    e = onchain / cpi - 1
    return e[e.index >= pd.Timestamp(base)].rename(f"{months}-month outage")


def outage_summary(cpi: pd.Series, outage_start: str, months: int, lag: int = 1) -> dict:
    e = outage_error(cpi, "1990-01-01", outage_start, months, lag)
    s = pd.Timestamp(outage_start)
    during = e[(e.index >= s) & (e.index < s + pd.DateOffset(months=months))]
    onchain_before = cpi.shift(lag).loc[s - pd.DateOffset(months=1)]
    resume = s + pd.DateOffset(months=months)
    catch_up = cpi.shift(lag).loc[resume] / onchain_before - 1
    return {"outage_start": outage_start[:7], "months": months,
            "worst_error_%": 100 * during.min(),
            "catch_up_step_%": 100 * catch_up}


# ----------------------------------------------------------------------------- 3. steps
def predictable_steps(cpi: pd.Series, start: str, end: str | None = None,
                      fees=(0.003, 0.006)) -> dict:
    """
    Each update moves the on-chain price by that month's CPI change. If the change is public
    before it is applied, minting just before and redeeming just after earns it risk-free.
    Counts the months in which the step beats a mint+redeem fee.
    """
    pi = cpi.pct_change()
    pi = pi[(pi.index >= pd.Timestamp(start)) & (pi.index <= pd.Timestamp(end or pi.index[-1]))]
    out = {"window": f"{start[:7]} to {pi.index[-1]:%Y-%m}", "months": len(pi),
           "largest_step_%": 100 * pi.max(), "mean_positive_step_%": 100 * pi[pi > 0].mean()}
    for f in fees:
        out[f"months_step_above_{100*f:.1f}%_fee"] = int((pi > f).sum())
    return out


def largest_genuine_move(cpi: pd.Series, since: str = "1990-01-01") -> tuple[float, str]:
    """Largest absolute monthly CPI change since `since` - a sanity guard must allow it."""
    pi = cpi.pct_change()
    pi = pi[pi.index >= pd.Timestamp(since)]
    m = pi.abs().idxmax()
    return float(pi.loc[m]), m.strftime("%Y-%m")


# ----------------------------------------------------------------------------- 4. attack
def aggregate(reports: np.ndarray, method: str) -> np.ndarray:
    return np.median(reports, axis=1) if method == "median" else reports.mean(axis=1)


def manipulation_experiment(n_nodes: int = 7, delta: float = 0.10, honest_sd: float = 0.0002,
                            n_sims: int = 10_000, seed: int = 7) -> pd.DataFrame:
    """
    True CPI print normalised to 1. Honest node i reports 1 + eps_i, eps_i ~ N(0, honest_sd)
    (small disagreements between data sources); each corrupt node reports 1 + delta.
    Returns the average on-chain pricing error for k = 0..n_nodes corrupt nodes.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for k in range(n_nodes + 1):
        honest = 1 + honest_sd * rng.standard_normal((n_sims, n_nodes - k))
        bad = np.full((n_sims, k), 1 + delta)
        reports = np.hstack([honest, bad])
        row = {"corrupt_nodes": k}
        for m in ("mean", "median"):
            err = aggregate(reports, m) - 1
            row[f"{m}_error_%"] = 100 * err.mean()
            row[f"{m}_error_p95_%"] = 100 * np.percentile(np.abs(err), 95)
        rows.append(row)
    return pd.DataFrame(rows).set_index("corrupt_nodes")


def attack_loss(error: float, tvl: float = 100e6, redeemed_share: float = 0.10) -> float:
    """Reserve loss when holders of `redeemed_share` of supply redeem at a price `error` too high."""
    return max(error, 0.0) * tvl * redeemed_share
