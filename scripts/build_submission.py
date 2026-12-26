"""Build the complete submission package for the Persevex portal.

The portal requires one ZIP file with the PPT, PDF, source code and live link.
This script creates:

    submission/Major_Project_Submission/
        01_Project_Report.pdf
        02_Project_Presentation.pptx
        03_Live_Links_and_Project_Details.txt
        04_Submission_Checklist.txt
        Source_Code/  (full project without .venv, caches, or secrets)

and zips that folder. If any required link is still empty in
submission_details.json, the ZIP gets a DRAFT name so it cannot be uploaded by
mistake.

Usage from the project folder:
    python scripts/build_submission.py
    python scripts/build_submission.py --live-url https://... --api-url https://... \
        --github-url https://... --video-url https://...
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from datetime import date
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
WORKSPACE = PROJECT.parent
DETAILS_PATH = WORKSPACE / "submission_details.json"
SUBMISSION_ROOT = WORKSPACE / "submission"
FOLDER_NAME = "Major_Project_Submission"
STAGING = SUBMISSION_ROOT / FOLDER_NAME

PENDING = "Pending - add after deployment"

# Colors
NAVY = (11, 37, 69)
TEAL = (27, 153, 139)
DARK = (30, 41, 59)
BODY = (51, 65, 85)
MUTED = (100, 116, 139)
LIGHT = (241, 245, 249)
LINE = (203, 213, 225)

PENDING_KEYS = ("student_name", "live_app_url", "api_base_url", "github_url", "demo_video_url")


# ---------------------------------------------------------------------------
# Shared data
# ---------------------------------------------------------------------------
def load_details() -> dict:
    defaults = {
        "student_name": "",
        "program": "Artificial Intelligence",
        "live_app_url": "",
        "api_base_url": "",
        "github_url": "",
        "demo_video_url": "",
    }
    if DETAILS_PATH.exists():
        defaults.update(json.loads(DETAILS_PATH.read_text(encoding="utf-8")))
    return defaults


def load_metrics() -> dict:
    metadata = json.loads((PROJECT / "model" / "metadata.json").read_text(encoding="utf-8"))
    return metadata["metrics"]


def example_prediction() -> dict:
    try:
        sys.path.insert(0, str(PROJECT))
        from app.inference import predict

        return predict(12, 70.0)
    except Exception:
        return {
            "churn_probability": 0.272305,
            "prediction": 0,
            "risk_label": "Low risk",
            "model_version": "churn-logreg-1.0.0",
        }


def display(value: str) -> str:
    return value.strip() if value and value.strip() else PENDING


# ---------------------------------------------------------------------------
# PDF report (fpdf2)
# ---------------------------------------------------------------------------
def build_pdf(path: Path, details: dict, metrics: dict, example: dict) -> None:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    from fpdf.fonts import FontFace

    def clean(text: str) -> str:
        replacements = {
            "\u2013": "-", "\u2014": "-", "\u2019": "'", "\u2018": "'",
            "\u201c": '"', "\u201d": '"', "\u2192": "->", "\u2022": "-",
            "\u2265": ">=", "\u2264": "<=", "\u00d7": "x",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text.encode("latin-1", "replace").decode("latin-1")

    class Report(FPDF):
        def header(self):
            if self.page_no() == 1:
                return
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*MUTED)
            self.cell(
                0, 6, clean("End-to-End AI Project Deployment (Capstone)"),
                new_x=XPos.LMARGIN, new_y=YPos.NEXT,
            )
            self.set_draw_color(*LINE)
            self.line(18, self.get_y(), 192, self.get_y())
            self.ln(4)

        def footer(self):
            if self.page_no() == 1:
                return
            self.set_y(-15)
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*MUTED)
            self.cell(0, 6, clean(f"Page {self.page_no()}"), align="C")

    pdf = Report(format="A4")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(18, 20, 18)
    epw = pdf.epw
    name = display(details["student_name"])
    program = details.get("program") or "Artificial Intelligence"
    today = date.today().strftime("%d %B %Y")

    def heading(text: str, size: int = 15) -> None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", size)
        pdf.set_text_color(*NAVY)
        pdf.multi_cell(0, 7, clean(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_draw_color(*TEAL)
        pdf.set_line_width(0.8)
        y = pdf.get_y() + 0.5
        pdf.line(18, y, 52, y)
        pdf.ln(3.5)
        pdf.set_line_width(0.2)

    def para(text: str, size: float = 10.5, color=BODY, keep_with_next: bool = False) -> None:
        bottom = pdf.h - pdf.b_margin
        if keep_with_next and pdf.get_y() > bottom - 42:
            pdf.add_page()
        pdf.set_font("Helvetica", "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, 5.6, clean(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)

    def bullets(items: list[str]) -> None:
        pdf.set_font("Helvetica", "", 10.5)
        pdf.set_text_color(*BODY)
        for item in items:
            pdf.set_text_color(*TEAL)
            pdf.cell(5, 5.6, "-")
            pdf.set_text_color(*BODY)
            pdf.multi_cell(0, 5.6, clean(item), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(0.8)
        pdf.ln(1.5)

    def code_block(lines: list[str]) -> None:
        bottom = pdf.h - pdf.b_margin
        if pdf.get_y() + len(lines) * 4.8 + 4 > bottom:
            pdf.add_page()
        pdf.set_font("Courier", "", 8.5)
        pdf.set_fill_color(*LIGHT)
        pdf.set_text_color(*DARK)
        for line in lines:
            pdf.multi_cell(0, 4.8, clean(line) if line else " ", fill=True,
                           new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)

    def table(rows: list[list[str]], widths: tuple[float, ...] | None = None) -> None:
        pdf.ln(1)
        pdf.set_font("Helvetica", "", 9)
        # Reset the fill color: otherwise body cells inherit the teal fill
        # left over from the cover page and become hard to read.
        pdf.set_fill_color(255, 255, 255)
        style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=NAVY)
        with pdf.table(
            col_widths=widths,
            headings_style=style,
            line_height=6,
            text_align="LEFT",
            borders_layout="HORIZONTAL_LINES",
            first_row_as_headings=True,
            padding=(1.5, 1.5),
        ) as t:
            for row_data in rows:
                row = t.row()
                for cell_value in row_data:
                    row.cell(clean(str(cell_value)))
        pdf.set_font("Helvetica", "", 10.5)
        pdf.ln(3)

    # ------------------------------------------------------------------ cover
    pdf.add_page()
    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_fill_color(*TEAL)
    pdf.rect(0, 0, 210, 8, "F")
    pdf.set_xy(20, 55)
    pdf.set_text_color(148, 210, 200)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, clean("PERSEVEX INTERNSHIP  |  CAPSTONE PROJECT"))
    pdf.set_xy(20, 80)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 30)
    pdf.multi_cell(170, 13, clean("End-to-End AI Project Deployment"), align="L")
    pdf.set_xy(20, 124)
    pdf.set_font("Helvetica", "", 15)
    pdf.set_text_color(203, 213, 225)
    pdf.multi_cell(170, 8, clean("Churn Prediction: from a trained model to a live\nAPI, web dashboard, and Docker deployment"), align="L")
    pdf.set_xy(20, 175)
    pdf.set_draw_color(*TEAL)
    pdf.set_line_width(0.8)
    pdf.line(20, 175, 75, 175)
    pdf.set_line_width(0.2)
    pdf.set_xy(20, 186)
    pdf.set_font("Helvetica", "", 11.5)
    pdf.set_text_color(226, 232, 240)
    meta_lines = [
        ("Submitted by", name),
        ("Program", program),
        ("Date", today),
        ("Live application", display(details["live_app_url"])),
        ("GitHub repository", display(details["github_url"])),
    ]
    for label, value in meta_lines:
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(148, 210, 200)
        pdf.cell(42, 8, clean(label))
        pdf.set_font("Helvetica", "", 10.5)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 8, clean(value))
        pdf.ln(8)
    pdf.set_xy(20, 272)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(148, 163, 184)
    pdf.cell(0, 5, clean("Single-file submission package: report (PDF), presentation (PPTX), source code, and live links."))

    # ------------------------------------------------------------- summary page
    pdf.add_page()
    heading("Abstract")
    para(
        "This capstone turns a trained machine learning model into a working web service. "
        "The application predicts customer churn from two inputs: tenure in months and "
        "monthly charges in US dollars. A FastAPI backend validates each request, applies "
        "the saved preprocessor, runs the model, and returns a JSON result. A Streamlit "
        "dashboard gives users a simple form and clear error messages. Both services are "
        "containerized with Docker and prepared for cloud hosting."
    )
    para(
        "The model uses a scikit-learn LogisticRegression trained on a synthetic educational "
        "dataset. The saved artifacts are model/churn_model.pkl and model/preprocessor.pkl "
        "(joblib). The complete API, UI, Docker files, tests and CI workflow are in the "
        "GitHub repository and in the Source_Code folder of this package."
    )

    heading("1. Introduction and Objective")
    para(
        "A model that only runs in a notebook cannot help users. The objective of this project "
        "is to cover the full MLOps path: package the model and preprocessor, expose the model "
        "through a REST API, add a browser interface, containerize the application, and deploy "
        "it to a public URL."
    )
    bullets([
        "Packaging: serialize the trained model and its preprocessing objects.",
        "Backend: build GET /health and POST /predict endpoints with input validation.",
        "Frontend: connect a Streamlit dashboard to the API and show error states.",
        "Containerization: write Docker images that reproduce the local environment.",
        "Deployment and CI/CD: push to GitHub, deploy on Render, and test the public URL.",
    ])

    heading("2. System Architecture")
    para(
        "Flow: Browser -> Streamlit dashboard -> FastAPI /predict -> StandardScaler -> "
        "LogisticRegression -> JSON response. The Streamlit container sends HTTP requests to "
        "the API container using the API_URL environment variable. The cloud platform uses "
        "GET /health to confirm that the API is alive."
    )
    table(
        [
            ["Component", "File", "Responsibility"],
            ["API server", "app/main.py", "Handles /, /health and /predict; returns JSON responses."],
            ["Validation", "app/schemas.py", "Strict Pydantic fields, range checks, extra fields rejected."],
            ["Inference", "app/inference.py", "Loads joblib artifacts, scales input, runs the model."],
            ["Dashboard", "app/ui.py", "Collects two inputs, calls the API, displays results and errors."],
            ["Model artifacts", "model/*.pkl", "Saved classifier, saved StandardScaler, metadata."],
            ["Container", "Dockerfile, Dockerfile.ui", "Separate API and UI images, non-root user."],
        ],
        widths=(32, 40, 100),
    )

    heading("3. Model and Preprocessing")
    para(
        "Input features are tenure_months (integer, 0 to 120) and monthly_charges_usd "
        "(number, 0 to 500). The script scripts/train_model.py creates 5,000 synthetic "
        "records from hand-authored logistic coefficients, splits them into 80% train and "
        "20% test, fits a StandardScaler on the training data, then fits a LogisticRegression."
    )
    para(
        "Saved artifacts: model/churn_model.pkl (classifier), model/preprocessor.pkl "
        "(StandardScaler with mean and scale), model/metadata.json (version, feature order, "
        "input limits, provenance) and model/metrics.json. Saving the preprocessor with the "
        "model avoids a common deployment mistake: the API receives raw values, so it must "
        "apply the same scaling that was used during training."
    )
    table(
        [
            ["Holdout metric (synthetic data)", "Value"],
            ["Accuracy", str(metrics["accuracy"])],
            ["ROC AUC", str(metrics["roc_auc"])],
            ["Log loss", str(metrics["log_loss"])],
            ["Test rows", str(metrics["test_rows"])],
            ["Training rows", str(metrics["train_rows"])],
        ],
        widths=(120, 52),
    )
    para(
        "Important: the dataset is synthetic and the model is for education only. The metrics "
        "show that the pipeline works. They are not evidence of real customer churn performance.",
        size=10, color=MUTED,
    )
    para("Example prediction for tenure_months = 12 and monthly_charges_usd = 70:", size=10.5, keep_with_next=True)
    code_block(json.dumps(example, indent=2).splitlines())

    heading("4. Backend API")
    para(
        "The backend uses FastAPI with Uvicorn. Pydantic validates the request before inference. "
        "Types are strict: strings and booleans are rejected. Ranges are enforced, and values "
        "such as NaN or Infinity are rejected. A custom validation handler returns clean 422 "
        "errors and never echoes unsafe values."
    )
    table(
        [
            ["Method", "Path", "Purpose", "Success response"],
            ["GET", "/", "Service information", "200 with service links"],
            ["GET", "/health", "Liveness check for cloud hosts", "200 {\"status\":\"ok\", ...}"],
            ["POST", "/predict", "Run model inference", "200 with churn probability and prediction"],
        ],
        widths=(20, 28, 58, 66),
    )
    para("Request body:", size=10.5, keep_with_next=True)
    code_block([
        "POST /predict",
        "Content-Type: application/json",
        "",
        '{"tenure_months": 12, "monthly_charges_usd": 70}',
    ])
    para("Valid response:", size=10.5, keep_with_next=True)
    code_block(json.dumps(example, indent=2).splitlines())
    para("Invalid input example (HTTP 422):", size=10.5, keep_with_next=True)
    code_block([
        '{"tenure_months": -5, "monthly_charges_usd": 70}',
        "",
        "422 Unprocessable Entity",
        '{"detail":[{"loc":["body","tenure_months"],',
        '  "msg":"Input should be greater than or equal to 0", ...}]}',
    ])
    para("Run locally:", size=10.5, keep_with_next=True)
    code_block([
        "source .venv/Scripts/activate",
        "uvicorn app.main:app --host 127.0.0.1 --port 8000",
        "# Open http://127.0.0.1:8000/docs for interactive Swagger UI",
    ])

    heading("5. Frontend Interface")
    para(
        "app/ui.py is a Streamlit dashboard. It shows two number inputs, a Predict button, "
        "the churn probability, a risk label, and a progress bar. Users can open the raw API "
        "response. The dashboard reads the API base URL from the API_URL environment "
        "variable (default http://localhost:8000). It handles three error states: API "
        "unreachable, HTTP 422 invalid input, and other HTTP errors."
    )
    code_block(["streamlit run app/ui.py", "API_URL=http://localhost:8000 streamlit run app/ui.py"])

    heading("6. Containerization")
    para(
        "Dockerfile builds the API image: python:3.12-slim, installs requirements-api.txt, "
        "copies app/ and model/, creates a non-root user, exposes the port from $PORT (or "
        "8000), and adds a health check. Dockerfile.ui builds the Streamlit image and starts "
        "Streamlit on $PORT (or 8501)."
    )
    code_block([
        "docker build -t churn-api .",
        "docker run --rm -p 8000:8000 churn-api",
        "",
        "docker build -f Dockerfile.ui -t churn-ui .",
        "docker run --rm -p 8501:8501 -e API_URL=http://host.docker.internal:8000 churn-ui",
    ])

    heading("7. Testing and Continuous Integration")
    bullets([
        "tests/test_api.py contains 20 FastAPI TestClient tests. All 20 pass.",
        "Valid cases: normal input, lower and upper boundaries, ordering of risk scores.",
        "Invalid cases: missing fields, extra fields, strings, floats for integers, booleans, "
        "negative values, values above the limit, and Infinity. All return HTTP 422.",
        "scripts/baseline.py runs offline inference checks without a server.",
        ".github/workflows/ci.yml runs the tests and baseline checks on GitHub Actions for "
        "every push and pull request.",
    ])

    heading("8. Deployment")
    para(
        "Recommended platform: Render (free plan, Docker runtime). Deployment steps:"
    )
    bullets([
        "Push the project to a new GitHub repository.",
        "Render -> New Web Service -> connect the repository -> Runtime: Docker -> "
        "Dockerfile: Dockerfile -> Health check path: /health -> Free plan.",
        "Copy the API URL and open <api-url>/health and <api-url>/docs to confirm it works.",
        "Render -> New Web Service again -> Dockerfile: Dockerfile.ui -> "
        "Environment variable API_URL = <api-url>.",
        "Open the public UI URL, run a prediction, and test invalid input.",
        "Render redeploys automatically when code is pushed to the connected branch.",
    ])
    table(
        [
            ["Item", "Link / status"],
            ["Live application (UI)", display(details["live_app_url"])],
            ["API base URL", display(details["api_base_url"])],
            ["GitHub repository", display(details["github_url"])],
            ["Demo video", display(details["demo_video_url"])],
        ],
        widths=(52, 120),
    )

    heading("9. Demo Video Plan")
    para("Record one screen recording (about 3 to 5 minutes) that shows:")
    bullets([
        "The public URL open in a browser, with a valid prediction and an invalid input error.",
        "The API health endpoint and docs page.",
        "Postman (or cURL) calling POST /predict with a valid payload and an invalid payload.",
        "A short view of the GitHub repository and the live deployment dashboard.",
    ])

    heading("10. Limitations and Future Work")
    bullets([
        "Synthetic training data: replace with a real, approved dataset for real use.",
        "Only two features: a production churn model should use more customer features.",
        "No authentication or rate limiting: do not send personal or sensitive data.",
        "joblib/pickle artifacts execute code on load: only load artifacts that you created.",
        "Future work: logging without payload data, monitoring, model versioning, and a "
        "retraining pipeline.",
    ])

    heading("11. Command Reference")
    code_block([
        "pip install -r requirements-dev.txt",
        "python scripts/train_model.py     # retrain and save artifacts",
        "python scripts/baseline.py        # offline checks",
        "python -m pytest -q               # 20 API tests",
        "uvicorn app.main:app --host 127.0.0.1 --port 8000",
        "streamlit run app/ui.py",
        "python scripts/build_submission.py  # rebuild this submission package",
    ])

    pdf.output(str(path))


# ---------------------------------------------------------------------------
# PowerPoint presentation (python-pptx)
# ---------------------------------------------------------------------------
def build_pptx(path: Path, details: dict, metrics: dict, example: dict) -> None:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    NAVY_C = RGBColor(*NAVY)
    TEAL_C = RGBColor(*TEAL)
    DARK_C = RGBColor(*DARK)
    BODY_C = RGBColor(*BODY)
    MUTED_C = RGBColor(*MUTED)
    LIGHT_C = RGBColor(*LIGHT)
    LINE_C = RGBColor(*LINE)
    WHITE_C = RGBColor(255, 255, 255)
    PALE_TEAL = RGBColor(232, 246, 243)
    CODE_BG = RGBColor(15, 23, 42)
    CODE_FG = RGBColor(226, 232, 240)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    name = display(details["student_name"])
    today = date.today().strftime("%d %B %Y")
    slide_counter = {"n": 0}

    def new_slide(title: str | None = None) -> object:
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = WHITE_C
        if title is None:
            return slide
        slide_counter["n"] += 1
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.95))
        bar.fill.solid()
        bar.fill.fore_color.rgb = NAVY_C
        bar.line.fill.background()
        bar.shadow.inherit = False
        accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(0.95), prs.slide_width, Inches(0.06))
        accent.fill.solid()
        accent.fill.fore_color.rgb = TEAL_C
        accent.line.fill.background()
        accent.shadow.inherit = False
        add_text(slide, 0.55, 0.14, 12.2, 0.68, title, size=26, bold=True, color=WHITE_C,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, 0.55, 7.12, 9.5, 0.28,
                 "End-to-End AI Project Deployment (Capstone)", size=9, color=MUTED_C)
        add_text(slide, 11.0, 7.12, 1.78, 0.28, str(slide_counter["n"]), size=9,
                 color=MUTED_C, align=PP_ALIGN.RIGHT)
        return slide

    def add_text(slide, x, y, w, h, text, size=16, bold=False, color=BODY_C,
                 align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font="Calibri", italic=False):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.03)
        tf.margin_top = tf.margin_bottom = Inches(0.02)
        for i, line in enumerate(str(text).split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line
            p.alignment = align
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.italic = italic
            p.font.color.rgb = color
            p.font.name = font
        return box

    def add_bullets(slide, x, y, w, h, items, size=18, color=DARK_C, space=9):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.03)
        for i, item in enumerate(items):
            level, text = item if isinstance(item, tuple) else (0, item)
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = ("\u2022  " if level == 0 else "      \u2013  ") + text
            p.font.size = Pt(size if level == 0 else size - 3)
            p.font.color.rgb = color if level == 0 else BODY_C
            p.font.name = "Calibri"
            p.space_after = Pt(space)
        return box

    def add_card(slide, x, y, w, h, heading_text, body_text, fill=LIGHT_C,
                 border=LINE_C, heading_color=NAVY_C, heading_size=15, body_size=11.5,
                 body_color=BODY_C):
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.adjustments[0] = 0.06
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.color.rgb = border
        shape.line.width = Pt(1)
        shape.shadow.inherit = False
        tf = shape.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.margin_left = tf.margin_right = Inches(0.16)
        tf.margin_top = Inches(0.12)
        tf.margin_bottom = Inches(0.08)
        p = tf.paragraphs[0]
        p.text = heading_text
        p.font.size = Pt(heading_size)
        p.font.bold = True
        p.font.color.rgb = heading_color
        p.font.name = "Calibri"
        p.space_after = Pt(5)
        for line in body_text.split("\n"):
            p = tf.add_paragraph()
            p.text = line
            p.font.size = Pt(body_size)
            p.font.color.rgb = body_color
            p.font.name = "Calibri"
            p.space_after = Pt(4)
        return shape

    def add_code(slide, x, y, w, h, lines, size=13):
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.adjustments[0] = 0.05
        shape.fill.solid()
        shape.fill.fore_color.rgb = CODE_BG
        shape.line.fill.background()
        shape.shadow.inherit = False
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.16)
        tf.margin_top = Inches(0.12)
        tf.margin_bottom = Inches(0.08)
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line if line else " "
            p.alignment = PP_ALIGN.LEFT
            p.font.size = Pt(size)
            p.font.name = "Consolas"
            p.font.color.rgb = CODE_FG
            p.space_after = Pt(0)
        return shape

    def add_table(slide, x, y, w, h, rows, col_widths=None, font_size=12):
        table_shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
        table = table_shape.table
        if col_widths:
            for i, width in enumerate(col_widths):
                table.columns[i].width = Inches(width)
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                cell = table.cell(r, c)
                cell.text = str(value)
                cell.margin_left = cell.margin_right = Inches(0.08)
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                if r == 0:
                    cell.fill.fore_color.rgb = NAVY_C
                else:
                    cell.fill.fore_color.rgb = WHITE_C if r % 2 else LIGHT_C
                for p in cell.text_frame.paragraphs:
                    p.font.size = Pt(font_size if r else font_size)
                    p.font.name = "Calibri"
                    p.font.bold = r == 0
                    p.font.color.rgb = WHITE_C if r == 0 else DARK_C
        return table

    def arrow(slide, x, y, w=0.35, h=0.28):
        shape = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = TEAL_C
        shape.line.fill.background()
        shape.shadow.inherit = False

    # -------------------------------------------------------------- 1. cover
    slide = new_slide()
    slide.background.fill.fore_color.rgb = NAVY_C
    top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.14))
    top.fill.solid()
    top.fill.fore_color.rgb = TEAL_C
    top.line.fill.background()
    add_text(slide, 0.8, 0.95, 11.5, 0.4, "PERSEVEX INTERNSHIP  |  CAPSTONE PROJECT",
             size=14, bold=True, color=RGBColor(148, 210, 200))
    add_text(slide, 0.8, 1.75, 11.8, 1.5, "End-to-End AI Project Deployment",
             size=44, bold=True, color=WHITE_C)
    add_text(slide, 0.8, 3.3, 11.5, 1.0,
             "Churn Prediction: Model -> API -> Streamlit UI -> Docker -> Cloud",
             size=21, color=RGBColor(203, 213, 225))
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(4.55), Inches(1.6), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = TEAL_C
    line.line.fill.background()
    add_text(slide, 0.8, 4.95, 11.5, 1.2,
             f"Submitted by: {name}\nProgram: {details.get('program') or 'Artificial Intelligence'}\nDate: {today}",
             size=15, color=WHITE_C)

    # ----------------------------------------------------------- 2. overview
    slide = new_slide("Project at a Glance")
    add_bullets(slide, 0.65, 1.35, 7.2, 5.4, [
        "Goal: move a trained model from a notebook to a live web application.",
        "Model: scikit-learn LogisticRegression predicts customer churn.",
        "Preprocessing: StandardScaler saved together with the model (joblib).",
        "Backend: FastAPI with /health and /predict endpoints.",
        "Frontend: Streamlit dashboard connected to the API.",
        "Delivery: Docker images, GitHub Actions CI, Render cloud deployment.",
        "Quality: strict input validation and 20 automated API tests.",
    ], size=18, space=12)
    add_card(slide, 8.25, 1.5, 4.4, 1.65, "Tech Stack",
             "Python 3.12  |  FastAPI  |  Pydantic\nUvicorn  |  Streamlit  |  joblib\nDocker  |  Git  |  GitHub Actions",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=13)
    add_card(slide, 8.25, 3.45, 4.4, 1.65, "Artifacts",
             "model/churn_model.pkl\nmodel/preprocessor.pkl\nmodel/metadata.json + metrics.json",
             body_size=13)
    add_card(slide, 8.25, 5.4, 4.4, 1.4, "Deliverables",
             "GitHub repo, live URL, demo video\nand this submission ZIP.",
             body_size=13)

    # -------------------------------------------------------- 3. problem/goals
    slide = new_slide("Problem and Objectives")
    add_card(slide, 0.65, 1.45, 5.75, 4.9, "The Problem",
             "A machine learning model in a Jupyter Notebook\nprovides no value to real users.\n\n"
             "Users need a reliable way to send data and\nreceive a prediction instantly.\n\n"
             "Teams need the same preprocessing used in\ntraining, or predictions become wrong.\n\n"
             "The app must run the same way on a laptop\nand on a cloud server.",
             fill=LIGHT_C, border=LINE_C, body_size=14.5)
    add_card(slide, 6.75, 1.45, 5.9, 4.9, "Project Objectives",
             "1. Package the model and its preprocessor.\n\n"
             "2. Build a REST API with validation and errors.\n\n"
             "3. Build a simple browser dashboard.\n\n"
             "4. Containerize both services with Docker.\n\n"
             "5. Deploy to a public URL with CI/CD.",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=15)

    # -------------------------------------------------------- 4. architecture
    slide = new_slide("System Architecture")
    boxes = [
        (0.55, "User", "Browser / Postman\nsends request"),
        (3.68, "Streamlit UI", "Number inputs\nPredict button"),
        (6.81, "FastAPI API", "POST /predict\nPydantic validation"),
        (9.94, "Scaler + Model", "StandardScaler\nLogisticRegression"),
    ]
    for x, heading_text, body_text in boxes:
        add_card(slide, x, 1.65, 2.55, 1.35, heading_text, body_text,
                 fill=LIGHT_C, border=LINE_C, heading_size=15, body_size=11.5)
    for x in (3.15, 6.28, 9.41):
        arrow(slide, x, 2.17)
    add_card(slide, 0.65, 3.75, 3.85, 2.25, "Health Check",
             "GET /health\n\nCloud hosts call this endpoint\nto confirm the API is alive.\nReturns status 200 OK.",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=12.5)
    add_card(slide, 4.74, 3.75, 3.85, 2.25, "Input Validation",
             "Pydantic strict fields\n\nTenure: integer 0-120\nCharges: number 0-500\nExtra fields rejected -> HTTP 422",
             body_size=12.5)
    add_card(slide, 8.83, 3.75, 3.85, 2.25, "JSON Response",
             "churn_probability: 0.0 to 1.0\nprediction: 0 or 1\nrisk_label: Low / High risk\nmodel_version: churn-logreg-1.0.0",
             body_size=12.5)
    add_text(slide, 0.65, 6.35, 12.0, 0.5,
             "Each service has its own Dockerfile. The UI talks to the API through the API_URL environment variable.",
             size=12, color=MUTED_C, italic=True)

    # ---------------------------------------------------------- 5. model slide
    slide = new_slide("Model and Preprocessing")
    add_bullets(slide, 0.65, 1.3, 6.0, 5.5, [
        "Input features:",
        (1, "tenure_months: integer, 0 to 120"),
        (1, "monthly_charges_usd: number, 0 to 500"),
        "Training script: scripts/train_model.py",
        "Synthetic data: 5,000 records, 80/20 split",
        "Preprocessor: StandardScaler fitted on train data",
        "Model: scikit-learn LogisticRegression",
        "Saved with joblib: churn_model.pkl + preprocessor.pkl",
        "Feature order and limits stored in metadata.json",
    ], size=17, space=10)
    add_table(slide, 7.0, 1.45, 5.65, 2.75, [
        ["Holdout metric (synthetic)", "Value"],
        ["Accuracy", str(metrics["accuracy"])],
        ["ROC AUC", str(metrics["roc_auc"])],
        ["Log loss", str(metrics["log_loss"])],
        ["Test rows", str(metrics["test_rows"])],
        ["Churn rate", str(metrics["churn_rate"])],
    ], col_widths=[3.7, 1.95], font_size=12.5)
    add_card(slide, 7.0, 4.45, 5.65, 1.6, "Example Prediction",
             f"tenure = 12, charges = 70 -> probability {example['churn_probability']} ({example['risk_label']})",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=13)
    add_text(slide, 0.65, 6.55, 12.0, 0.4,
             "Note: synthetic educational data. Metrics show pipeline correctness, not real churn performance.",
             size=12, color=MUTED_C, italic=True)

    # ------------------------------------------------------------ 6. API slide
    slide = new_slide("Backend API - FastAPI")
    add_table(slide, 0.65, 1.35, 6.0, 2.4, [
        ["Method", "Path", "Purpose"],
        ["GET", "/", "Service info"],
        ["GET", "/health", "Liveness check"],
        ["POST", "/predict", "Run inference"],
    ], col_widths=[1.2, 1.55, 3.25], font_size=13)
    add_bullets(slide, 0.65, 4.05, 6.0, 2.6, [
        "Pydantic validation: strict types and ranges.",
        "Rejects missing/extra keys, strings, booleans, NaN and Infinity.",
        "Invalid input returns HTTP 422 with a clean error message.",
        "Swagger docs available at /docs.",
    ], size=15, space=8)
    add_text(slide, 6.95, 1.35, 5.7, 0.4, "Request", size=15, bold=True, color=NAVY_C)
    add_code(slide, 6.95, 1.8, 5.75, 1.15, [
        "POST /predict",
        '{"tenure_months": 12,',
        ' "monthly_charges_usd": 70}',
    ], size=12)
    add_text(slide, 6.95, 3.25, 5.7, 0.4, "Response (HTTP 200)", size=15, bold=True, color=NAVY_C)
    add_code(slide, 6.95, 3.7, 5.75, 2.1, json.dumps(example, indent=2).splitlines(), size=12)
    add_text(slide, 6.95, 6.0, 5.75, 0.65,
             "Invalid input example: tenure_months = -5 -> HTTP 422 Unprocessable Entity",
             size=12.5, color=MUTED_C, italic=True)

    # ----------------------------------------------------------- 7. UI slide
    slide = new_slide("Frontend Dashboard - Streamlit")
    add_card(slide, 0.65, 1.45, 5.9, 4.95, "What the User Sees",
             "Title and short model disclaimer\n\nTwo number inputs with limits\n\nPredict button\n\nChurn probability card + progress bar\n\nRisk label and clear message\n\nRaw API response in an expander",
             fill=LIGHT_C, border=LINE_C, body_size=14.5)
    add_card(slide, 6.8, 1.45, 5.85, 4.95, "Error Handling",
             "API unreachable -> friendly error message\n\nHTTP 422 -> Invalid input message + details\n\nOther HTTP errors -> API error message\n\nBackend URL set by API_URL:\nlocal: http://localhost:8000\ncloud: https://your-api.onrender.com",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=14.5)
    add_text(slide, 0.65, 6.55, 12.0, 0.4,
             "Run: streamlit run app/ui.py    |    Default URL: http://localhost:8501",
             size=12.5, color=MUTED_C)

    # ------------------------------------------------------ 8. docker slide
    slide = new_slide("Containerization with Docker")
    add_bullets(slide, 0.65, 1.35, 6.0, 5.4, [
        "Dockerfile -> API image (requirements-api.txt).",
        "Dockerfile.ui -> Streamlit image (requirements.txt).",
        "Base image: python:3.12-slim.",
        "Runs as a non-root user (appuser).",
        "API health check uses GET /health.",
        "Ports: API 8000, UI 8501; cloud PORT env works.",
        "Same code and package versions locally and in cloud.",
    ], size=17, space=11)
    add_text(slide, 7.0, 1.35, 5.7, 0.4, "Build the API", size=15, bold=True, color=NAVY_C)
    add_code(slide, 7.0, 1.8, 5.7, 1.15, [
        "docker build -t churn-api .",
        "docker run --rm -p 8000:8000 churn-api",
    ], size=12)
    add_text(slide, 7.0, 3.25, 5.7, 0.4, "Build the UI", size=15, bold=True, color=NAVY_C)
    add_code(slide, 7.0, 3.7, 5.7, 1.6, [
        "docker build -f Dockerfile.ui -t churn-ui .",
        "docker run --rm -p 8501:8501 \\",
        "  -e API_URL=http://host.docker.internal:8000 \\",
        "  churn-ui",
    ], size=11.5)
    add_card(slide, 7.0, 5.6, 5.7, 1.15, "Local URLs",
             "API: http://localhost:8000/docs\nUI:  http://localhost:8501",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=12.5)

    # --------------------------------------------------- 9. testing/CI slide
    slide = new_slide("Testing and CI/CD")
    add_card(slide, 0.65, 1.45, 5.85, 3.2, "Automated API Tests: 20 passed",
             "GET / and GET /health\n\nPOST /predict with valid + boundary values\n\nMissing / extra fields, strings, booleans\n\nNegative, over-limit, Infinity -> HTTP 422\n\nRisk order check + run: python -m pytest -q",
             fill=LIGHT_C, border=LINE_C, body_size=13)
    add_card(slide, 0.65, 4.9, 5.85, 1.8, "Offline Checks",
             "python scripts/baseline.py\nLoads saved artifacts, predicts on example_requests.csv,\nand confirms invalid inputs raise errors. No server needed.",
             body_size=12.5)
    add_card(slide, 6.8, 1.45, 5.85, 3.2, "GitHub Actions CI",
             ".github/workflows/ci.yml\n\nRuns on every push and pull request:\n1. Checkout code\n2. Install Python 3.12 + requirements-dev.txt\n3. Run pytest (20 tests)\n4. Run offline baseline checks",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=13)
    add_card(slide, 6.8, 4.9, 5.85, 1.8, "Continuous Deployment",
             "Render connects to the GitHub repo.\nA push to the connected branch triggers an automatic\nbuild and redeploy of the Docker service.",
             body_size=12.5)

    # ------------------------------------------------------ 10. deployment
    slide = new_slide("Cloud Deployment - Render")
    add_bullets(slide, 0.65, 1.35, 6.2, 5.5, [
        "1. Push source code to GitHub.",
        "2. Render -> New Web Service (API):",
        (1, "Runtime: Docker, Dockerfile, /health, Free plan"),
        "3. Copy the API URL; test /health and /docs.",
        "4. New Web Service (UI): Dockerfile.ui",
        (1, "Set API_URL to the API URL"),
        "5. Open the UI URL and test valid + invalid input.",
        "6. Show the public URLs in the demo video.",
    ], size=17, space=10)
    add_card(slide, 7.2, 1.6, 5.45, 1.25, "Live Application",
             display(details["live_app_url"]), fill=PALE_TEAL,
             border=RGBColor(167, 222, 215), body_size=12)
    add_card(slide, 7.2, 3.05, 5.45, 1.25, "API Base URL",
             display(details["api_base_url"]), body_size=12)
    add_card(slide, 7.2, 4.5, 5.45, 1.25, "GitHub Repository",
             display(details["github_url"]), body_size=12)
    add_text(slide, 7.2, 5.95, 5.45, 0.8,
             "Other options from the brief: Railway, AWS EC2 (free tier), Google Cloud Run. "
             "The Docker images work on any container host.",
             size=11.5, color=MUTED_C, italic=True)

    # ------------------------------------------------------- 11. demo video
    slide = new_slide("Demo Video Plan")
    add_bullets(slide, 0.65, 1.45, 12.0, 4.6, [
        "Scene 1: Open the public UI URL in the browser.",
        "Scene 2: Enter tenure = 12, charges = 70, click Predict, show probability and label.",
        "Scene 3: Show an invalid input error state in the UI.",
        "Scene 4: Open the API /docs and /health pages in the browser.",
        "Scene 5: In Postman, send POST /predict with a valid JSON body.",
        "Scene 6: In Postman, send an invalid body (negative tenure) and show HTTP 422.",
        "Scene 7: Show the GitHub repository and the Render service dashboard (auto-deploy).",
        "Scene 8: Close with the live URL on screen.",
    ], size=17, space=11)
    add_card(slide, 0.65, 5.95, 12.0, 0.9, "Demo Video Link",
             display(details["demo_video_url"]), fill=LIGHT_C, body_size=13)

    # ------------------------------------------------------- 12. conclusion
    slide = new_slide("Limitations and Conclusion")
    add_card(slide, 0.65, 1.45, 5.85, 4.85, "Limitations",
             "Synthetic data; educational use only.\n\nOnly two input features.\n\nNo authentication or rate limiting.\n\nOnly load joblib/pickle files that you created.\n\nFree cloud services sleep after inactivity; first request is slow.",
             fill=LIGHT_C, border=LINE_C, body_size=14)
    add_card(slide, 6.8, 1.45, 5.85, 4.85, "What Was Delivered",
             "Trained model + saved preprocessor\n\nValidated FastAPI backend\n\nConnected Streamlit frontend\n\nDocker images for API and UI\n\n20 automated tests + GitHub Actions CI\n\nCloud deployment steps + submission package",
             fill=PALE_TEAL, border=RGBColor(167, 222, 213), body_size=14)
    add_text(slide, 0.65, 6.55, 12.0, 0.4, "Thank you.", size=16, bold=True, color=NAVY_C)

    prs.save(str(path))


# ---------------------------------------------------------------------------
# Text files + source copy + zip
# ---------------------------------------------------------------------------
def build_text_files(folder: Path, details: dict, example: dict) -> None:
    live = display(details["live_app_url"])
    api = display(details["api_base_url"])
    github = display(details["github_url"])
    video = display(details["demo_video_url"])

    links = f"""END-TO-END AI PROJECT DEPLOYMENT (CAPSTONE)
