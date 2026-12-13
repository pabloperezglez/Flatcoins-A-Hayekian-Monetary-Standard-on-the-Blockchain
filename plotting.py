"""
plotting.py - the figures. One function per figure; each takes already-computed results.

Style: thin lines, hairline grid, the flatcoin as the one blue accent, comparison series in
grey or in one fixed colour per asset (the same colour in every figure), direct labels at
line ends instead of legends where they fit, and a source line under every figure.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

# fixed colour per entity (colour follows the asset in every figure)
C = {
    "flatcoin": "#257de0",   # blue - the accent
    "usd": "#7a7a7a",        # grey
    "usdc": "#f47230",       # orange
    "fpi": "#00a888",        # aqua
    "btc": "#d28e05",        # dark yellow
    "basket": "#008a17",     # green
    "gold": "#6a4ce2",       # violet
    "oil": "#e24d8b",        # magenta
    "text": "#191919", "muted": "#666666", "grid": "#e6e6e6", "ref": "#9c9c9c",
}
BLUES = ["#9dc8f7", "#519ced", "#2370cd", "#0e3d7e"]   # ordinal ramp, light -> dark


def _style():
    plt.rcParams.update({
        "font.size": 9.5, "axes.titlesize": 10, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.edgecolor": C["ref"], "axes.linewidth": 0.6,
        "axes.labelcolor": C["muted"], "xtick.color": C["muted"], "ytick.color": C["muted"],
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": C["grid"],
        "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
        "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
    })


def _finish(fig, title: str, source: str, path):
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold", color=C["text"])
    fig.text(0.01, -0.02, source, ha="left", va="top", fontsize=7.5, color=C["muted"])
    fig.savefig(path)
    plt.close(fig)


def _years(ax, idx, step: int = 1, pad_days: int = 300):
    """Year ticks only inside the data range; extra room on the right for end labels."""
    years = range(idx[0].year + (1 if idx[0].month > 1 else 0), idx[-1].year + 1, step)
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in years])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    ax.set_xlim(idx[0] - pd.Timedelta(days=60), idx[-1] + pd.Timedelta(days=pad_days))


def _end_label(ax, s: pd.Series, text: str, color: str, dy: float = 0.0, log: bool = False):
    x, y = s.index[-1], s.iloc[-1]
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points", va="center",
                fontsize=8.5, color=color, fontweight="bold")


# ----------------------------------------------------------------------------- figure 1
def fig_purchasing_power(real: dict, btc_real: pd.Series, usd_end: float, base_label: str, path):
    _style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.3), gridspec_kw={"width_ratios": [1.45, 1]})
    ax.axhline(1, color=C["ref"], lw=0.6)
    ax.plot(real["USD cash"], color=C["usd"], lw=1.6)
    ax.plot(real["USDC"], color=C["usdc"], lw=1.1)
    ax.plot(real["Frax FPI"], color=C["fpi"], lw=1.3)
    ax.plot(real["Flatcoin"], color=C["flatcoin"], lw=2.4)
    _end_label(ax, real["Flatcoin"], "Flatcoin 1.00", C["flatcoin"], dy=7)
    _end_label(ax, real["Frax FPI"], f"Frax FPI {real['Frax FPI'].iloc[-1]:.2f}\n(from its Apr-2022 launch)", C["fpi"], dy=-9)
    _end_label(ax, real["USD cash"], f"USD cash and\nUSDC {usd_end:.2f}", C["muted"], dy=0)
    ax.set_ylim(0.7, 1.06)
    ax.set_ylabel(f"Real value of 1 unit (bought {base_label} = 1.00)")
    ax.set_title("Stable-value assets: purchasing power over the CPI basket")
    _years(ax, real["Flatcoin"].index, 1, 560)

    bx.axhline(1, color=C["flatcoin"], lw=1.2)
    bx.plot(btc_real, color=C["btc"], lw=1.4)
    bx.set_yscale("log")
    bx.yaxis.set_minor_formatter(mticker.NullFormatter())
    bx.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}"))
    bx.set_yticks([0.5, 1, 2, 5, 10])
    dd = (btc_real / btc_real.cummax() - 1).min()
    trough = (btc_real / btc_real.cummax()).idxmin()
    bx.plot([trough], [btc_real.loc[trough]], "o", color=C["btc"], ms=4)
    bx.annotate(f"{100*dd:.0f}% from its peak", (trough, btc_real.loc[trough]), xytext=(6, -12),
                textcoords="offset points", fontsize=8, color=C["muted"])
    _end_label(bx, btc_real, f"Bitcoin {btc_real.iloc[-1]:.1f}x", C["btc"])
    bx.text(btc_real.index[1], 1.07, "flatcoin = 1", fontsize=8, color=C["flatcoin"])
    bx.set_title("Bitcoin: real value, log scale")
    bx.set_ylabel("Real value (bought Jan 2020 = 1, log)")
    _years(bx, btc_real.index, 2, 560)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    _finish(fig, f"Only the flatcoin held its value: $1 of cash or USDC held since {base_label} now buys what {100*usd_end:.0f}\u00a2 bought then",
            "Real value = nominal value / (CPI_t / CPI_base). CPI-U NSA (BLS via FRED); USDC, FPI, BTC month-end prices "
            "(CoinGecko via DefiLlama). Frax FPI is indexed to 1.00 at its first month.", path)


# ----------------------------------------------------------------------------- figure 2
def fig_stress(paths: dict, months: int, reserves: pd.DataFrame, res_sum: dict, path):
    _style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.3))
    x = np.arange(0, months + 1) / 12
    colors = dict(zip(paths.keys(), [C["ref"]] + BLUES[1:]))
    for name, p in paths.items():
        p = np.hstack([np.ones((p.shape[0], 1)), p])
        lo, med, hi = np.percentile(p, [5, 50, 95], axis=0)
        ax.fill_between(x, lo, hi, color=colors[name], alpha=0.18, lw=0)
        ax.plot(x, med, color=colors[name], lw=1.8)
        ax.annotate(f"{name}: ${med[-1]:.2f}", (x[-1], med[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=colors[name] if name != list(paths)[0] else C["muted"],
                    fontweight="bold")
    ax.axhline(1, color=C["ref"], lw=0.6)
    ax.set_xlim(0, months / 12 + 1.9)
    ax.set_xticks(range(0, months // 12 + 1))
    ax.set_xlabel("Years after launch")
    ax.set_ylabel("Flatcoin redemption price ($)")
    ax.set_title("Monte Carlo: price path by inflation regime (median, 5-95% band)")

    bx.axhline(1, color=C["ref"], lw=0.8)
    bx.plot(reserves["stablecoin_CR"], color=C["usd"], lw=1.6)
    bx.plot(reserves["flatcoin_CR"], color=C["flatcoin"], lw=2.2)
    _end_label(bx, reserves["stablecoin_CR"], f"$1 stablecoin {reserves['stablecoin_CR'].iloc[-1]:.0%}", C["muted"])
    _end_label(bx, reserves["flatcoin_CR"], f"Flatcoin {reserves['flatcoin_CR'].iloc[-1]:.0%}", C["flatcoin"])
    m = reserves["flatcoin_CR"].idxmin()
    bx.annotate(f"low {reserves['flatcoin_CR'].min():.0%}\n{m:%b %Y}", (m, reserves["flatcoin_CR"].min()),
                xytext=(0, -24), textcoords="offset points", ha="center", fontsize=8, color=C["flatcoin"])
    bx.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=0))
    bx.set_ylim(0.8, 1.3)
    bx.set_title("Historical: reserves in 3-month T-bills / liabilities")
    bx.set_ylabel("Collateral ratio")
    _years(bx, reserves.index, 1, 700)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    _finish(fig, f"The rule holds in every regime; the reserves do not: T-bill backing fell to {res_sum['flatcoin_CR_min_%']:.0f}% "
                 f"of a flatcoin's liabilities in {pd.Timestamp(res_sum['flatcoin_CR_min_month']):%B %Y}",
            "Left: 10,000 simulated 5-year paths; monthly inflation = AR(1) with CPI-U NSA seasonality, calibrated on "
            "2000-2026. Right: reserves earn TB3MS (FRED), liabilities = flatcoin price or $1.", path)


# ----------------------------------------------------------------------------- figure 3
def fig_oracle(lag_errors: dict, outage: pd.Series, outage_label: str, outage_start: str, manip: pd.DataFrame,
               delta: float, guard: float, path):
    _style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.3), gridspec_kw={"width_ratios": [1.45, 1]})
    ax.axhline(0, color=C["ref"], lw=0.8)
    for (name, e), col in zip(lag_errors.items(), BLUES[1:]):
        ax.plot(e, color=col, lw=1.4)
        _end_label(ax, e, name, col)
    o0 = pd.Timestamp(outage_start)
    window = outage[(outage.index >= o0 - pd.DateOffset(months=1)) & (outage.index <= o0 + pd.DateOffset(months=3))]
    ax.plot(window, color=C["usdc"], lw=1.6)
    w = outage.idxmin()
    ax.annotate(outage_label, (w, outage.min()), xytext=(8, -4), textcoords="offset points",
                fontsize=8, color=C["usdc"], fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("On-chain price vs true CPI price")
    ax.set_title("Late or frozen CPI oracle: holders redeem below true value")
    _years(ax, outage.index, 1, 420)

    k = manip.index.values
    bx.axhspan(-guard, guard, color=C["grid"], alpha=0.7, lw=0)
    bx.text(k[-1] + 0.15, guard, f"±{100*guard:.0f}% sanity guard", fontsize=7.5, color=C["muted"], va="bottom", ha="right")
    bx.plot(k, manip["mean_error_%"] / 100, color=C["usd"], lw=1.6, marker="o", ms=4)
    bx.step(k, manip["median_error_%"] / 100, where="mid", color=C["flatcoin"], lw=2.0)
    bx.plot(k, manip["median_error_%"] / 100, color=C["flatcoin"], lw=0, marker="o", ms=4)
    bx.annotate("mean of reports", (k[2], manip["mean_error_%"].iloc[2] / 100), xytext=(-8, 10),
                textcoords="offset points", fontsize=8.5, color=C["muted"], fontweight="bold", ha="right")
    bx.annotate("median of reports", (k[1], manip["median_error_%"].iloc[1] / 100), xytext=(0, 9),
                textcoords="offset points", fontsize=8.5, color=C["flatcoin"], fontweight="bold", ha="left")
    bx.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=0))
    bx.set_xticks(k)
    bx.set_xlabel(f"Corrupt nodes out of {k[-1]} (each reports CPI +{100*delta:.0f}%)")
    bx.set_ylabel("Pricing error")
    bx.set_title("Manipulation: aggregation rule decides the damage")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    worst2 = lag_errors[list(lag_errors)[1]].min()
    _finish(fig, f"Oracle failures misprice the coin: a 2-month lag cost holders up to {abs(100*worst2):.1f}% in 2022; "
                 f"a median oracle shrugs off 3 corrupt nodes of 7",
            "Left: error = I(t-L)/I(t) - 1 on actual CPI-U NSA, L = reporting lag. Right: Monte Carlo, 10,000 draws, "
            "honest nodes differ by N(0, 0.02%).", path)


# ----------------------------------------------------------------------------- figure 4
def fig_hayek(real: dict, shock: dict, base_label: str, path):
    _style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.3), gridspec_kw={"width_ratios": [1.45, 1]})
    cols = {"Oil only": C["oil"], "Gold only": C["gold"], "Hayek basket": C["basket"], "CPI flatcoin": C["flatcoin"]}
    widths = {"Oil only": 1.0, "Gold only": 1.2, "Hayek basket": 2.0, "CPI flatcoin": 2.2}
    for name in cols:
        s = real[name]
        ax.plot(s, color=cols[name], lw=widths[name])
        _end_label(ax, s, f"{name} {s.iloc[-1]:.2f}", cols[name])
    ax.set_yscale("log")
    ax.set_yticks([0.25, 0.5, 1, 2, 3])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_ylabel(f"Real value over the CPI basket ({base_label} = 1, log)")
    ax.set_title("Coins redeemable in commodities vs a CPI-indexed coin")
    _years(ax, real["CPI flatcoin"].index, 2, 1100)

    names = ["CPI flatcoin", "Hayek basket coin", "Oil-only coin"]
    vals = [shock["CPI_flatcoin_%"], shock["Hayek_basket_coin_%"], shock["oil_only_coin_%"]]
    colors = [C["flatcoin"], C["basket"], C["oil"]]
    y = np.arange(len(names))[::-1]
    bx.barh(y, vals, color=colors, height=0.55)
    for yi, v in zip(y, vals):
        bx.text(v + 2, yi, f"+{v:.1f}%", va="center", fontsize=9, color=C["text"], fontweight="bold")
    bx.set_yticks(y, names)
    bx.set_xlim(0, 118)
    bx.grid(axis="y", visible=False)
    bx.xaxis.set_major_formatter(mticker.PercentFormatter(100, decimals=0))
    bx.set_title("Immediate price change if oil doubles")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    _finish(fig, f"Hayek's basket diversifies but still swings: if oil doubles, a basket coin jumps "
                 f"{shock['Hayek_basket_coin_%']:.0f}%, a CPI coin {shock['CPI_flatcoin_%']:.1f}%",
            "Basket: equal value weights in Jan 2015 of wheat, maize, sugar, cotton, copper, rubber (IMF via FRED) and "
            "WTI oil; gold and WTI from GitHub 'datasets'. CPI response from an OLS pass-through regression.", path)


# ----------------------------------------------------------------------------- figure 5
def fig_deflation(rules: pd.DataFrame, path):
    _style()
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.axhline(1, color=C["ref"], lw=0.6)
    ax.plot(rules["ratchet"], color=C["usdc"], lw=1.3)
    ax.plot(rules["par_floor"], color=C["usd"], lw=1.3)
    ax.plot(rules["symmetric"], color=C["flatcoin"], lw=2.2)
    _end_label(ax, rules["symmetric"], f"Pure rule ${rules['symmetric'].iloc[-1]:.3f}", C["flatcoin"], dy=-6)
    _end_label(ax, rules["par_floor"], "$1.00 floor", C["muted"], dy=2)
    _end_label(ax, rules["ratchet"], f"Never-down rule ${rules['ratchet'].iloc[-1]:.3f}", C["usdc"], dy=4)
    ax.set_ylabel("Redemption price ($)")
    t = rules["symmetric"].idxmin()
    ax.set_xticks(list(rules.index[::3]))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    ax.set_xlim(rules.index[0] - pd.Timedelta(days=15), rules.index[-1] + pd.Timedelta(days=130))
    ax.plot([t], [rules["symmetric"].min()], "o", color=C["flatcoin"], ms=4)
    ax.annotate(f"${rules['symmetric'].min():.3f}", (t, rules["symmetric"].min()), xytext=(6, -4),
                textcoords="offset points", fontsize=8.5, color=C["flatcoin"])
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    _finish(fig, f"Deflation 2008: the pure rule cut the price to ${rules['symmetric'].min():.3f} by {t:%b %Y}",
            "A flatcoin launched at $1.00 in July 2008. CPI-U NSA (BLS via FRED).", path)
