"""
run_all.py - runs the whole quantitative experiment and writes every figure and table.

    python run_all.py              # uses the cached data in ./data (works offline)
    python run_all.py --refresh    # downloads the latest data first

Outputs
    output/figures/fig1_purchasing_power.png   centrepiece chart for the paper and slides
    output/figures/fig2_stress_scenarios.png   inflation regimes + reserve adequacy
    output/figures/fig3_oracle.png             oracle lag/outage + manipulation
    output/figures/fig4_hayek_basket.png       Hayekian commodity basket vs CPI
    output/figures/fig5_deflation_2008.png     deflation: pure rule vs floors
    output/tables/*.csv                        every number behind the figures
    output/results.md                          the key tables, ready to paste
    output/summary.json                        headline numbers
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import data_loader as dl
import flatcoin_model as fm
import hayek_basket as hb
import oracle_sim as orc
import plotting as pl
import scenarios as sc

OUT = Path(__file__).resolve().parent / "output"
FIG, TAB = OUT / "figures", OUT / "tables"


def _r(x, n=2):
    if isinstance(x, dict):
        return {k: _r(v, n) for k, v in x.items()}
    if isinstance(x, (float, np.floating)):
        return round(float(x), n)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def main(refresh: bool = False, base: str = "2020-01-01", long_base: str = "2015-01-01",
         n_sims: int = 10_000, seed: int = 42, reserve_yield: float = 0.04,
         n_nodes: int = 7, delta: float = 0.10, tvl: float = 100e6):
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    fm.self_test()

    d = dl.load_all(refresh)
    cpi = d["cpi"]
    end = cpi.index[-1]
    S = {"data": {"cpi_last_month": f"{end:%Y-%m}",
                  "cpi_months_filled_by_interpolation": [f"{m:%Y-%m}" for m in d["cpi_filled_months"]],
                  "main_base": base[:7], "long_base": long_base[:7]}}

    # ------------------------------------------------------------------ 1. assets, real value
    rows, real_main = [], {}
    for b in (long_base, base):
        p = fm.flatcoin_price(cpi, b)
        series = {"Flatcoin": p, "USD cash": fm.constant(1.0, p.index, "USD"),
                  "USDC": d["usdc"][:end], "Bitcoin": d["btc"][:end]}
        for name, s in series.items():
            if s.index[0] > pd.Timestamp(b):
                continue
            rv = fm.real_value(s, cpi, b)
            rows.append({"base": b[:7], "asset": name, **fm.asset_metrics(rv)})
            if b == base:
                real_main[name] = rv
    fpi_real = fm.real_value(d["fpi"][:end], cpi, d["fpi"].index[0])
    rows.append({"base": f"{d['fpi'].index[0]:%Y-%m}", "asset": "Frax FPI", **fm.asset_metrics(fpi_real)})
    real_main["Frax FPI"] = fpi_real
    assets = pd.DataFrame(rows)
    assets.to_csv(TAB / "table1_asset_metrics.csv", index=False)
    pd.DataFrame(real_main).to_csv(TAB / "real_value_paths.csv")

    fpi_df, fpi_stats = fm.tracking_vs_flatcoin(d["fpi"][:end], cpi)
    fpi_df.to_csv(TAB / "table2_fpi_tracking.csv")
    svb = d["usdc_svb"]
    S["assets"] = {f"{r['asset']} ({r['base']})": _r({k: v for k, v in r.items() if k.endswith("%")}) for r in rows}
    S["fpi_tracking"] = _r(fpi_stats)
    S["usdc_svb_min_daily_price"] = {"price": round(float(svb.min()), 4), "date": f"{svb.idxmin():%Y-%m-%d}"}
    S["flatcoin_price_now"] = {f"since {b[:7]}": round(float(cpi[end] / cpi[pd.Timestamp(b)]), 4) for b in (long_base, base)}
    S["negative_adjustments"] = _r(fm.negative_adjustment_share(cpi, long_base))

    pl.fig_purchasing_power(real_main, real_main["Bitcoin"], real_main["USD cash"].iloc[-1],
                            pd.Timestamp(base).strftime("%b %Y"), FIG / "fig1_purchasing_power.png")

    # ------------------------------------------------------------------ 2. stress scenarios
    regimes, paths, calib = sc.regime_table(cpi, reserve_yield, 60, n_sims, seed)
    regimes.to_csv(TAB / "table3_inflation_regimes.csv")
    grid = sc.collateral_grid()
    grid.to_csv(TAB / "table4_collateral_after_5y.csv")
    S["inflation_model"] = _r({"phi": calib["phi"], "sigma_monthly_%": 100 * calib["sigma"],
                               "sample": calib["sample"], "mean_annual_inflation_%": calib["mean_annual_%"]}, 4)
    S["regimes"] = {k: _r(v) for k, v in regimes.to_dict(orient="index").items()}

    res_rows, res_main = [], None
    for b in (long_base, base):
        bt = sc.reserve_backtest(cpi, d["tbill"], b)
        bt.to_csv(TAB / f"reserves_path_from_{b[:7]}.csv")
        res_rows.append(sc.reserve_summary(bt))
        if b == base:
            res_main, res_main_sum = bt, res_rows[-1]
    pd.DataFrame(res_rows).to_csv(TAB / "table5_reserve_backtest.csv", index=False)
    S["reserves"] = [_r(r) for r in res_rows]

    rules = sc.price_rules(cpi, "2008-07-01", "2009-07-01")
    rules.to_csv(TAB / "table6_deflation_2008_paths.csv")
    S["deflation_2008"] = _r(sc.deflation_summary(cpi), 4)
    S["ratchet_drift"] = [_r(sc.ratchet_drift(cpi, b)) for b in (long_base, base)]
    pl.fig_stress(paths, 60, res_main, res_main_sum, FIG / "fig2_stress_scenarios.png")
    pl.fig_deflation(rules, FIG / "fig5_deflation_2008.png")

    # ------------------------------------------------------------------ 3. oracle
    lags = orc.lag_table(cpi)
    lags.to_csv(TAB / "table7_oracle_lag.csv", index=False)
    lag_err = {f"{L}-month lag": orc.lagged_error(cpi, base, L) for L in (1, 2, 3)}
    outage_start = "2022-04-01"
    outage = orc.outage_error(cpi, base, outage_start, 3)
    S["oracle_lag"] = lags.round(2).to_dict(orient="records")
    S["oracle_outage"] = [_r(orc.outage_summary(cpi, s, 3)) for s in ("2019-04-01", outage_start)]
    S["oracle_real_gap_oct_2025"] = {
        "note": "BLS published no October 2025 CPI; an oracle holding the Sep-2025 print until the Nov-2025 release",
        "stale_price_vs_true_%": round(100 * float(cpi[pd.Timestamp('2025-09-01')] / cpi[pd.Timestamp('2025-11-01')] - 1), 2)}
    S["predictable_steps"] = [_r(orc.predictable_steps(cpi, "2021-01-01", "2022-12-01")),
                              _r(orc.predictable_steps(cpi, long_base))]
    mv, mm = orc.largest_genuine_move(cpi)
    guard = float(np.ceil(abs(mv) * 100) / 100)
    S["largest_genuine_monthly_cpi_move"] = {"move_%": round(100 * mv, 2), "month": mm, "guard_%": 100 * guard}

    manip = orc.manipulation_experiment(n_nodes, delta, n_sims=n_sims, seed=seed)
    for m in ("mean", "median"):
        manip[f"{m}_reserve_loss_$ (10% of supply redeems, TVL ${tvl/1e6:.0f}m)"] = [
            orc.attack_loss(e / 100, tvl, 0.10) for e in manip[f"{m}_error_%"]]
        manip[f"{m}_passes_guard"] = manip[f"{m}_error_%"].abs() <= 100 * guard
    manip.to_csv(TAB / "table8_oracle_manipulation.csv")
    S["manipulation"] = {int(k): _r(v) for k, v in manip.to_dict(orient="index").items()}
    pl.fig_oracle(lag_err, outage, "3-month outage\nfrom Apr 2022", outage_start, manip, delta, guard, FIG / "fig3_oracle.png")

    # ------------------------------------------------------------------ 4. Hayek basket
    com = d["commodities"][:end]
    basket, shares = hb.build_basket(com, long_base)
    hay_series = {"CPI flatcoin": hb.index_from(cpi[:end], long_base), "Hayek basket": basket,
                  "Gold only": hb.index_from(com["gold"], long_base), "Oil only": hb.index_from(com["oil"], long_base)}
    hay_real = {k: fm.real_value(v, cpi, long_base) for k, v in hay_series.items()}
    hay_rows = []
    for k, v in hay_real.items():
        hay_rows.append({"standard": k, **fm.asset_metrics(v), "nominal_vol_%": 100 * hb.annual_vol(hay_series[k])})
    hay = pd.DataFrame(hay_rows)
    hay.to_csv(TAB / "table9_hayek_standards.csv", index=False)
    shares.to_csv(TAB / "hayek_basket_value_shares.csv")
    pt = hb.oil_passthrough(cpi[:end], com["oil"])
    shock = hb.oil_shock(shares, pt["passthrough_sum"])
    S["hayek"] = {"standards": {r["standard"]: _r({k: v for k, v in r.items() if k.endswith("%")}) for r in hay_rows},
                  "diversification": _r(hb.diversification(com, basket)),
                  "oil_passthrough": _r(pt, 4), "oil_doubling": _r(shock),
                  "episode_2021_01_to_2022_06": _r(hb.episode(hay_series, "2021-01-01", "2022-06-01").iloc[:, 0].to_dict()),
                  "basket_real_value_range": {"min": round(float(hay_real["Hayek basket"].min()), 3),
                                              "min_month": f"{hay_real['Hayek basket'].idxmin():%Y-%m}",
                                              "max": round(float(hay_real["Hayek basket"].max()), 3),
                                              "max_month": f"{hay_real['Hayek basket'].idxmax():%Y-%m}"}}
    pl.fig_hayek(hay_real, shock, pd.Timestamp(long_base).strftime("%b %Y"), FIG / "fig4_hayek_basket.png")

    # ------------------------------------------------------------------ write summaries
    (OUT / "summary.json").write_text(json.dumps(S, indent=2, default=str))
    _write_markdown(assets, regimes, res_rows, lags, manip, hay, fpi_stats, shock, S)
    _print(S, assets, regimes)
    return S


def _md(df: pd.DataFrame, floatfmt="{:.1f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in r.values]
        cells = [c[1:] if c.startswith("-") and float(c) == 0 else c for c in cells]   # no "-0.0"
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _write_markdown(assets, regimes, res_rows, lags, manip, hay, fpi_stats, shock, S):
    a = assets[["base", "asset", "purchasing_power_preserved_%", "annualised_real_return_%",
                "max_real_drawdown_%", "real_volatility_%"]]
    a.columns = ["From", "Asset", "Purchasing power kept (%)", "Real return (%/yr)", "Max real drawdown (%)", "Real volatility (%/yr)"]
    reg = regimes.reset_index()[["regime", "flatcoin_price_end_median_$", "stablecoin_real_value_end_median_%",
                                 "share_months_price_falls_%", regimes.columns[6], "prob_undercollateralised_at_end_%"]]
    reg.columns = ["Regime", "Flatcoin price after 5y ($)", "Stablecoin real value after 5y (%)",
                   "Months with a price cut (%)", "Collateral ratio after 5y, 4% yield (%)", "P(undercollateralised) (%)"]
    res = pd.DataFrame(res_rows)[["start", "end", "cpi_cumulative_change_%", "tbill_cumulative_return_%",
                                  "flatcoin_CR_end_%", "flatcoin_CR_min_%", "flatcoin_CR_min_month", "stablecoin_CR_end_%"]]
    res.columns = ["From", "To", "CPI change (%)", "T-bill return (%)", "Flatcoin CR end (%)", "Flatcoin CR low (%)", "Low month", "Stablecoin CR end (%)"]
    mp = manip.reset_index()[["corrupt_nodes", "mean_error_%", "median_error_%"]]
    mp.columns = ["Corrupt nodes (of 7)", "Error, mean aggregation (%)", "Error, median aggregation (%)"]
    mp["Corrupt nodes (of 7)"] = mp["Corrupt nodes (of 7)"].astype(int).astype(str)
    hy = hay[["standard", "purchasing_power_preserved_%", "real_volatility_%", "max_real_drawdown_%"]]
    hy.columns = ["Standard", "Purchasing power kept (%)", "Real volatility (%/yr)", "Max real drawdown (%)"]
    text = f"""# Flatcoin quantitative experiment - key results

