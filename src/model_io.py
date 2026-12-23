"""Model loading and inference for the Cairo 24-hour PM2.5 forecaster."""
import json

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from features import HORIZON, build_features


class MLP(nn.Module):
    def __init__(self, n_in):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, 128), nn.ReLU(), nn.Dropout(0.15),
            nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.10),
            nn.Linear(64, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


def add_future_weather(df: pd.DataFrame, X: pd.DataFrame) -> pd.DataFrame:
    """Next-24h weather columns.

    In production these come from the free Open-Meteo forecast API, which
    serves hourly temperature, humidity, pressure, wind, rain and cloud for
    the next 7 days. During training the same columns are filled from the
    archived observations, i.e. the model is trained with a perfect weather
    forecast. See the documentation for what that assumption is worth.
    """
    rad = np.deg2rad(df["wind_direction_10m"])
    X = X.copy()
    X["fut_temp"] = df["temperature_2m"].shift(-HORIZON)
    X["fut_rh"] = df["relative_humidity_2m"].shift(-HORIZON)
    X["fut_dew"] = df["dew_point_2m"].shift(-HORIZON)
    X["fut_press"] = df["surface_pressure"].shift(-HORIZON)
    X["fut_precip"] = df["precipitation"].shift(-HORIZON)
    X["fut_cloud"] = df["cloud_cover"].shift(-HORIZON)
    X["fut_wind_speed"] = df["wind_speed_10m"].shift(-HORIZON)
    X["fut_wind_u"] = (-df["wind_speed_10m"] * np.cos(rad)).shift(-HORIZON)
    X["fut_wind_v"] = (-df["wind_speed_10m"] * np.sin(rad)).shift(-HORIZON)
    return X


class Forecaster:
    """Loads the saved ensemble and predicts PM2.5 24 hours ahead."""

    def __init__(self, model_dir: str = "models"):
        self.card = json.load(open(f"{model_dir}/model_card.json"))
        self.features = self.card["features"]
        self.weights = self.card["ensemble_weights"]
        self.gbr = joblib.load(f"{model_dir}/gbr_pm25_24h.joblib")
        self.q10 = joblib.load(f"{model_dir}/q10_pm25_24h.joblib")
        self.q90 = joblib.load(f"{model_dir}/q90_pm25_24h.joblib")
        self.scaler = joblib.load(f"{model_dir}/mlp_scaler.joblib")
        ckpt = torch.load(f"{model_dir}/mlp_pm25_24h.pth", map_location="cpu", weights_only=False)
        self.mlp = MLP(ckpt["n_features"])
        self.mlp.load_state_dict(ckpt["state_dict"])
        self.mlp.eval()

    def predict_features(self, X: pd.DataFrame) -> pd.DataFrame:
        """Predict from an already-built feature frame (columns = self.features)."""
        X = X[self.features]
        with torch.no_grad():
            p_mlp = self.mlp(torch.tensor(self.scaler.transform(X.values), dtype=torch.float32)).numpy()
        p_gbr = self.gbr.predict(X)
        yhat = self.weights["gbr"] * p_gbr + self.weights["mlp"] * p_mlp
        return pd.DataFrame({
            "yhat": yhat, "yhat_gbr": p_gbr, "yhat_mlp": p_mlp,
            "lo80": self.q10.predict(X) + self.card["conformal"]["off_lo"],
            "hi80": self.q90.predict(X) + self.card["conformal"]["off_hi"],
        }, index=X.index)

    def predict_frame(self, raw: pd.DataFrame) -> pd.DataFrame:
        """raw: Open-Meteo hourly columns. Returns rows with yhat, lo80, hi80."""
        X = add_future_weather(raw, build_features(raw))
        X = X[self.features]
        ok = X.notna().all(axis=1)
        X = X[ok]
        if X.empty:
            raise ValueError("not enough history in the input frame to build features")
        out = self.predict_features(X)
        out["target_time"] = out.index + pd.Timedelta(hours=HORIZON)
        return out
