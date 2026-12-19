import numpy as np
import pandas as pd
import pytest

from scripts.failure_attribution import main, signal_ic


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    path = tmp_path_factory.mktemp("attribution")
    main(path)
    return {f.stem: pd.read_csv(f, index_col=0) for f in path.glob("*.csv")}


def test_reference_and_bridges(tables):
    s = tables["summary"].sharpe
    np.testing.assert_allclose(s, [1.210, .927, .150], atol=.0005)
    for name in ("train", "development"):
        for level in ("assets", "sleeves"):
            v = tables[f"{name}_{level}"]
            assert v.delta_sharpe.sum() == pytest.approx(s.holdout - s[name], abs=1e-10)


def test_credit_identity(tables):
    impact = tables["credit_bridge"].sum(axis=1)
    np.testing.assert_allclose(impact, tables["development_assets"].loc[impact.index, "delta_mean"])
    assert impact.sum() == pytest.approx(tables["development_sleeves"].loc["credit", "delta_mean"])


def test_regime_reconciliation(tables):
    for name, group in tables["regimes"].groupby(level=0):
        assert group.share.sum() == pytest.approx(1)
        assert group.contribution.sum() == pytest.approx(tables["summary"].loc[name, "mean"])


def test_forward_labels_exclude_current_and_cross_boundary():
    dates = pd.date_range("2021-01-01", periods=4)
    x = np.arange(10) * .001
    r = pd.DataFrame([-x, x, -x, x], index=dates)
    ic = signal_ic(r.abs(), r, dates, dates[0], dates[2], 1)
    assert list(ic.index) == list(dates[:2])
    np.testing.assert_allclose(ic, [1, -1])
