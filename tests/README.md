# Evalora Tests & Evals

## 1. Guardrails & Backend Function Unit Tests (Offline, 0 API Cost)
```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

## 2. Live Latency (P50 / P55 / P95) & Accuracy Benchmark
Start the backend (`uvicorn main:app --port 8000`), then run:
```powershell
python tests/run_evals.py --qp uploads/<session_id>/question_paper.pdf --as uploads/<session_id>/answer_sheet.pdf --runs 3
```

Optional: pass `--gold tests/gold_sample.json` (e.g. `{"1": 1, "4": 3.5, "9": 3}`) to compute **Exact Match %**, **Within ±0.5 Mark Agreement %**, and **MAE**.
