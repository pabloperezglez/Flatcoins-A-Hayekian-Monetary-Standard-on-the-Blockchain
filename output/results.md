# Flatcoin quantitative experiment - key results

Data to 2026-10. CPI months filled by interpolation: 2025-10.

## 1. Real value of each asset
| From | Asset | Purchasing power kept (%) | Real return (%/yr) | Max real drawdown (%) | Real volatility (%/yr) |
|---|---|---|---|---|---|
| 2015-01 | Flatcoin | 100.0 | 0.0 | 0.0 | 0.0 |
| 2015-01 | USD cash | 69.2 | -3.1 | -30.8 | 1.2 |
| 2015-01 | Bitcoin | 24540.6 | 59.7 | -75.6 | 67.2 |
| 2020-01 | Flatcoin | 100.0 | 0.0 | 0.0 | 0.0 |
| 2020-01 | USD cash | 76.4 | -3.9 | -24.0 | 1.3 |
| 2020-01 | USDC | 76.4 | -3.9 | -24.2 | 1.5 |
| 2020-01 | Bitcoin | 666.0 | 32.4 | -75.6 | 62.9 |
| 2022-04 | Frax FPI | 96.1 | -0.9 | -11.3 | 7.7 |

Frax FPI vs theoretical flatcoin since 2022-04: final gap -3.9%, mean absolute gap 1.5%, tracking error 7.6% a year.

## 2. Inflation regimes (Monte Carlo, 5 years)
| Regime | Flatcoin price after 5y ($) | Stablecoin real value after 5y (%) | Months with a price cut (%) | Collateral ratio after 5y, 4% yield (%) | P(undercollateralised) (%) |
|---|---|---|---|---|---|
| Deflation (-2%) | 0.90 | 110.80 | 66.63 | 134.81 | 0.00 |
| Low (2%) | 1.10 | 90.72 | 33.27 | 110.37 | 0.65 |
| High (8%) | 1.47 | 68.17 | 4.94 | 82.93 | 100.00 |
| Very high (20%) | 2.48 | 40.25 | 0.00 | 48.97 | 100.00 |

## 3. Reserve backtest (100% in 3-month T-bills)
| From | To | CPI change (%) | T-bill return (%) | Flatcoin CR end (%) | Flatcoin CR low (%) | Low month | Stablecoin CR end (%) |
|---|---|---|---|---|---|---|---|
| 2015-01 | 2026-10 | 44.4 | 27.8 | 88.5 | 83.7 | 2022-06 | 127.8 |
| 2020-01 | 2026-10 | 30.8 | 21.2 | 92.7 | 87.6 | 2022-06 | 121.2 |

## 4. Oracle reporting lag (error = on-chain price / true price - 1)
| lag_months | window | rmse_% | worst_error_% | worst_month |
|---|---|---|---|---|
| 1 | 2015-2019 (low inflation) | 0.30 | -0.59 | 2015-03 |
| 1 | 2021-2022 (inflation surge) | 0.69 | -1.35 | 2022-06 |
| 1 | 2023-2026 | 0.40 | -1.04 | 2026-03 |
| 2 | 2015-2019 (low inflation) | 0.53 | -1.08 | 2019-04 |
| 2 | 2021-2022 (inflation surge) | 1.30 | -2.43 | 2022-06 |
| 2 | 2023-2026 | 0.73 | -1.87 | 2026-04 |
| 3 | 2015-2019 (low inflation) | 0.73 | -1.50 | 2019-04 |
| 3 | 2021-2022 (inflation surge) | 1.87 | -3.03 | 2022-03 |
| 3 | 2023-2026 | 1.01 | -2.49 | 2026-05 |

## 5. Oracle manipulation (7 nodes, corrupt nodes report CPI +10%)
| Corrupt nodes (of 7) | Error, mean aggregation (%) | Error, median aggregation (%) |
|---|---|---|
| 0 | 0.00 | 0.00 |
| 1 | 1.43 | 0.00 |
| 2 | 2.86 | 0.01 |
| 3 | 4.29 | 0.02 |
| 4 | 5.71 | 10.00 |
| 5 | 7.14 | 10.00 |
| 6 | 8.57 | 10.00 |
| 7 | 10.00 | 10.00 |

## 6. Hayekian standards (from Jan 2015)
| Standard | Purchasing power kept (%) | Real volatility (%/yr) | Max real drawdown (%) |
|---|---|---|---|
| CPI flatcoin | 100.0 | 0.0 | 0.0 |
| Hayek basket | 112.0 | 13.4 | -41.8 |
| Gold only | 227.2 | 12.2 | -26.3 |
| Oil only | 149.7 | 40.6 | -77.1 |

Oil doubling: CPI flatcoin +1.7%, Hayek basket coin +19.1%, oil-only coin +100%.
