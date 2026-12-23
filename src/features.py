"""Feature engineering for the Cairo PM2.5 24-hour forecaster.

Every feature is computed from data that is known at the issue time t.
The target is PM2.5 24 hours after t. No future information enters the
features (no centred windows, no shift(-k) anywhere except the target).
"""
import json

import numpy as np
import pandas as pd

HORIZON = 24  # hours

POLL_VARS = [
    "pm2_5", "pm10", "nitrogen_dioxide", "ozone", "sulphur_dioxide",
    "carbon_monoxide", "dust", "aerosol_optical_depth", "european_aqi",
]
WX_VARS = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "surface_pressure", "wind_speed_10m", "wind_direction_10m",
    "precipitation", "cloud_cover",
]


def load_json_frame(path: str) -> pd.DataFrame:
    """Open-Meteo hourly JSON -> DataFrame indexed by local time."""
    hourly = json.load(open(path))["hourly"]
    df = pd.DataFrame(hourly)
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time").astype(float)


def load_frame(aq_path: str, wx_path: str) -> pd.DataFrame:
    aq = load_json_frame(aq_path)
    wx = load_json_frame(wx_path)
    df = aq.join(wx, how="inner")
    return df.sort_index()


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return a feature frame aligned to df's index (same rows)."""
    f = pd.DataFrame(index=df.index)
    pm = df["pm2_5"]

    # --- current state ---
    for v in POLL_VARS:
        f[v] = df[v]
    f["pm25_pm10_ratio"] = df["pm2_5"] / df["pm10"].replace(0, np.nan)
    f["no2_o3_ratio"] = df["nitrogen_dioxide"] / df["ozone"].replace(0, np.nan)

    # --- pollution history (past only) ---
    for lag in (1, 2, 3, 6, 12, 24, 48, 72):
        f[f"pm25_lag{lag}"] = pm.shift(lag)
    for win in (6, 24, 72):
        f[f"pm25_roll{win}"] = pm.rolling(win).mean()
    f["pm25_roll24_std"] = pm.rolling(24).std()
    f["pm25_trend6"] = pm - pm.rolling(6).mean()
    f["pm25_trend24"] = pm - pm.rolling(24).mean()
    f["pm25_max24"] = pm.rolling(24).max()
    f["pm10_roll24"] = df["pm10"].rolling(24).mean()
    f["dust_roll24"] = df["dust"].rolling(24).mean()

    # --- weather at issue time ---
    for v in ("temperature_2m", "relative_humidity_2m", "dew_point_2m",
              "surface_pressure", "wind_speed_10m", "precipitation",
              "cloud_cover"):
        f[v] = df[v]
    # wind as vector so direction wraps correctly
    rad = np.deg2rad(df["wind_direction_10m"])
    f["wind_u"] = -df["wind_speed_10m"] * np.cos(rad)  # +u = eastward
    f["wind_v"] = -df["wind_speed_10m"] * np.sin(rad)  # +v = northward
    f["rh_roll24"] = df["relative_humidity_2m"].rolling(24).mean()
    f["wind_roll24"] = df["wind_speed_10m"].rolling(24).mean()
    f["rain_24"] = df["precipitation"].rolling(24).sum()

    # --- calendar / season (cyclical) ---
    hour = df.index.hour.values
    doy = df.index.dayofyear.values
    f["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    f["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    f["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    f["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    f["doy_sin2"] = np.sin(4 * np.pi * doy / 365.25)
    f["doy_cos2"] = np.cos(4 * np.pi * doy / 365.25)
    f["dow"] = df.index.dayofweek.values
    f["is_weekend"] = (df.index.dayofweek.values >= 5).astype(float)

    return f


def feature_names() -> list:
    """Column order produced by build_features on a complete frame."""
    idx = pd.date_range("2024-01-01", periods=24 * 10, freq="h")
    dummy = pd.DataFrame({c: 1.0 for c in POLL_VARS + WX_VARS}, index=idx)
    return list(build_features(dummy).columns)
