"""Render the post-holdout diagnostic from the published tables."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from scripts.failure_attribution import OUT


def main():
    navy, red, teal = "#132F47", "#B8412B", "#00796F"
    plt.rcParams.update({"text.color": navy, "axes.labelcolor": navy,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.spines.bottom": False})
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.4))
    fig.subplots_adjust(left=.12, right=.97, top=.81, bottom=.13, wspace=.30, hspace=.53)
    fig.text(.04, .93, "Credit drove most of the decline in Sharpe", size=22, weight="bold")
    fig.text(.04, .877, "Frozen v19   /   2017–2020 development vs. 2021–2024 holdout   /   Post-hoc analysis", size=12)
    a, b, c, d = axes.flat
    bridge = pd.read_csv(OUT / "development_sleeves.csv", index_col=0).delta_sharpe
    v = bridge.reindex(["credit", "equity", "rates", "volatility"])
    v.loc["other"] = bridge.drop(v.index).sum()
    v = v.reindex(["credit", "equity", "rates", "other", "volatility"])
    a.barh(v.index, v, color=[red if x < 0 else teal for x in v])
    a.invert_yaxis()
    a.set_xlim(-.63, .14)
    for i, val in enumerate(v):
        a.text((val if i == 0 else 0)+.012, i, f"{val:+.3f}", va="center", color="white" if i == 0 else navy)
    yearly = pd.read_csv(OUT / "annual.csv", index_col=0).loc[2017:]
    b.bar(yearly.index, yearly.credit*100, color=[red if x < 0 else teal for x in yearly.credit])
    b.axhline(0, color=navy, lw=.7)
    for ax, file, key in [(c, "rolling", "sharpe"), (d, "signal", "rolling_ic")]:
        frame = pd.read_csv(OUT / f"{file}.csv", index_col=0, parse_dates=True)
        for label, color in [("development", teal), ("holdout", navy)]:
            series = frame.loc[frame.window == label, key].dropna()
            ax.plot(series.index, series, color=color, lw=1.6, label=label)
        ax.axhline(0, color="grey", lw=.7)
        ax.legend(frameon=False, ncol=2, fontsize=8, loc="upper center")
        ax.margins(y=.23)
    for ax, title in zip(axes.flat, ["Change in net Sharpe by source", "Annual credit contribution (pp)",
                                     "Trailing 252-session net Sharpe", "5-session rank IC, 12-decision average"]):
        ax.set_title(title, loc="left", pad=10, weight="bold", color=navy)
        ax.tick_params(length=0, colors=navy, labelsize=9)
        ax.set_axisbelow(True)
        ax.grid(axis="x" if ax is a else "y", color="#E2E8ED")
    fig.text(.04, .035, "Annual contributions sum daily gross returns. Rolling windows restart at each sample boundary. Other includes costs and remaining sleeves.", size=9)
    fig.savefig(OUT / "diagnosis.png", dpi=160)


if __name__ == "__main__":
    main()