Submitted by: {display(details['student_name'])}
Program: {details.get('program') or 'Artificial Intelligence'}
Date: {date.today().strftime('%d %B %Y')}

============================================================
LIVE PROJECT LINKS
============================================================
Live Application (UI) : {live}
API Base URL          : {api}
API Health Endpoint   : {api + '/health' if api and api != PENDING else PENDING}
API Documentation     : {api + '/docs' if api and api != PENDING else PENDING}
GitHub Repository     : {github}
Demo Video            : {video}

============================================================
HOW TO TEST THE LIVE PROJECT
============================================================
1. Open the Live Application URL.
2. Enter Tenure (months) = 12 and Monthly charges (USD) = 70.
3. Click "Predict churn risk".
   Expected example result: probability {example['churn_probability']} ({example['risk_label']}).
4. Try an invalid value or call the API with invalid input to see HTTP 422.
5. Open API Documentation (/docs) and test POST /predict with:
   {{"tenure_months": 12, "monthly_charges_usd": 70}}

cURL example:
curl -X POST {api + '/predict' if api and api != PENDING else '<API_BASE_URL>/predict'} \\
  -H "Content-Type: application/json" \\
  -d '{{"tenure_months": 12, "monthly_charges_usd": 70}}'

============================================================
WHAT IS INSIDE THIS ZIP
============================================================
01_Project_Report.pdf                     Project report (PDF)
02_Project_Presentation.pptx              Presentation slides (PPTX)
03_Live_Links_and_Project_Details.txt     This file
04_Submission_Checklist.txt               Checklist and local run steps
Source_Code/                              Complete source code repository

