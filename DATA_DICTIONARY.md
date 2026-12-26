# Data dictionary

## API and UI inputs

| Field | Type | Range | Description |
|---|---|---|---|
| `tenure_months` | integer | 0 to 120 | Months the customer has been with the company. |
| `monthly_charges_usd` | number | 0 to 500 | Current monthly bill in US dollars. Values must be finite. |

Rows in `data/example_requests.csv` use these two columns:

```csv
tenure_months,monthly_charges_usd
12,70
0,0
```

The API rejects missing fields, extra fields, strings, booleans and values
outside the ranges above with HTTP 422.

## Model output

| Field | Type | Description |
|---|---|---|
| `churn_probability` | number | Probability from 0 to 1 that the customer will churn. |
| `prediction` | integer | 1 if `churn_probability` is at least 0.5, otherwise 0. |
| `risk_label` | string | `High risk` for 1, `Low risk` for 0. |
| `model_version` | string | Model version, `churn-logreg-1.0.0`. |

## Training data

No real customer dataset was used. `scripts/train_model.py` creates 5,000
synthetic records with these two features. The label (`1` = churn, `0` = stay)
comes from hand-written logistic coefficients stored in `model/metadata.json`.
The split is 80% train and 20% test. See the README for metrics and limits.
