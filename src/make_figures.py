"""
SmogCast - figures for the report.

Produces four publication-ready PNGs into figures/:
  fig1_forecast.png  - 2026 forecast vs observed vs persistence, with the band
  fig2_skill.png     - RMSE by model and horizon, with % improvement
  fig4_episodes.png  - episode typing (monthly composition + diagnostic space)
  fig3_alerts.png    - alert-operating curve + band coverage

Run:  python src/make_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"

CITY = "Lahore"
EPISODE = 150.0

COL = {
    "actual": "#111111",
    "model": "#1266c9",
    "persist": "#e07b00",
    "band": "#9dc3ef",
    "dust": "#c9a227",
    "bio": "#b23a48",
    "stag": "#5c6b73",
    "mix": "#8e7cc3",
}


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25, linewidth=0.6)
    ax.tick_params(labelsize=9)


def fig_forecast():
    d = pd.read_csv(PROC / "predictions.csv", parse_dates=["date"])
    d = d[d["city"] == CITY].sort_values("date")

    fig, ax = plt.subplots(figsize=(12, 4.2), dpi=160)
    ax.fill_between(d["date"], d["q10"], d["q90"], color=COL["band"],
                    alpha=0.55, linewidth=0, label="10-90% prediction band")
    ax.plot(d["date"], d["pred_persistence"], color=COL["persist"],
            linewidth=1.1, alpha=0.85, label="persistence (tomorrow = today)")
    ax.plot(d["date"], d["pred_blend"], color=COL["model"],
            linewidth=1.6, label="SmogCast (blended)")
    ax.plot(d["date"], d["actual"], color=COL["actual"],
            linewidth=1.3, label="observed daily mean")

    ax.axhline(EPISODE, color="#b23a48", linewidth=0.9, linestyle=":")
    ax.text(d["date"].iloc[len(d) // 4], EPISODE + 10,
            "150 ug/m3 episode threshold", fontsize=8, color="#b23a48",
            ha="left")
    ax.set_ylim(0, float(max(d["actual"].max(), d["q90"].max())) * 1.08)

    ax.set_ylabel("PM2.5  (ug/m3, 24h mean)")
    ax.set_title(f"SmogCast 24-hour forecast, {CITY}, 2026 (unseen year)",
                 fontsize=12, loc="left", weight="semibold")
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper left")
    style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "fig1_forecast.png")
    plt.close(fig)


def fig_skill():
    m = json.loads((ROOT / "metrics.json").read_text())
    models = ["persistence", "ridge", "gbm_delta", "blend", "stack"]
    labels = ["persistence", "ridge", "GBM (residual)", "blend", "stacked"]
    h1 = [m["horizons"]["h1"][k]["rmse"] for k in models]
    h2 = [m["horizons"]["h2"][k]["rmse"] for k in models]

    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=160)
    y = np.arange(len(models))
    ax.barh(y - 0.19, h1, height=0.36, color=COL["model"], label="next day (+24h)")
    ax.barh(y + 0.19, h2, height=0.36, color="#7fb3e8", label="day after (+48h)")

    for i, k in enumerate(models):
        imp1 = m["horizons"]["h1"][k]["improvement_vs_persistence_pct"]
        imp2 = m["horizons"]["h2"][k]["improvement_vs_persistence_pct"]
        ax.text(h1[i] + 0.3, i - 0.19, f"{h1[i]:.1f}  ({imp1:+.1f}%)",
                va="center", fontsize=8)
        ax.text(h2[i] + 0.3, i + 0.19, f"{h2[i]:.1f}  ({imp2:+.1f}%)",
                va="center", fontsize=8)

    ax.set_yticks(y, labels)
    ax.set_xlabel("RMSE (ug/m3, lower is better)")
    ax.set_xlim(0, max(h2) * 1.45)
    ax.set_title("Forecast skill on the unseen 2026 year", fontsize=12,
                 loc="left", weight="semibold")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "fig2_skill.png")
    plt.close(fig)


def fig_episodes():
    a = pd.read_csv(PROC / "attribution.csv", parse_dates=["date"])
    a = a[a["date"] >= "2026-01-01"].copy()

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), dpi=160,
                             gridspec_kw={"width_ratios": [1, 1.15]})

    # (a) composition of bad days by month
    bad = a[a["pm2_5"] >= EPISODE].copy()
    bad["month"] = bad["date"].dt.month
    order = ["dust", "biomass_combustion", "stagnation", "mixed"]
    tab = (bad.groupby(["month", "episode_type"]).size()
           .unstack(fill_value=0).reindex(columns=order, fill_value=0))
    bottom = np.zeros(len(tab))
    colors = [COL["dust"], COL["bio"], COL["stag"], COL["mix"]]
    names = ["dust", "biomass / combustion", "stagnation", "mixed"]
    for c, col, name in zip(tab.columns, colors, names):
        axes[0].bar(tab.index, tab[c], bottom=bottom, color=col, label=name)
        bottom += tab[c].values

    axes[0].set_xticks(range(1, 13))
    axes[0].set_xlabel("month of 2026")
    axes[0].set_ylabel(f"city-days with PM2.5 >= {int(EPISODE)}")
    axes[0].set_title("(a) What kind of episode is it?", fontsize=11, loc="left")
    axes[0].legend(frameon=False, fontsize=8)
    style(axes[0])

    # (b) diagnostic space
    s = a.sample(min(len(a), 1400), random_state=0)
    sc = axes[1].scatter(s["dust_share"], s["biomass_index"],
                         c=np.clip(s["pm2_5"], 20, 250), cmap="YlOrRd",
                         s=14, alpha=0.8, linewidths=0)
    axes[1].axhline(1.15, color="#555", linewidth=0.9, linestyle="--")
    axes[1].axvline(0.35, color="#555", linewidth=0.9, linestyle="--")
    axes[1].text(0.02, 2.05, "combustion fingerprint", fontsize=8, color="#b23a48")
    axes[1].text(0.52, 0.35, "crustal dust", fontsize=8, color="#8a6d1a")
    axes[1].set_xlabel("dust share  (dust / PM10)")
    axes[1].set_ylabel("biomass index  (CO/NO2, clean-season = 1)")
    axes[1].set_title("(b) Episode diagnostics, 2026", fontsize=11, loc="left")
    cb = fig.colorbar(sc, ax=axes[1], pad=0.01)
    cb.set_label("PM2.5 (ug/m3)", fontsize=8)
    style(axes[1])

    fig.tight_layout()
    fig.savefig(FIG / "fig4_episodes.png")
    plt.close(fig)


def fig_alerts():
    d = pd.read_csv(PROC / "predictions.csv", parse_dates=["date"])
    y = d["actual"].values
    q90 = d["q90"].values
    bad = y >= EPISODE
    good = ~bad

    thresholds = np.linspace(40, 260, 120)
    capture = [float(np.mean(q90[bad] >= t)) for t in thresholds]
    false_alarm = [float(np.mean(q90[good] >= t)) for t in thresholds]

    inside = float(np.mean((y >= d["q10"].values) & (y <= d["q90"].values)))

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), dpi=160)

    axes[0].plot(false_alarm, capture, color=COL["model"], linewidth=2)
    i = int(np.argmin(np.abs(thresholds - EPISODE)))
    axes[0].scatter([false_alarm[i]], [capture[i]], color="#b23a48", zorder=5)
    axes[0].annotate(f"operating point\n{100*capture[i]:.0f}% caught,\n"
                     f"{100*false_alarm[i]:.1f}% false alarms",
                     (false_alarm[i], capture[i]), textcoords="offset points",
                     xytext=(14, -28), fontsize=8)
    axes[0].set_xlabel("false-alarm rate (clean days flagged)")
    axes[0].set_ylabel("hit rate (episodes flagged)")
    axes[0].set_title("(a) Upper-band alert performance", fontsize=11, loc="left")
    axes[0].set_xlim(0, 0.4)
    axes[0].set_ylim(0, 1.02)
    style(axes[0])

    # calibration by month
    d["month"] = d["date"].dt.month
    cov = d.groupby("month").apply(
        lambda g: float(np.mean((g["actual"] >= g["q10"]) & (g["actual"] <= g["q90"]))),
        include_groups=False,
    )
    axes[1].bar(cov.index, cov.values, color=COL["model"], alpha=0.85)
    axes[1].axhline(0.8, color="#b23a48", linewidth=1, linestyle="--")
    axes[1].text(1, 0.81, "nominal 80% coverage", fontsize=8, color="#b23a48")
    axes[1].set_ylim(0, 1.0)
    axes[1].set_xticks(range(1, 13))
    axes[1].set_xlabel("month of 2026")
    axes[1].set_ylabel("share of days inside band")
    axes[1].set_title(f"(b) Band coverage (overall {inside*100:.0f}%)",
                      fontsize=11, loc="left")
    style(axes[1])

    fig.tight_layout()
    fig.savefig(FIG / "fig3_alerts.png")
    plt.close(fig)
    return {"coverage": inside}


def fig_validation():
    sv = pd.read_csv(PROC / "station_validation.csv", parse_dates=["date"])
    pred = pd.read_csv(PROC / "predictions.csv", parse_dates=["date"])
    pred = pred[pred["city"] == "Lahore"]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3), dpi=160)

    meta = {
        25135: ("US Diplomatic Post (BAM)", "#b23a48"),
        14671505: ("EPD: Univ. of Central Punjab", "#1266c9"),
        14686631: ("EPD: Samanabad", "#8a6d1a"),
    }
    ax = axes[0]
    hi = 0
    for sid, g in sv.groupby("sensor_id"):
        name, col = meta.get(int(sid), (str(sid), "#777"))
        ax.scatter(g["cams_pm25"], g["station_pm25"], s=9, alpha=0.45,
                   color=col, linewidths=0, label=name)
        hi = max(hi, float(g["station_pm25"].max()), float(g["cams_pm25"].max()))
    ax.plot([0, hi], [0, hi], color="#111", linewidth=1, linestyle="--")
    ax.set_xlim(0, hi * 1.03)
    ax.set_ylim(0, hi * 1.03)
    ax.set_xlabel("CAMS reanalysis PM2.5 (ug/m3)")
    ax.set_ylabel("ground monitor PM2.5 (ug/m3)")
    ax.set_title("(a) Does the reanalysis match the ground?", fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    style(ax)

    s = sv[sv["sensor_id"] == 14671505][["date", "station_pm25"]]
    m = pred.merge(s, on="date")
    ax = axes[1]
    ax.plot(m["date"], m["station_pm25"], color="#8a8f96", linewidth=1.0,
            label="EPD station (ground truth)")
    ax.plot(m["date"], m["pred_persistence"], color=COL["persist"],
            linewidth=1.0, alpha=0.9, label="persistence")
    ax.plot(m["date"], m["pred_blend"], color=COL["model"], linewidth=1.5,
            label="SmogCast")
    ax.set_ylabel("PM2.5 (ug/m3, 24h mean)")
    ax.set_title("(b) 2026 forecast checked against a real instrument",
                 fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=7.5, ncol=3, loc="upper left")
    style(ax)

    fig.tight_layout()
    fig.savefig(FIG / "fig5_validation.png")
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    fig_forecast()
    fig_skill()
    fig_episodes()
    info = fig_alerts()
    if (PROC / "station_validation.csv").exists():
        fig_validation()
        print("validation figure written")
    print("figures written to", FIG)
    print("band coverage:", round(info["coverage"], 3))
