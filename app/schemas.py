"""Pydantic request and response models for the prediction API."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenure_months: int = Field(
        strict=True,
        ge=0,
        le=120,
        description="Months the customer has been with the company (0-120).",
        examples=[12],
    )
    monthly_charges_usd: float = Field(
        strict=True,
        ge=0,
        le=500,
        allow_inf_nan=False,
        description="Monthly charges in USD (0-500).",
        examples=[70.0],
    )


class PredictResponse(BaseModel):
    churn_probability: float = Field(ge=0, le=1)
    prediction: int = Field(ge=0, le=1, description="1 = likely to churn, 0 = likely to stay.")
    risk_label: str
    model_version: str


class HealthResponse(BaseModel):
    status: str
    model_version: str
    model_loaded: bool