Data to {S['data']['cpi_last_month']}. CPI months filled by interpolation: {', '.join(S['data']['cpi_months_filled_by_interpolation']) or 'none'}.

## 1. Real value of each asset
{_md(a)}

Frax FPI vs theoretical flatcoin since {fpi_stats['start']}: final gap {fpi_stats['final_gap_%']:.1f}%, mean absolute gap {fpi_stats['mean_abs_gap_%']:.1f}%, tracking error {fpi_stats['tracking_error_annual_%']:.1f}% a year.

## 2. Inflation regimes (Monte Carlo, 5 years)
{_md(reg, "{:.2f}")}

## 3. Reserve backtest (100% in 3-month T-bills)
{_md(res)}

## 4. Oracle reporting lag (error = on-chain price / true price - 1)
{_md(lags, "{:.2f}")}

## 5. Oracle manipulation (7 nodes, corrupt nodes report CPI +10%)
{_md(mp, "{:.2f}")}

## 6. Hayekian standards (from Jan 2015)
{_md(hy)}

Oil doubling: CPI flatcoin +{shock['CPI_flatcoin_%']:.1f}%, Hayek basket coin +{shock['Hayek_basket_coin_%']:.1f}%, oil-only coin +{shock['oil_only_coin_%']:.0f}%.
"""
    (OUT / "results.md").write_text(text)


def _print(S, assets, regimes):
    print("\n=== FLATCOIN QUANTITATIVE EXPERIMENT ===")
    print(f"Data through {S['data']['cpi_last_month']}")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(assets.round(2).to_string(index=False))
        print(regimes.round(2).T.to_string())
    print(json.dumps({k: S[k] for k in ("fpi_tracking", "reserves", "deflation_2008")}, indent=1))
    print(f"\nFigures in {FIG}\nTables in {TAB}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Flatcoin quantitative experiment")
    ap.add_argument("--refresh", action="store_true", help="download the latest data first")
    ap.add_argument("--base", default="2020-01-01", help="launch month for the main comparison")
    ap.add_argument("--sims", type=int, default=10_000, help="Monte Carlo paths")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    main(refresh=args.refresh, base=args.base, n_sims=args.sims, seed=args.seed)
