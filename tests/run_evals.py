"""
Evalora Evaluation & Latency Benchmark Runner
Measures:
  - Extract latency (cold vs. checksum-cached)
  - Evaluate latency: P50, P55, P95, Mean
  - Grading Accuracy vs. Gold Marks (Exact Match %, Within +-0.5 %, MAE)
  - Guardrail & Schema Compliance %

Usage:
  python tests/run_evals.py --qp path/to/qp.pdf --as path/to/answer_sheet.pdf [--gold tests/gold.json] [--runs 3]
"""
import argparse
import json
import math
import os
import statistics
import time
import urllib.request
import uuid


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def post_json(url: str, payload: dict, timeout: int = 180) -> tuple[dict, float]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body, time.perf_counter() - t0


def upload_pdfs(base_url: str, qp_path: str, as_path: str) -> tuple[str, float]:
    boundary = f"----EvaloraBoundary{uuid.uuid4().hex}"
    parts = []
    for field, fpath in [("question_paper", qp_path), ("answer_sheet", as_path)]:
        with open(fpath, "rb") as f:
            file_bytes = f.read()
        header = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{os.path.basename(fpath)}"\r\n'
            f"Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8")
        parts.append(header + file_bytes + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/api/upload/",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["session_id"], time.perf_counter() - t0


def compute_accuracy(results: list[dict], gold_marks: dict[str, float]) -> dict:
    if not gold_marks:
        return {}
    errors, exact, within_half = [], 0, 0
    for r in results:
        qid = str(r.get("question_id"))
        if qid not in gold_marks:
            continue
        pred = float(r.get("marks_awarded", 0))
        gold = float(gold_marks[qid])
        err = abs(pred - gold)
        errors.append(err)
        if err == 0:
            exact += 1
        if err <= 0.5:
            within_half += 1
    n = len(errors)
    if n == 0:
        return {}
    return {
        "evaluated_against_gold": n,
        "exact_match_pct": round((exact / n) * 100, 1),
        "within_half_mark_pct": round((within_half / n) * 100, 1),
        "mae_marks": round(sum(errors) / n, 3),
    }


def check_guardrails_compliance(results: list[dict]) -> dict:
    total = len(results)
    if total == 0:
        return {"total": 0, "valid_pct": 0.0}
    valid = sum(
        1 for r in results
        if 0 <= float(r.get("marks_awarded", -1)) <= float(r.get("total_marks", 0))
        and bool(r.get("feedback"))
    )
    located = sum(1 for r in results if len(r.get("answer_locations", [])) > 0)
    return {
        "total_questions": total,
        "schema_and_bounds_valid_pct": round((valid / total) * 100, 1),
        "answer_located_pct": round((located / total) * 100, 1),
    }


def _find_latest_session_pdfs() -> tuple[str | None, str | None]:
    """Auto-discover the most recent session in uploads/ with both PDFs."""
    uploads_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads"))
    if not os.path.isdir(uploads_dir):
        return None, None
    candidates = []
    for name in os.listdir(uploads_dir):
        sdir = os.path.join(uploads_dir, name)
        qp = os.path.join(sdir, "question_paper.pdf")
        ans = os.path.join(sdir, "answer_sheet.pdf")
        if os.path.isfile(qp) and os.path.isfile(ans):
            candidates.append((os.path.getmtime(ans), qp, ans))
    if not candidates:
        return None, None
    candidates.sort(reverse=True)
    return candidates[0][1], candidates[0][2]


def main():
    parser = argparse.ArgumentParser(description="Run Evalora latency & accuracy evals.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--qp", help="Path to Question Paper PDF (defaults to latest in uploads/)")
    parser.add_argument("--as", dest="ans", help="Path to Answer Sheet PDF (defaults to latest in uploads/)")
    parser.add_argument("--gold", help="Optional JSON file mapping question_id -> gold_marks")
    parser.add_argument("--runs", type=int, default=3, help="Number of runs for P50/P55/P95")
    args = parser.parse_args()

    if not args.qp or not args.ans:
        auto_qp, auto_ans = _find_latest_session_pdfs()
        args.qp = args.qp or auto_qp
        args.ans = args.ans or auto_ans
        if not args.qp or not args.ans:
            parser.error("No PDFs found in uploads/. Pass --qp and --as explicitly.")
        print(f"Auto-selected latest PDFs:\n  QP: {args.qp}\n  AS: {args.ans}")

    gold_marks = {}
    if args.gold and os.path.exists(args.gold):
        with open(args.gold, "r", encoding="utf-8") as f:
            gold_marks = {str(k): float(v) for k, v in json.load(f).items()}

    extract_times, eval_times, total_times = [], [], []
    last_results = []
    cached_flags = []

    for i in range(args.runs):
        print(f"Run {i + 1}/{args.runs}...")
        session_id, up_s = upload_pdfs(args.base_url, args.qp, args.ans)
        ext_res, ext_s = post_json(f"{args.base_url}/api/extract/questions", {"session_id": session_id})
        ev_res, ev_s = post_json(
            f"{args.base_url}/api/evaluate",
            {"session_id": session_id, "questions": ext_res["questions"]},
        )
        extract_times.append(ext_s)
        eval_times.append(ev_s)
        total_times.append(up_s + ext_s + ev_s)
        cached_flags.append(bool(ext_res.get("cached", False)))
        last_results = ev_res.get("results", [])

    eval_sorted = sorted(eval_times)
    total_sorted = sorted(total_times)
    report = {
        "runs": args.runs,
        "extract_latency_s": {
            "first_run": round(extract_times[0], 3),
            "cached_avg": round(statistics.mean(extract_times[1:]), 3) if len(extract_times) > 1 else None,
            "cached_flags": cached_flags,
        },
        "evaluate_latency_s": {
            "p50": round(percentile(eval_sorted, 50), 3),
            "p55": round(percentile(eval_sorted, 55), 3),
            "p95": round(percentile(eval_sorted, 95), 3),
            "mean": round(statistics.mean(eval_sorted), 3),
        },
        "end_to_end_latency_s": {
            "p50": round(percentile(total_sorted, 50), 3),
            "p55": round(percentile(total_sorted, 55), 3),
            "p95": round(percentile(total_sorted, 95), 3),
        },
        "guardrails": check_guardrails_compliance(last_results),
        "accuracy": compute_accuracy(last_results, gold_marks),
    }

    out_path = os.path.join(os.path.dirname(__file__), "eval_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n=== EVALORA BENCHMARK REPORT ===")
    print(json.dumps(report, indent=2))
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
