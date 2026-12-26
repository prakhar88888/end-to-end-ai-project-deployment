# End-to-End AI Project Deployment (Capstone)

Churn prediction model, REST API, Streamlit dashboard, Docker images and CI
configuration for the Persevex capstone.

The user enters two values (`tenure_months`, `monthly_charges_usd`) in the web
UI or sends them to the API. The backend preprocesses the input, runs the saved
model, and returns a churn probability.

## Repository structure

```
.
├── app/
│   ├── main.py            FastAPI app: GET /, GET /health, POST /predict
│   ├── schemas.py         Pydantic request/response validation
│   ├── inference.py       Loads model artifacts and runs inference
│   └── ui.py              Streamlit frontend
├── model/
│   ├── churn_model.pkl    Serialized model (joblib)
│   ├── preprocessor.pkl   Serialized standard scaler (joblib)
│   ├── metadata.json      Version, feature order, limits, provenance
│   └── metrics.json       Holdout metrics on synthetic data
├── scripts/
│   ├── train_model.py     Trains and serializes model + preprocessor
│   └── baseline.py        Offline inference and invalid-input checks
├── tests/test_api.py      API tests with FastAPI TestClient
├── data/example_requests.csv
├── .github/workflows/ci.yml
├── Dockerfile             API image
├── Dockerfile.ui          Streamlit image
├── requirements-api.txt   API dependencies
├── requirements.txt       All app dependencies
├── requirements-dev.txt   App + test dependencies
├── DATA_DICTIONARY.md
└── README.md
```

## Model provenance (read before submitting)

- No real customer dataset was supplied. `scripts/train_model.py` generates a
  **synthetic** dataset from hand-authored logistic coefficients, then trains a
  scikit-learn `LogisticRegression` on scaled features.
- The model and its fitted `StandardScaler` preprocessor are saved with
  `joblib` in `model/`.
- Holdout metrics on synthetic data: accuracy 0.851, ROC AUC 0.918, log loss
  0.3574 (1000 test rows). These numbers show that the pipeline works. They are
  **not** real churn performance and must not be presented as such.
- If you must use your own model from an earlier project (Churn Predictor with
  more features, Plant Disease Classifier, or Twitter Sentiment Analyzer),
  replace `scripts/train_model.py` and the load/predict logic in
  `app/inference.py`, and update `app/schemas.py` and `app/ui.py` for the new
  input fields. Keep the saved preprocessor together with the model.

## Input contract

| Field | Type | Range | Notes |
|---|---|---|---|
| `tenure_months` | integer | 0 to 120 | Strict integer, no booleans or strings |
| `monthly_charges_usd` | number | 0 to 500 | Must be finite; NaN/Infinity rejected |

Extra fields are rejected. Invalid requests return HTTP 422.

Example response:

```json
{
  "churn_probability": 0.272305,
  "prediction": 0,
  "risk_label": "Low risk",
  "model_version": "churn-logreg-1.0.0"
}
```

## Run locally

Python 3.12 is required.

### 1. Create the environment and install dependencies

```bash
python -m venv .venv
# Windows (Git Bash):
source .venv/Scripts/activate
# Windows (cmd/PowerShell):
# .venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements-dev.txt
```

Note: on this PC a ready `.venv` already exists, Python 3.12.10 is installed at
`C:\Users\prakh\AppData\Local\Programs\Python\Python312\python.exe`, and the
project was tested on Windows with scikit-learn 1.10.0. Docker uses the same
Python 3.12 and pinned package versions.

### 2. Train and save the model (only if artifacts are missing or changed)

```bash
python scripts/train_model.py
```

### 3. Run offline checks (optional)

```bash
python scripts/baseline.py
python -m pytest -q
```

### 4. Start the API

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Interactive docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

Test with cURL:

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"tenure_months": 12, "monthly_charges_usd": 70}'

# Invalid input -> HTTP 422
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"tenure_months": -5, "monthly_charges_usd": 70}'
```

### 5. Start the Streamlit UI (second terminal)

```bash
source .venv/Scripts/activate
streamlit run app/ui.py
```

Open http://localhost:8501. The UI calls `http://localhost:8000/predict` by
default. To change the backend, set `API_URL` to the API base URL or full
`/predict` URL:

```bash
API_URL=http://localhost:8000 streamlit run app/ui.py
```

The UI shows a clear error if the API is unreachable or returns HTTP 422.

## Run with Docker

Build and run the API:

```bash
docker build -t churn-api .
docker run --rm -p 8000:8000 churn-api
```

Build and run the UI (API must be reachable from the container):

```bash
docker build -f Dockerfile.ui -t churn-ui .
docker run --rm -p 8501:8501 \
  -e API_URL=http://host.docker.internal:8000 \
  churn-ui
```

Then open http://localhost:8501. The API container uses port `$PORT` when set
(cloud hosts set it), otherwise 8000. The UI image uses `$PORT` or 8501.

## Deploy to Render (recommended, free plan)

1. Push this folder to a new GitHub repository.
2. In Render: **New > Web Service**, connect the repository.
3. API service settings:
   - Runtime: **Docker**
   - Dockerfile path: `Dockerfile`
   - Health check path: `/health`
   - Instance type: Free
4. Deploy and copy the public URL (for example
   `https://churn-predictor-api.onrender.com`). Test it:
   - `https://<api-url>/health`
   - `https://<api-url>/docs`
5. In Render: **New > Web Service** again, same repository.
6. UI service settings:
   - Runtime: **Docker**
   - Dockerfile path: `Dockerfile.ui`
   - Environment variable: `API_URL = https://<api-url>` (the URL from step 4)
7. Deploy and open the public UI URL. Send a prediction and test an invalid
   input.

Render redeploys automatically when you push to GitHub. Free services sleep
after inactivity, so the first request can take up to about a minute.

Other hosting options from the brief: Railway, AWS EC2 (free tier), Google
Cloud Run. The Docker files work on any container host.

## CI

`.github/workflows/ci.yml` runs the API tests and the offline inference check on
GitHub Actions for every push and pull request. Keep the `main` branch name or
update the workflow. Automatic deployment on push comes from the Render GitHub
connection.

## Deliverables and current status

| Deliverable | Status |
|---|---|
| GitHub repo with `/model`, `/app/main.py`, `Dockerfile`, `requirements.txt`, `README.md` | Done. Public repo: https://github.com/prakhar88888/end-to-end-ai-project-deployment |
| API `/health` and `/predict` tested with Postman/cURL | Done. Live API tested: valid input returns 200, invalid input returns 422. Include Postman in the demo video. |
| Streamlit dashboard connected to the API with error states | Done and deployed. Live UI: https://churn-ui-2uxi.onrender.com (12 and 70 gives 27.2%, Low risk). |
| Live public URL | Done on Render: API https://churn-api-rkpv.onrender.com and UI https://churn-ui-2uxi.onrender.com |
| Docker build and container test | Images build and run on Render. A local `docker build` was not run because Docker is not installed on this PC. |
| Demo video | **Still to do.** Record the Postman API test and the UI use in a browser. |
| Submission | **Still to do.** Fill `demo_video_url` in `../submission_details.json`, rebuild the ZIP, and upload it to the portal. |

## Submission package (Persevex portal)

The portal asks for one ZIP with the PPT, PDF, source code and live link.

1. Edit `../submission_details.json` (next to this project folder) and add:
   `live_app_url`, `api_base_url`, `github_url`, `demo_video_url`.
2. Run the builder from this project folder:

```bash
pip install -r requirements-submission.txt   # only needed once
python scripts/build_submission.py
```

It rebuilds the PDF, PPT, links file, source copy and ZIP with your real links.
The output is `../Major_Project_Submission.zip`. If any link is empty, the ZIP
is named `Major_Project_Submission_DRAFT_DO_NOT_UPLOAD.zip` so it cannot be
uploaded by mistake.

Inside the ZIP:

- `01_Project_Report.pdf` - project report
- `02_Project_Presentation.pptx` - presentation
- `03_Live_Links_and_Project_Details.txt` - live links and test steps
- `04_Submission_Checklist.txt` - what to do before upload
- `Source_Code/` - complete repository (no `.venv`, no secrets)

## Limitations

- Synthetic toy data and model: educational only.
- No authentication or rate limiting: do not send personal or sensitive data.
- `joblib`/`pickle` files can run code when loaded. Only load artifacts you
  created yourself.
- The API has no request-size limit beyond the small JSON schema.
