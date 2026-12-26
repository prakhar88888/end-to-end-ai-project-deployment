"""Streamlit frontend for the churn prediction API.

Set the API base URL with the API_URL environment variable.
Default: http://localhost:8000
"""
from __future__ import annotations

import os

import requests
import streamlit as st

st.set_page_config(page_title="Churn Predictor", page_icon="📊")


def api_endpoint() -> str:
    url = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
    if not url.endswith("/predict"):
        url = f"{url}/predict"
    return url


st.title("Customer Churn Predictor")
st.caption("Capstone demo. The model is trained on synthetic data for learning only.")

with st.form("predict-form"):
    tenure = st.number_input(
        "Tenure (months)", value=12, step=1,
        help="How long the customer has been with the company (0 to 120).",
    )
    charges = st.number_input(
        "Monthly charges (USD)", value=70.0, step=1.0,
        help="Current monthly bill in US dollars (0 to 500).",
    )
    submitted = st.form_submit_button("Predict churn risk")

if submitted:
    payload = {"tenure_months": int(tenure), "monthly_charges_usd": float(charges)}
    try:
        with st.spinner("Calling the prediction API. Free hosting can take up to a minute to wake up..."):
            response = requests.post(api_endpoint(), json=payload, timeout=90)
    except requests.RequestException:
        st.error(
            "Cannot reach the prediction API. Free hosting can take up to a minute "
            "to wake up: wait and try again. If it still fails, check the API_URL setting."
        )
    else:
        if response.status_code == 200:
            result = response.json()
            probability = result["churn_probability"]
            prediction = result["prediction"]
            st.subheader("Result")
            col1, col2 = st.columns(2)
            col1.metric("Churn probability", f"{probability:.1%}")
            col2.metric("Prediction", result["risk_label"])
            st.progress(min(max(probability, 0.0), 1.0))
            if prediction == 1:
                st.warning("This customer is likely to churn.")
            else:
                st.success("This customer is likely to stay.")
            with st.expander("Raw API response"):
                st.json(result)
        elif response.status_code == 422:
            st.error("Invalid input. Check that values are in the supported range.")
            try:
                st.json(response.json())
            except ValueError:
                pass
        else:
            st.error(f"API error (HTTP {response.status_code}). Try again later.")

st.divider()
endpoint = api_endpoint()
docs_url = endpoint.removesuffix("/predict") + "/docs"
st.caption(f"API endpoint (POST only): `{endpoint}`")
st.caption(f"Test the API in the [interactive docs]({docs_url}).")
