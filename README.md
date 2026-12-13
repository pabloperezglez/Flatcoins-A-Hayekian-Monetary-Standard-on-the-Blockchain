# Flatcoins: A Hayekian Monetary Standard on the Blockchain

Final group project for **Blockchain and Cryptocurrency**, IE University (December 2026).

**Authors:** Alfonso Payan, Candela Berzal, Leire Barba, Pablo Perez, Marta Merino and Sofia Menendez-Moran.

## The question

Dollar stablecoins such as USDT and USDC keep a constant *nominal* value: one token is always worth one dollar. They do not protect against inflation: when prices rise, each token buys less. A **flatcoin** targets the cost of living instead of a currency. Its redemption price rises with a price index so that one token always buys the same basket of goods.

The project asks:

> *Can code, collateral and external data keep the real value of a digital currency stable?*

The project links the idea to F. A. Hayek's 1943 proposal for a commodity reserve currency and to his later case for competing private monies. It then studies how a blockchain could encode such a rule, tests the rule on real data and in simulations, and evaluates the risks that stand between the theory and a working currency.

## Structure of the project

The paper and the presentation follow the same six parts:

| Part | Author | Content |
|---|---|---|
| 1. Theoretical Background and Motivation | Sofia Menendez-Moran | Stablecoins, inflation and the CPI, nominal versus purchasing-power stability, why stablecoins do not protect against inflation, and the flatcoin idea |
| 2. The Flatcoin Concept: From Hayek's Basket to a Rule on the Blockchain | Candela Berzal | Hayek's commodity reserve currency, the knowledge problem and the case for a rule, smart contracts and DAOs, and why a consumer price index needs to be imported |
| 3. Updating Prices in a Blockchain | Alfonso Payan | The target rule `R_t = R_0 * I_t / I_0`, CPI publication lags, oracles (Chainlink), and existing designs: Frax FPI, Nuon and Ampleforth's SPOT |
| 4. Quantitative Experiment | Pablo Perez | Simulation of a theoretical CPI-indexed flatcoin against cash, USDC, Frax FPI and Bitcoin, plus stress tests. **The code in this repository** |
| 5. Challenges and Risks | Leire Barba | Incentives and sustainability, smart-contract vulnerabilities, centralisation and governance, oracle and measurement risk, and liquidity, collateral and network effects |
| 6. Synthesis and Conclusion | Marta Merino | Overall evaluation of flatcoins as a store of value and as money |

The written report is not included in this repository; it contains only the code, data and outputs of the quantitative experiment (Section 4).

## Main results of the quantitative experiment

January 2020 to October 2026 (Frax FPI from its April 2022 launch):

| Asset | Purchasing power kept | Real return per year | Worst real drawdown |
|---|---|---|---|
| Flatcoin (theoretical) | 100% | 0.0% | 0% |
| US dollar cash | 76% | -3.9% | -24% |
| USDC | 76% | -3.9% | -24% |
| Frax FPI | 96% | -0.9% | -11% |
| Bitcoin | 666% | +32.4% | -76% |

Stress tests:

- **The rule holds in every regime.** At 20% inflation the flatcoin's price reaches US$2.48 after five years. In late 2008 it would have fallen to US$0.956, a nominal cut that holders may resist.
- **Reserves are the weak link.** A flatcoin fully backed by 3-month Treasury bills fell to 88% collateral by June 2022: prices rose 15% while the bills paid 0.6%. By October 2026 the same reserves had left a stablecoin at 121%. Reserves must earn at least inflation.
- **The oracle decides what holders receive.** A two-month reporting delay mispriced the coin by up to 2.4% in 2022. When seven oracle nodes are averaged, each corrupt node shifts the price by 1.4%, inside a ±2% sanity check. A median resists up to three corrupt nodes.
- **Hayek's basket trades one risk for another.** It is 41% less volatile than its individual commodities, but its real value ranged from 0.69 to 1.48. If oil doubles, the basket coin's price rises 19%, against 1.7% for a CPI coin.

The simulation confirms that a CPI-pegged token preserves purchasing power by construction. The gap between theory and practice (reserves, oracles, governance and liquidity) is where the real risks lie.

---

## The code (Section 4: quantitative experiment)

Python code for the economic and mathematical modelling part of the project. It defines a theoretical CPI-indexed flatcoin and tests it on real data and in simulations against a dollar stablecoin, cash, Frax FPI and Bitcoin. It then adds stress tests for inflation regimes, deflation, reserves, oracle failures and a Hayekian commodity basket.

### Repository structure

