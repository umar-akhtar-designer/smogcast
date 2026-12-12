"""
SmogCast - data acquisition.

Pulls hourly air-quality (CAMS) and weather (ERA5) reanalysis for major
central-Punjab cities from Open-Meteo. No API key required.

Sources
-------
Air quality : https://air-quality-api.open-meteo.com  (CAMS global reanalysis)
Weather     : https://archive-api.open-meteo.com      (ERA5 reanalysis)

Run:  python src/fetch_data.py
Writes one JSON per city per source into data/raw/.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

CITIES = {
    "Lahore":      (31.55, 74.34),
    "Faisalabad":  (31.42, 73.08),
    "Multan":      (30.20, 71.47),
    "Gujranwala":  (32.19, 74.19),
}

START = "2024-01-01"
END = "2026-12-05"          # ERA5 has a ~5 day lag
TZ = "Asia/Karachi"

AQ_VARS = [
    "pm2_5", "pm10", "pm10_wildfires", "dust",
    "carbon_monoxide", "nitrogen_dioxide", "sulphur_dioxide",
    "aerosol_optical_depth",
]

WX_VARS = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "wind_speed_10m", "wind_direction_10m", "precipitation",
    "boundary_layer_height", "surface_pressure",
]

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"


def get(url: str, params: dict, tries: int = 4) -> dict:
    last = None
    for attempt in range(1, tries + 1):
        try:
            r = requests.get(url, params=params, timeout=90)
            r.raise_for_status()
            payload = r.json()
            if "hourly" not in payload:
                raise RuntimeError(f"unexpected payload keys: {list(payload)[:8]}")
            return payload
        except Exception as exc:  # noqa: BLE001 - retry any transport/parse error
            last = exc
            wait = 2 * attempt
            print(f"    retry {attempt}/{tries} in {wait}s ({exc})", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"request failed: {url} :: {last}")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)

    for name, (lat, lon) in CITIES.items():
        print(f"[city] {name} ({lat}, {lon})")

        aq_path = RAW / f"aq_{name}.json"
        if aq_path.exists():
            print("  air quality: cached")
        else:
            print("  air quality: fetching ...")
            payload = get(AIR_QUALITY_URL, {
                "latitude": lat, "longitude": lon,
                "hourly": ",".join(AQ_VARS),
                "start_date": START, "end_date": END,
                "timezone": TZ,
            })
            aq_path.write_text(json.dumps(payload))
            print(f"  air quality: {len(payload['hourly']['time'])} hours")

        wx_path = RAW / f"wx_{name}.json"
        if wx_path.exists():
            print("  weather: cached")
        else:
            print("  weather: fetching ...")
            payload = get(WEATHER_URL, {
                "latitude": lat, "longitude": lon,
                "hourly": ",".join(WX_VARS),
                "start_date": START, "end_date": END,
                "timezone": TZ,
            })
            wx_path.write_text(json.dumps(payload))
            print(f"  weather: {len(payload['hourly']['time'])} hours")

        time.sleep(1.0)  # be polite to the free API

    print("\nDone. Raw files in", RAW)


if __name__ == "__main__":
    main()
