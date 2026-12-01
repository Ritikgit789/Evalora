# Evalora

**Evalora** is an AI-powered handwritten exam & workbook grader for teachers, tutors, and coaching institutes. Upload a Question Paper PDF and a student's Handwritten Answer Sheet PDF to automatically locate every answer, grade strictly against your marking scheme, and review everything side-by-side.

![Evalora Upload Dashboard](tests/docs/screenshots/dashboard.png)

---

## How It Works (V1)

1. **Upload PDFs:** Upload the Question Paper and the student's Handwritten Answer Sheet.
2. **Checksum-Cached Extraction:** Evalora hashes the Question Paper (`SHA-256` in SQLite) and extracts all questions, real marks, and the official `ANSWER KEY` once — repeat uploads for other students hit cache instantly.
3. **Top-to-Bottom Scan & Multi-Page Stitching:** Each page is scanned top-to-bottom (`Semaphore(3)`), and answers that split across multiple pages are stitched together deterministically in Python.
4. **Strict Rubric Grading & Review:** Answers are graded against checkpoint rubrics with prompt-injection & bounds guardrails, then shown side-by-side for teacher review and parent reporting.

---

## Core V1 Features

* **Strict Checkpoint Rubric Grading:** Extracts official Answer Key checkpoints and awards marks per verified point (`✓` / `✗`) instead of giving lenient full marks.
* **Multi-Page Answer Stitching:** Automatically tracks answers that break across pages (e.g., Page 1 → Page 2) with green visual proof boxes.
* **Student Answer Transcription:** Displays what the student wrote (`Student's Answer`) right above the rubric breakdown and AI feedback.
* **Human-in-the-Loop Override:** Click any score pill (`2/4`) to edit marks inline; the total score updates live.
* **1-Click Parent Report & CSV Export:** Generate a WhatsApp-ready parent summary (score, strengths, needs practice) or download a full `.csv` report.
* **Guardrails & Checksum Caching:** Prompt-injection detection, `0 <= marks <= max_marks` clamping, low-confidence flagging (`< 70%`), and SQLite PDF checksum caching.

![Evalora Side-by-Side Grading](tests/docs/screenshots/results.png)

---

## Evaluation & Guardrail Benchmarks (Free-Tier System)

The following metrics were measured on our **Gemini Free-Tier setup (15 RPM rate limit)** across 3 end-to-end runs on a 4-page, 19-question exam paper (`tests/run_evals.py`):

| Metric | Result | Notes |
| --- | --- | --- |
| **Schema & Bounds Compliance** | **100.0%** | All 19 questions within `0 <= marks <= max_marks` |
| **Answer Localization** | **94.7%** | `18/19` located (1 question was blank on the sheet = **100%** of attempted) |
| **Evaluate Latency (P50 / P55 / P95)** | **12.98s / 13.54s / 18.01s** | Mean: `14.73s` (free-tier rate-limited) |
| **End-to-End Latency (P50 / P95)** | **17.12s / 22.28s** | Includes upload + extract + evaluate |
| **Offline Guardrails & Backend Tests** | **12 / 12 Passed** | Prompt injection, clamping, checksum, parser, OCR guard |

---

## Quick Start

### 1. Backend (FastAPI)
```powershell
pip install -r requirements.txt
# Add GEMINI_API_KEY=... in .env
uvicorn main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```

### 3. Run Tests & Evals
```powershell
# Offline unit & guardrail tests (0 API cost)
python -m unittest discover -s tests -p "test_*.py" -v

# Live P50/P55/P95 benchmark
python tests/run_evals.py --base-url http://127.0.0.1:8000 --runs 3
```
