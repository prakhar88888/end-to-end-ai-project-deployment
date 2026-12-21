"""Load the saved model artifacts and run inference.

The model (scikit-learn LogisticRegression) and its preprocessor
(scikit-learn StandardScaler) are loaded once when the API starts.
Only load artifacts that you created yourself, because pickle/joblib
files can execute arbitrary code when loaded.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import joblib

MODEL_DIR = Path(__file__).resolve().parents[1] / "model"
MODEL_PATH = MODEL_DIR / "churn_model.pkl"
PREPROCESSOR_PATH = MODEL_DIR / "preprocessor.pkl"
METADATA_PATH = MODEL_DIR / "metadata.json"


class InvalidInputError(ValueError):
    """Raised when an input value is outside the supported range."""


@lru_cache(maxsize=1)
def _load_artifacts():
    if not MODEL_PATH.exists() or not PREPROCESSOR_PATH.exists():
        raise FileNotFoundError(
            "Model artifacts are missing. Run: python scripts/train_model.py"
        )
    model = joblib.load(MODEL_PATH)
    preprocessor = joblib.load(PREPROCESSOR_PATH)
    with METADATA_PATH.open(encoding="utf-8") as f:
        metadata = json.load(f)
    return model, preprocessor, metadata


def model_metadata() -> dict:
    return _load_artifacts()[2]


def _check_number(name: str, value: float, low: float, high: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidInputError(f"{name} must be a number")
    if not math.isfinite(value):
        raise InvalidInputError(f"{name} must be a finite number")
    if not low <= value <= high:
        raise InvalidInputError(f"{name} must be between {low} and {high}")


def predict(tenure_months: int, monthly_charges_usd: float) -> dict:
    """Predict churn probability for one customer."""
    model, preprocessor, metadata = _load_artifacts()
    limits = metadata["input_limits"]
    _check_number(
        "tenure_months", tenure_months, limits["tenure_months"][0], limits["tenure_months"][1]
    )
    _check_number(
        "monthly_charges_usd",
        monthly_charges_usd,
        limits["monthly_charges_usd"][0],
        limits["monthly_charges_usd"][1],
    )

    features = [[float(tenure_months), float(monthly_charges_usd)]]
    scaled = preprocessor.transform(features)
    probability = float(model.predict_proba(scaled)[0][1])
    prediction = int(probability >= metadata["threshold"])

    return {
        "churn_probability": round(probability, 6),
        "prediction": prediction,
        "risk_label": "High risk" if prediction == 1 else "Low risk",
        "model_version": metadata["version"],
    }
