# Why did defensive trend lose most of its Sharpe?

**The portfolio lost a persistent source of bond returns.** Credit ETFs contributed +1.94 percentage points per year in development and −0.32 in the holdout. That swing accounts for 0.580 of the 0.777 decline in net Sharpe. LQD and EMB alone account for 0.418. The largest loss occurred in 2022, when credit, government bonds and equities all detracted.

This retrospective study uses the archived [v19 positions and returns](../locked_test/). It leaves the [original decision](../../LOCKED_TEST_RESULT_REPORT.md) intact. The 2021–2024 sample has now informed diagnosis. Any proposed repair needs independent evidence.

![Sharpe decomposition, yearly credit contribution and rolling diagnostics](diagnosis.png)

## Two starting points give different answers

| [Window](summary.csv) | Annual net mean | Realized vol | Gross Sharpe | Net Sharpe | Mean gross exposure | Top five share |
|---|---:|---:|---:|---:|---:|---:|
| Train 2008–2016 | 2.44% | 2.02% | 1.238 | 1.210 | 61.0% | 83.3% |
| Development 2017–2020 | 3.62% | 3.90% | 0.945 | 0.927 | 67.9% | 75.5% |
| Holdout 2021–2024 | 0.58% | 3.88% | 0.182 | 0.150 | 75.4% | 78.0% |

From **training**, Sharpe lost 1.061 using unrounded values. Higher volatility cost 0.359, credit cost 0.655 and rates cost 0.163. Equities offset 0.156. Training includes calibration and is an optimistic reference. See [training bridge](train_sleeves.csv) and [ETF detail](train_assets.csv).

From **development**, realized volatility barely changed. Average gross exposure rose. The decline was concentrated in gross returns, with only a modest additional drag from borrowing.

| [Development to holdout](development_sleeves.csv) | Annual mean change (bp) | Sharpe change |
|---|---:|---:|
| Credit | −225.6 | −0.580 |
| Equity | −40.3 | −0.104 |
| Rates | −31.8 | −0.082 |
| Commodities, metals and USD | −1.0 | −0.003 |
| Transactions | +0.3 | +0.001 |
| Borrow | −5.3 | −0.014 |
| Volatility | — | +0.004 |
| **Total** | **−303.8** | **−0.777** |

Daily starting weights times adjusted returns reconcile to gross P&L. Costs enter separately with negative signs. Means are daily averages times 252, distinct from CAGR. Volatility uses sample standard deviation times √252. Sharpe follows the frozen zero-cash-rate convention. For each return source, multiply its annual mean change by the average of the two inverse volatilities. Multiply the change in inverse volatility by the average total mean for the volatility term. This symmetric identity splits interactions equally and sums exactly before rounding. Shares measure accounting contributions, without causal identification. Top five share uses absolute values of cumulative arithmetic ETF contributions.

## What changed inside credit?

| [ETF](development_assets.csv) | Average weight, development → holdout | Annual gross contribution change |
|---|---:|---:|
| LQD | 6.20% → 7.79% | −92.2 bp |
| EMB | 9.09% → 8.69% | −70.6 bp |
| MUB | 8.57% → 1.70% | −49.2 bp |
| HYG | 8.81% → 9.33% | −13.6 bp |

Average credit weight fell from 32.67% to 27.51%. LQD exposure actually rose as its annual arithmetic return fell from +7.78% to −2.53%. Across the four ETFs, **190.2 bp** of the deterioration came from underlying ETF returns, **10.5 bp** from average weights and **24.9 bp** from changing weight–return covariance.

For each ETF, split mean daily contribution into mean weight times mean return plus population covariance. Use midpoint weights and returns to split the product change. Covariance includes drift and rebalancing. It cannot isolate discretionary timing skill. The credit classification includes duration exposure, so this result cannot distinguish yield changes from credit spreads. [Inputs](credit.csv) · [Decomposition](credit_bridge.csv)

## When did diversification break down?

In [2022](annual.csv) the strategy lost **8.93%** compounded. Credit contributed −5.20 points, rates −2.09 and equity −1.68 on an arithmetic basis. Credit recovered +2.71 and +1.17 points in 2023 and 2024. Annual net and SPY returns compound, while sleeve contributions sum daily returns.

[Regime breakdown](regimes.csv) uses prior-close SPY direction over 63 sessions and 21-session annualized volatility at or above 20%. High-volatility days contributed +0.59 points per year in development and −1.10 in the holdout. Even calm rising markets contributed less (+2.32 to +1.25). Contributions include state frequency. The rising, high-volatility holdout cell has just 40 days. These descriptive thresholds were chosen after seeing results.

## Did the portfolio earn more than market exposure?

At the same ex-post volatility, SPY earned an annual arithmetic mean of 3.27% versus 3.62% for v19 in development and 3.31% versus 0.58% in the holdout. The benchmark scales SPY by realized volatility and assumes zero cash return and no costs. It is a retrospective comparator.

Daily SPY beta moved from 0.162 to 0.172. The annualized SPY-only intercept fell from +0.89% to −1.84%. Adding IEF, GLD, DBC and UUP changes the conclusion. The [five-ETF regression](factors.csv) explains 91.6% of holdout variation, with an IEF coefficient of 0.287 and annual intercept of −0.40% versus −0.86% in development. The SPY-only intercept absorbs omitted bond exposure. Both models use contemporaneous raw returns with an intercept. Neither establishes statistically significant alpha.

## Did the signal stop working?

[Mean cross-sectional rank IC](decay.csv) at actual rebalance dates

| Forward sessions | 1 | 5 | 10 | 21 | 63 |
|---|---:|---:|---:|---:|---:|
| Development | −0.025 | +0.039 | +0.009 | −0.010 | +0.014 |
| Holdout | +0.033 | −0.009 | +0.016 | +0.023 | +0.045 |

The five-session calibration horizon weakened, but longer horizons did not show broad deterioration. Each observation ranks eligible sizing scores including tied zeros against subsequent compounded returns starting the next session. Require eight pairs and nonconstant ranks. Drop labels crossing a window boundary. Longer labels overlap. Cross-sectional IC only measures relative ordering, one aspect of a time-series strategy. These observations do not justify switching horizons.

[Rolling Sharpe and beta](rolling.csv) use 252 sessions within each window. [Rolling IC](signal.csv) averages 12 valid decisions. Holdout rolling Sharpe ranged from −2.20 to +3.23. A single end date obscures this dispersion.

## Decision and reproduction

Keep trading disabled. A future study could predeclare a static bond-and-equity benchmark and test incremental returns after duration matching. It would require fresh observations. No parameters or acceptance rules changed here.

From the repository root with the existing requirements installed, run

```bash
python -m scripts.failure_attribution
python -m scripts.plot_failure_attribution
python -m pytest -q
```

The script verifies source and ledger hashes, reads archived weights, and rebuilds sizing scores for IC only. It never invokes the locked-test runner. All tables use decimal returns unless labeled otherwise.