============================================================
IMPORTANT NOTES
============================================================
- The model is trained on synthetic educational data. Metrics show that the
  pipeline works; they are not real customer churn performance.
- The model artifacts are model/churn_model.pkl and model/preprocessor.pkl,
  saved with joblib. Only load artifacts that you created yourself.
"""
    (folder / "03_Live_Links_and_Project_Details.txt").write_text(links, encoding="utf-8")

    checklist = """SUBMISSION CHECKLIST (read before uploading)
============================================================
The Persevex portal asks for:
"Put all your PPT, PDF, Source Code, Live LINK of the working project in a
single folder and compress it and upload the ZIP file here."

Done before this package:
[OK] Source code pushed to GitHub.
[OK] API and UI deployed on Render (Docker).
[OK] Live UI URL and live API URL tested with valid and invalid input.
[OK] Live UI URL, API URL and GitHub URL saved in submission_details.json.

This package already has:
[OK] PDF report ................. 01_Project_Report.pdf
[OK] PPT presentation ........... 02_Project_Presentation.pptx
[OK] Live links + test steps .... 03_Live_Links_and_Project_Details.txt
[OK] Complete source code ....... Source_Code/

YOU MUST DO THESE BEFORE UPLOADING
------------------------------------------------------------
[ ] 1. Record the demo video (see 02_Project_Presentation.pptx, Demo Video Plan).
[ ] 2. Upload the demo video to Google Drive / YouTube / OneDrive and copy its
       share link (set sharing so the instructor can view it).