```
.
├── README.md
├── requirements.txt
├── run_all.py            # runs everything and writes output/
├── data_loader.py        # downloads or loads every dataset
├── flatcoin_model.py     # the flatcoin rule, real value, metrics, FPI tracking
├── scenarios.py          # Monte Carlo inflation regimes, reserve backtest, 2008 deflation
├── oracle_sim.py         # oracle lag, outage, predictable steps, manipulation
├── hayek_basket.py       # Hayek's commodity basket vs CPI, gold and oil
├── plotting.py           # the five figures
├── tests.py              # correctness checks
├── data/                 # cached input data (CSV), so the code runs offline
└── output/
    ├── figures/          # fig1 to fig5 (PNG)
    ├── tables/           # every number behind the figures (CSV)
    ├── results.md        # the key tables
    └── summary.json      # the headline numbers
```

### Run it

```bash
pip install -r requirements.txt
python run_all.py            # about 5 seconds, uses the data cached in ./data (works offline)
python tests.py              # 8 checks that the code implements the model correctly
python run_all.py --refresh  # downloads the latest CPI, T-bill, commodity and crypto prices first
```

Options: `--base 2015-01-01` (launch month of the main comparison, default Jan 2020), `--sims 10000` (Monte Carlo paths), `--seed 42`.

### The model

| Symbol | Meaning |
|---|---|
| `I_t` | CPI-U, all items, not seasonally adjusted (the index Frax FPI uses) |
| `pi_t = I_t / I_{t-1} - 1` | monthly inflation |
| `P_t = P_{t-1} (1 + pi_t)`, `P_0 = $1` | flatcoin redemption price, so `P_t = I_t / I_0` (the paper writes it as `R_t`) |
| `V_t = (X_t / X_0) / (I_t / I_0)` | real value of an asset priced `X_t` in dollars |

For the flatcoin `V_t = 1` every month: one token always buys the same basket. Cash has `X_t = 1`, so it keeps `I_0 / I_t` of its purchasing power.

### Files

| File | What it does |
|---|---|
| `data_loader.py` | downloads or loads every dataset (FRED, DefiLlama, GitHub mirrors) |
| `flatcoin_model.py` | the flatcoin rule, real value, metrics, FPI tracking |
| `scenarios.py` | Monte Carlo inflation regimes, T-bill reserve backtest, 2008 deflation |
| `oracle_sim.py` | oracle reporting lag, outage, predictable steps, manipulation (mean vs median) |
| `hayek_basket.py` | Hayek's commodity basket vs CPI, gold and oil; oil-shock pass-through |
| `plotting.py` | the five figures |
| `run_all.py` | runs everything and writes `output/` |
| `tests.py` | correctness checks |

### Outputs

- `output/figures/fig1_purchasing_power.png`: real value of US$1 held since January 2020.
- `output/figures/fig2_stress_scenarios.png`: inflation regimes (Monte Carlo) and reserve adequacy.
- `output/figures/fig3_oracle.png`: oracle lag and outage, and manipulation by corrupt nodes.
- `output/figures/fig4_hayek_basket.png`: Hayekian commodity basket vs CPI; oil shock.
- `output/figures/fig5_deflation_2008.png`: the 2008 deflation under three price rules.
- `output/tables/*.csv`: every number behind the figures.
- `output/results.md`: the key tables.
- `output/summary.json`: the headline numbers.

### Data (all free, no API key)

| Series | Source |
|---|---|
| CPI-U NSA (CPIAUCNS) | U.S. Bureau of Labor Statistics via FRED |
| 3-month T-bill rate (TB3MS) | Federal Reserve via FRED |
| Wheat, maize, sugar, cotton, copper, rubber | IMF Primary Commodity Prices via FRED |
| WTI crude oil, gold (monthly) | GitHub `datasets/oil-prices` (EIA), `datasets/gold-prices` |
| USDC, Bitcoin, Frax Price Index | CoinGecko prices served by the DefiLlama coins API |

The cached data run to October 2026 (latest CPI release). BLS never published an October 2025 CPI because of the 2025 federal government shutdown; the loader fills that month by geometric interpolation and reports it. Commodity prices in the cache are rounded to two decimals; `--refresh` replaces them with the full-precision series. Crypto prices are month-end prices (one observation about every 730 hours, assigned to the nearest month end).

### Assumptions

- Monthly CPI is compared with month-end market prices.
- Reserves earn the 3-month T-bill rate, accrued monthly (`TB3MS / 1200`).
- Monte Carlo: monthly log inflation = regime mean + calendar-month seasonality + AR(1) noise, with persistence and volatility estimated on 2000-2026 CPI-U NSA. The noise does not grow with the inflation level, so the 20% regime understates real-world volatility.
- Oracle manipulation: 7 nodes; honest nodes disagree by N(0, 0.02%); corrupt nodes report +10%.
- Hayek basket: equal value weights in January 2015, quantities fixed after that.
