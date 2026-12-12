"""
SmogCast - dataset construction.

Turns the raw hourly JSON files into one daily panel with leakage-safe
features. Every feature for day t is computed from information available
at the END of day t; the targets are day t+1 and t+2.

Run:  python src/build_dataset.py
Writes: data/processed/daily_raw.csv, data/processed/dataset.csv
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"

CITIES = ["Lahore", "Faisalabad", "Multan", "Gujranwala"]

# Columns averaged to a daily value (concentrations + meteorology)
MEAN_COLS = [
    "pm2_5", "pm10", "dust", "carbon_monoxide",
    "nitrogen_dioxide", "sulphur_dioxide", "aerosol_optical_depth",
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "wind_speed_10m", "boundary_layer_height", "surface_pressure",
]


def load_city(city: str) -> pd.DataFrame:
    aq = json.loads((RAW / f"aq_{city}.json").read_text())["hourly"]
    wx = json.loads((RAW / f"wx_{city}.json").read_text())["hourly"]

    aq_df = pd.DataFrame(aq)
    wx_df = pd.DataFrame(wx)

    df = aq_df.merge(wx_df, on="time", how="inner", suffixes=("", "_wx"))
    df["time"] = pd.to_datetime(df["time"])
    df["city"] = city
    return df


def to_daily(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate hourly -> daily, preserving wind as a vector so that
    north (360 deg) does not average with south (180 deg) to 'calm'."""
    df = df.copy()
    rad = np.deg2rad(df["wind_direction_10m"].astype(float))
    df["wind_u"] = -np.sin(rad)   # east-west component
    df["wind_v"] = -np.cos(rad)   # north-south component

    df["date"] = df["time"].dt.floor("D")

    agg = {c: "mean" for c in MEAN_COLS}
    agg["precipitation"] = "sum"      # daily total rainfall
    agg["wind_u"] = "mean"
    agg["wind_v"] = "mean"

    out = df.groupby("date", as_index=False).agg(agg)
    out["city"] = df["city"].iloc[0]
    return out


def add_features(d: pd.DataFrame) -> pd.DataFrame:
    """Add temporal, lag and rolling features. Safe: uses only past values."""
    d = d.sort_values("date").reset_index(drop=True)

    # --- calendar ---
    doy = d["date"].dt.dayofyear
    d["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    d["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    d["month"] = d["date"].dt.month

    # --- stubble-burning seasons (Punjab: Oct-Nov wheat/rice, Apr-May) ---
    d["burn_season"] = d["month"].isin([10, 11, 4, 5]).astype(int)
    d["winter"] = d["month"].isin([11, 12, 1, 2]).astype(int)

    # --- persistence / lag features (the core of any nowcast) ---
    for lag in (1, 2, 3, 5, 7, 10, 14):
        d[f"pm25_lag{lag}"] = d["pm2_5"].shift(lag)
    for w in (3, 7, 14):
        s = d["pm2_5"].shift(1)
        d[f"pm25_roll{w}"] = s.rolling(w).mean()
        d[f"pm25_std{w}"] = s.rolling(w).std()
    d["pm25_min7"] = d["pm2_5"].shift(1).rolling(7).min()
    d["pm25_max7"] = d["pm2_5"].shift(1).rolling(7).max()
    d["pm25_delta1"] = d["pm2_5"].shift(1) - d["pm2_5"].shift(2)

    # --- dispersion / ventilation: shallow boundary layer traps smoke ---
    d["ventilation"] = d["wind_speed_10m"] * d["boundary_layer_height"]
    d["log_ventilation"] = np.log1p(d["ventilation"].clip(lower=0))

    # --- chemistry ratios (source fingerprints for the mixing model) ---
    # NOTE: CAMS historical archive returns pm10_wildfires as all-null for
    # this region, so biomass is inferred from CO/NO2 + season instead.
    d["co_no2"] = d["carbon_monoxide"] / d["nitrogen_dioxide"].clip(lower=1e-3)
    d["pm25_pm10"] = d["pm2_5"] / d["pm10"].clip(lower=1e-3)
    d["dust_frac"] = (d["dust"] / d["pm10"].clip(lower=1e-3)).clip(0, 1)

    # --- targets: next day and day after ---
    d["y_h1"] = d["pm2_5"].shift(-1)
    d["y_h2"] = d["pm2_5"].shift(-2)

    return d


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    frames = []
    for city in CITIES:
        print(f"[build] {city}")
        frames.append(to_daily(load_city(city)))

    daily = pd.concat(frames, ignore_index=True)
    daily.to_csv(PROC / "daily_raw.csv", index=False)
    print(f"daily panel: {daily.shape[0]} rows x {daily.shape[1]} cols")

    featured = pd.concat(
        [add_features(g) for _, g in daily.groupby("city")], ignore_index=True
    )
    featured.to_csv(PROC / "dataset.csv", index=False)

    usable = featured.dropna(subset=["y_h1", "pm25_lag7", "pm2_5"]).shape[0]
    print(f"featured panel: {featured.shape[0]} rows, {usable} usable for training")
    print(featured[["date", "city", "pm2_5", "y_h1", "y_h2"]].tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