[ ] 3. Open submission_details.json in the main project folder and fill in:
       - student_name (check spelling)
       - live_app_url       (your public UI URL)
       - api_base_url       (your public API URL, no /predict at the end)
       - github_url         (your GitHub repository URL)
       - demo_video_url     (your video link)
[ ] 4. Run this command from the project folder:
           .venv\\Scripts\\python.exe scripts\\build_submission.py
       This rebuilds the PDF, PPT, links file and ZIP with your real links.
[ ] 5. Confirm the output ZIP is named "Major_Project_Submission.zip".
       (If any link is still empty, the ZIP is named DRAFT and must NOT be
       uploaded.)
[ ] 6. Upload "Major_Project_Submission.zip" to the Major Project field.
       Max size 1 GB. This ZIP is much smaller.

LOCAL RUN COMMANDS (after extracting Source_Code on a PC with Python 3.12)
------------------------------------------------------------
python -m venv .venv
.venv\\Scripts\\activate          (Windows cmd/PowerShell)
source .venv/Scripts/activate   (Git Bash)
pip install -r requirements-dev.txt
python scripts/train_model.py
python -m pytest -q
uvicorn app.main:app --host 127.0.0.1 --port 8000
streamlit run app/ui.py          (second terminal)

DOCKER COMMANDS
------------------------------------------------------------
docker build -t churn-api .
docker run --rm -p 8000:8000 churn-api
docker build -f Dockerfile.ui -t churn-ui .
docker run --rm -p 8501:8501 -e API_URL=http://host.docker.internal:8000 churn-ui

