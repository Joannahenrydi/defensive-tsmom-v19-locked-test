"""Read-only, post-holdout analysis of the archived v19 return stream."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from strategy.v19 import (
    TRAIN, DEVELOPMENT, LOCKED_TEST, FROZEN_SOURCE_SHA256, asset_sleeves,
    build_defensive_tsmom, forward_total_return_labels, load_data, sha256,
)

ARCHIVE = Path("reports/locked_test")
OUT = Path("reports/failure_attribution")
WINDOWS = dict(train=TRAIN, development=DEVELOPMENT, holdout=LOCKED_TEST)
FACTORS = ["SPY", "IEF", "GLD", "DBC", "UUP"]


def read_inputs():
    source = Path("inputs/etf_daily.csv")
    hashes = {a["path"]: a["sha256"] for a in
              json.loads((ARCHIVE / "run_manifest.json").read_text())["artifacts"]}
    hashes[str(source)] = FROZEN_SOURCE_SHA256

    def check(path):
        if sha256(path) != hashes[str(path)]:
            raise ValueError(f"Source mismatch: {path}")
        return path

    def frame(name):
        return pd.read_csv(check(ARCHIVE / name), index_col=0, parse_dates=True)

    data = load_data(check(source))
    r = data["returns"]
    daily = frame("baseline_daily.csv")
    weights = frame("baseline_weights.csv.gz")[r.columns]
    dates = frame("baseline_rebalances.csv").index
    if not daily.index.equals(r.index) or not weights.index.equals(r.index):
        raise ValueError("Session mismatch")
    if weights.isna().any().any() or (weights.abs().gt(1e-10) & r.isna()).any().any():
        raise ValueError("Missing position or held return")
    gross = weights * r.fillna(0)
    np.testing.assert_allclose(gross.sum(axis=1), daily.gross_return, atol=1e-10, rtol=0)
    np.testing.assert_allclose(daily.gross_return - daily.transaction_cost - daily.borrow_cost,
                               daily.net_return, atol=1e-12, rtol=0)
    return data, daily, weights, gross, dates


def bridge(parts, start, end):
    a, b = [parts.loc[s:e] for s, e in (start, end)]
    va, vb = [x.sum(axis=1).std() * np.sqrt(252) for x in (a, b)]
    ma, mb = a.mean() * 252, b.mean() * 252
    result = pd.DataFrame({"from_mean": ma, "to_mean": mb, "delta_mean": mb - ma,
                           "delta_sharpe": (mb - ma) * (1 / va + 1 / vb) / 2})
    result.loc["volatility", "delta_sharpe"] = (ma.sum() + mb.sum()) * (1/vb - 1/va) / 2
    np.testing.assert_allclose(result.delta_sharpe.sum(), mb.sum()/vb - ma.sum()/va)
    return result


def signal_ic(score, returns, dates, start, end, horizon):
    future, last = forward_total_return_labels(returns, horizon)
    sample = dates[(dates >= start) & (last.loc[dates] <= end).values]
    x, y = score.loc[sample], future.loc[sample]
    ok = x.notna() & y.notna()
    a, b = x.where(ok).rank(axis=1), y.where(ok).rank(axis=1)
    a, b = a.sub(a.mean(axis=1), axis=0), b.sub(b.mean(axis=1), axis=0)
    scale = np.sqrt(a.pow(2).sum(axis=1) * b.pow(2).sum(axis=1))
    return (a*b).sum(axis=1).div(scale.where(scale.gt(0))).where(ok.sum(axis=1) >= 8).dropna()


def fit(y, factors):
    x = np.column_stack([np.ones(len(y)), factors])
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    residual = y.to_numpy() - x @ coef
    return dict(alpha=coef[0]*252, r2=1-residual.var()/y.var(ddof=0),
                **dict(zip(factors.columns, coef[1:])))


def main(out=OUT):
    out.mkdir(exist_ok=True, parents=True)
    data, daily, weights, pnl, dates = read_inputs()
    r = data["returns"]
    score = build_defensive_tsmom(data)["sizing_score"]
    costs = -daily[["transaction_cost", "borrow_cost"]]
    sleeves = pnl.T.groupby(asset_sleeves()).sum().T
    parts = sleeves.join(costs)
    np.testing.assert_allclose(parts.sum(axis=1), daily.net_return, atol=1e-10, rtol=0)
    for name, window in list(WINDOWS.items())[:2]:
        for key, stream in [("sleeves", parts), ("assets", pnl.join(costs))]:
            bridge(stream, window, LOCKED_TEST).to_csv(out / f"{name}_{key}.csv")
    credit = asset_sleeves().loc[lambda x: x == "credit"].index
    rows = []
    for label, (lo, hi) in list(WINDOWS.items())[1:]:
        w, ret = weights.loc[lo:hi, credit], r.loc[lo:hi, credit]
        if ret.isna().any().any():
            raise ValueError("Incomplete credit benchmark")
        static = w.mean() * ret.mean() * 252
        active = (w * ret).mean() * 252 - static
        rows.append(pd.DataFrame(dict(window=label, weight=w.mean(), market=ret.mean()*252,
                                      static=static, timing=active)))
    pd.concat(rows).to_csv(out / "credit.csv", index_label="ticker")
    a, b = rows
    effects = pd.DataFrame(dict(
        market=(b.market-a.market)*(a.weight+b.weight)/2,
        allocation=(b.weight-a.weight)*(a.market+b.market)/2,
        timing=b.timing-a.timing))
    effects.to_csv(out / "credit_bridge.csv", index_label="ticker")
    summary, decay, regimes, annual, factors = {}, [], [], [], []
    rolls, ic_paths = [], []
    spy = r.SPY
    up = data["close"].SPY.shift(1).pct_change(63, fill_method=None).gt(0)
    high = spy.rolling(21).std().shift(1).mul(np.sqrt(252)).ge(.20)
    for name, (start, end) in WINDOWS.items():
        d = daily.loc[start:end]
        y = d.net_return
        market = spy.loc[y.index]
        vol = y.std()*np.sqrt(252)
        single = fit(y, market.to_frame())
        bench = market * vol/(market.std()*np.sqrt(252))
        abs_pnl = pnl.loc[y.index].sum().abs().sort_values(ascending=False)
        summary[name] = dict(mean=y.mean()*252, vol=vol, sharpe=y.mean()*252/vol,
                             gross_sharpe=d.gross_return.mean()*np.sqrt(252)/d.gross_return.std(),
                             gross_exposure=d.gross.mean(), net_exposure=d.net.mean(),
                             spy_beta=single["SPY"], spy_alpha=single["alpha"],
                             spy_corr=y.corr(market), matched_spy_mean=bench.mean()*252,
                             top5=abs_pnl.head().sum()/abs_pnl.sum(),
                             long_pnl=pnl.where(weights > 0, 0).loc[y.index].sum().sum()*252/len(y))
        if name != "train":
            factors.append(dict(window=name, **fit(y, r.loc[y.index, FACTORS])))
        rolling = y.rolling(252)
        rolls.append(pd.DataFrame(dict(window=name, sharpe=rolling.mean()*np.sqrt(252)/rolling.std(),
                                       beta=rolling.cov(market)/market.rolling(252).var())))
        for h in [1, 5, 10, 21, 63]:
            ic = signal_ic(score, r, dates, start, end, h)
            decay.append(dict(window=name, horizon=h, n=len(ic), rank_ic=ic.mean()))
            if h == 5:
                ic_paths.append(pd.DataFrame(dict(window=name, ic=ic, rolling_ic=ic.rolling(12).mean())))
        for year, z in y.groupby(y.index.year):
            annual.append(dict(year=year, net=(1+z).prod()-1, spy=(1+market.loc[z.index]).prod()-1,
                               **parts.loc[z.index].sum().to_dict()))
        for key, z in y.groupby([up.loc[y.index], high.loc[y.index]]):
            regimes.append(dict(window=name, up=key[0], high_vol=key[1], n=len(z),
                                share=len(z)/len(y), contribution=z.sum()*252/len(y),
                                conditional_mean=z.mean()*252))
    pd.DataFrame(summary).T.to_csv(out / "summary.csv")
    for key, rows in dict(decay=decay, regimes=regimes, annual=annual, factors=factors).items():
        pd.DataFrame(rows).to_csv(out / f"{key}.csv", index=False)
    for key, rows in dict(rolling=rolls, signal=ic_paths).items():
        pd.concat(rows).to_csv(out / f"{key}.csv", index_label="session")


if __name__ == "__main__":
    main()
