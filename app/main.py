"""FastAPI backend for the churn prediction capstone.

Endpoints:
    GET  /        -> service information
    GET  /health  -> liveness check for the hosting platform
    POST /predict -> run the model on one customer record
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .inference import InvalidInputError, model_metadata, predict
from .schemas import HealthResponse, PredictRequest, PredictResponse

app = FastAPI(
    title="Churn Prediction API",
    description=(
        "Deployment capstone API. Sends one customer record to a saved "
        "scikit-learn model and returns a churn probability."
    ),
    version="1.0.0",
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Return 422 with simple details and never echo values like Infinity."""
    errors = [
        {
            "loc": [str(part) for part in error.get("loc", [])],
            "msg": str(error.get("msg", "Invalid input")),
            "type": str(error.get("type", "value_error")),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/", tags=["info"])
def root():
    return {
        "service": "churn-prediction-api",
        "docs": "/docs",
        "health": "/health",
        "predict": "POST /predict",
    }


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health():
    try:
        version = model_metadata()["version"]
        return {"status": "ok", "model_version": version, "model_loaded": True}
    except Exception:
        return {"status": "degraded", "model_version": "unknown", "model_loaded": False}


@app.post("/predict", response_model=PredictResponse, tags=["prediction"])
def prediction(body: PredictRequest):
    try:
        return predict(body.tenure_months, body.monthly_charges_usd)
    except InvalidInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