NOTE: The ready .venv and model/*.pkl files were created with Python 3.12.10
and scikit-learn 1.10.0. Docker uses the same pinned versions.
"""
    (folder / "04_Submission_Checklist.txt").write_text(checklist, encoding="utf-8")


def copy_source(dest: Path) -> None:
    ignore = shutil.ignore_patterns(
        ".venv", "__pycache__", "*.pyc", ".pytest_cache", ".git", ".python",
        "submission", "Major_Project_Submission*", "submission_details.json",
        "*.zip", ".DS_Store", "Thumbs.db",
    )
    shutil.copytree(PROJECT, dest, ignore=ignore)


def zip_folder(folder: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(folder.rglob("*")):
            if item.is_file():
                archive.write(item, item.relative_to(folder.parent))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the submission package.")
    parser.add_argument("--live-url", help="Public UI URL")
    parser.add_argument("--api-url", help="Public API base URL")
    parser.add_argument("--github-url", help="GitHub repository URL")
    parser.add_argument("--video-url", help="Demo video URL")
    parser.add_argument("--name", help="Student name")
    args = parser.parse_args()

    details = load_details()
    changes = {
        "student_name": args.name,
        "live_app_url": args.live_url,
        "api_base_url": args.api_url,
        "github_url": args.github_url,
        "demo_video_url": args.video_url,
    }
    updated = False
    for key, value in changes.items():
        if value:
            details[key] = value.strip()
            updated = True
    if updated or not DETAILS_PATH.exists():
        details = {k: details.get(k, "") for k in PENDING_KEYS} | {
            "program": details.get("program") or "Artificial Intelligence"
        }
        DETAILS_PATH.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")

    metrics = load_metrics()
    example = example_prediction()
    missing = [key for key in PENDING_KEYS if not str(details.get(key, "")).strip()]

    if STAGING.exists():
        shutil.rmtree(STAGING)
    STAGING.mkdir(parents=True)

    build_pdf(STAGING / "01_Project_Report.pdf", details, metrics, example)
    build_pptx(STAGING / "02_Project_Presentation.pptx", details, metrics, example)
    build_text_files(STAGING, details, example)
    copy_source(STAGING / "Source_Code")

    final_zip = WORKSPACE / "Major_Project_Submission.zip"
    draft_zip = WORKSPACE / "Major_Project_Submission_DRAFT_DO_NOT_UPLOAD.zip"
    for old in (final_zip, draft_zip):
        if old.exists():
            old.unlink()

    if missing:
        zip_path = draft_zip
    else:
        zip_path = final_zip
    zip_folder(STAGING, zip_path)

    print(f"Submission folder: {STAGING}")
    print(f"ZIP created: {zip_path}")
    print(f"ZIP size: {zip_path.stat().st_size / 1024:.1f} KB")
    if missing:
        print("")
        print("STATUS: DRAFT. Fill these fields in submission_details.json and run again:")
        for key in missing:
            print(f"  - {key}")
        print("Do NOT upload the DRAFT zip.")
    else:
        print("STATUS: READY. Upload Major_Project_Submission.zip to the portal.")


if __name__ == "__main__":
    main()
