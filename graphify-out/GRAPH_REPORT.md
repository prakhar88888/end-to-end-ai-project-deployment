# Graph Report - end-to-end-ai-project-deployment  (2026-12-21)

## Corpus Check
- 14 files · ~8,069 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 7 file(s) not represented in the graph (top: (none) 3, .pkl 2, .ui 1)

## Summary
- 141 nodes · 208 edges · 12 communities (6 shown, 6 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 4 edges (avg confidence: 0.84)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- build_submission.py
- inference.py
- main.py
- End-to-End AI Project Deployment (Capstone)
- steps
- train_model.py
- test_api.py
- build_pdf
- validation_error_handler
- Data dictionary

## God Nodes (most connected - your core abstractions)
1. `build_pdf()` - 13 edges
2. `build_pptx()` - 12 edges
3. `main()` - 12 edges
4. `predict()` - 10 edges
5. `InvalidInputError` - 8 edges
6. `clean()` - 8 edges
7. `steps` - 5 edges
8. `_load_artifacts()` - 5 edges
9. `validation_error_handler()` - 5 edges
10. `prediction()` - 5 edges

## Surprising Connections (you probably didn't know these)
- `main()` --uses--> `InvalidInputError`  [INFERRED]
  scripts/baseline.py → app/inference.py
- `example_prediction()` --calls--> `predict()`  [EXTRACTED]
  scripts/build_submission.py → app/inference.py
- `prediction()` --uses--> `InvalidInputError`  [INFERRED]
  app/main.py → app/inference.py
- `main()` --calls--> `predict()`  [EXTRACTED]
  scripts/baseline.py → app/inference.py
- `health()` --calls--> `model_metadata()`  [EXTRACTED]
  app/main.py → app/inference.py

## Import Cycles
- None detected.

## Communities (12 total, 6 thin omitted)

### Community 0 - "build_submission.py"
Cohesion: 0.17
Nodes (11): build_pptx(), add_text(), new_slide(), build_text_files(), copy_source(), display(), example_prediction(), load_details() (+3 more)

### Community 1 - "inference.py"
Cohesion: 0.17
Nodes (7): _check_number(), InvalidInputError, _load_artifacts(), model_metadata(), predict(), load_requests(), main()

### Community 2 - "main.py"
Cohesion: 0.17
Nodes (6): health(), prediction(), root(), HealthResponse, PredictRequest, PredictResponse

### Community 3 - "End-to-End AI Project Deployment (Capstone)"
Cohesion: 0.12
Nodes (16): 1. Create the environment and install dependencies, 2. Train and save the model (only if artifacts are missing or changed), 3. Run offline checks (optional), 4. Start the API, 5. Start the Streamlit UI (second terminal), CI, Deliverables and what remains for you, Deploy to Render (recommended, free plan) (+8 more)

### Community 4 - "steps"
Cohesion: 0.12
Nodes (15): jobs, test, name, on, pull_request, push, branches, name (+7 more)

### Community 7 - "build_pdf"
Cohesion: 0.42
Nodes (9): build_pdf(), bullets(), clean(), code_block(), footer(), header(), heading(), para() (+1 more)

## Knowledge Gaps
- **6 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `predict()` connect `inference.py` to `build_submission.py`, `main.py`?**
  _High betweenness centrality (0.152) - this node is a cross-community bridge._
- **Should `End-to-End AI Project Deployment (Capstone)` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `build_pdf()` connect `build_pdf` to `build_submission.py`?**
  _High betweenness centrality (0.090) - this node is a cross-community bridge._
- **Should `steps` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._