"""
tests.py - checks that the code does what the report says.   Run:  python tests.py
"""
import numpy as np
import pandas as pd

import data_loader as dl
import flatcoin_model as fm
import hayek_basket as hb
import oracle_sim as orc
import scenarios as sc


def test_model_identities():
    fm.self_test()


def test_real_data_flatcoin_is_flat():
    cpi, _ = dl.load_cpi()
    for base in ("2015-01-01", "2020-01-01"):
        p = fm.flatcoin_price(cpi, base)
        assert np.allclose(p.values, (cpi[p.index] / cpi[pd.Timestamp(base)]).values)
        assert np.allclose(fm.real_value(p, cpi, base).values, 1.0)


def test_cash_loses_exactly_cpi():
    cpi, _ = dl.load_cpi()
    p = fm.flatcoin_price(cpi, "2020-01-01")
    cash = fm.real_value(fm.constant(1.0, p.index, "USD"), cpi, "2020-01-01")
    assert np.isclose(cash.iloc[-1] * p.iloc[-1], 1.0), "cash real value = 1 / flatcoin price"


def test_reserves_break_even_when_yield_equals_inflation():
    cpi = pd.Series(100 * 1.003 ** np.arange(25), index=pd.date_range("2020-01-01", periods=25, freq="MS"))
    tbill = pd.Series(1200 * 0.003, index=cpi.index)   # monthly yield = monthly inflation
    bt = sc.reserve_backtest(cpi, tbill, "2020-01-01")
    assert np.allclose(bt["flatcoin_CR"].values, 1.0)


def test_simulated_inflation_hits_target():
    cpi, _ = dl.load_cpi()
    cal = sc.calibrate_inflation(cpi)
    x = sc.simulate_inflation(0.08, cal, months=120, n_paths=20_000, seed=1)
    realised = np.exp(np.median(x.sum(axis=1)) / 10) - 1
    assert abs(realised - 0.08) < 0.002, realised


def test_oracle_lag_zero_means_no_error():
    cpi, _ = dl.load_cpi()
    assert np.allclose(orc.lagged_error(cpi, "2020-01-01", 0).values, 0.0)


def test_median_resists_minority_attack():
    m = orc.manipulation_experiment(n_nodes=7, delta=0.10, n_sims=2_000)
    assert abs(m.loc[3, "median_error_%"]) < 0.1 and np.isclose(m.loc[4, "median_error_%"], 10.0)
    assert np.isclose(m.loc[1, "mean_error_%"], 100 * 0.10 / 7, atol=0.01)


def test_basket_starts_at_one_with_equal_weights():
    com = dl.load_commodities()
    b, w = hb.build_basket(com, "2015-01-01")
    assert np.isclose(b.iloc[0], 1.0) and np.allclose(w.iloc[0].values, 1 / len(hb.BASKET))


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print(f"ok  {t.__name__}")
    print(f"\nAll {len(tests)} tests passed.")
