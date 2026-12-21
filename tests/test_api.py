"""API tests using FastAPI TestClient."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_info():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["predict"] == "POST /predict"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True
    assert body["model_version"]


@pytest.mark.parametrize(
    "payload",
    [
        {"tenure_months": 12, "monthly_charges_usd": 70},
        {"tenure_months": 0, "monthly_charges_usd": 0.0},
        {"tenure_months": 120, "monthly_charges_usd": 500.0},
        {"tenure_months": 60, "monthly_charges_usd": 35.5},
    ],
)
def test_predict_valid(payload):
    response = client.post("/predict", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert 0.0 <= body["churn_probability"] <= 1.0
    assert body["prediction"] in (0, 1)
    assert body["risk_label"] in ("Low risk", "High risk")
    assert body["model_version"]


def test_predict_high_risk_scores_above_low_risk():
    low = client.post("/predict", json={"tenure_months": 110, "monthly_charges_usd": 20}).json()
    high = client.post("/predict", json={"tenure_months": 1, "monthly_charges_usd": 450}).json()
    assert high["churn_probability"] > low["churn_probability"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"tenure_months": 12},
        {"monthly_charges_usd": 70},
        {"tenure_months": 12, "monthly_charges_usd": 70, "extra": 1},
        {"tenure_months": "12", "monthly_charges_usd": 70},
        {"tenure_months": 12, "monthly_charges_usd": "70"},
        {"tenure_months": 12.5, "monthly_charges_usd": 70},
        {"tenure_months": True, "monthly_charges_usd": 70},
        {"tenure_months": -1, "monthly_charges_usd": 70},
        {"tenure_months": 121, "monthly_charges_usd": 70},
        {"tenure_months": 12, "monthly_charges_usd": -0.1},
        {"tenure_months": 12, "monthly_charges_usd": 500.1},
    ],
)
def test_predict_invalid(payload):
    response = client.post("/predict", json=payload)
    assert response.status_code == 422


def test_predict_rejects_infinity():
    response = client.post(
        "/predict",
        content='{"tenure_months": 12, "monthly_charges_usd": Infinity}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
