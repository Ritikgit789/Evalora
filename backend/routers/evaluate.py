from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import asyncio
import os
import pymupdf  # PyMuPDF
from backend.pdf.answer_locator import answer_locator
from backend.services.gemini_service import gemini_service
from backend.services.ocr_service import ocr_service

router = APIRouter()

class EvaluateRequest(BaseModel):
    session_id: str
    questions: List[Dict[str, Any]]

UPLOAD_DIR = "uploads"
BATCH_SIZE = 10
MAX_CONCURRENCY = 3


def _pad_bbox(loc: dict) -> dict:
    bbox = loc["bbox"]
    w, h = loc["img_width"], loc["img_height"]
    return {
        "page": loc["page"],
        "bbox": {
            "x0": max(0, bbox["x0"] - 8),
            "y0": max(0, bbox["y0"] - 6),
            "x1": min(w, bbox["x1"] + 8),
            "y1": min(h, bbox["y1"] + 6),
        },
        "img_width": w,
        "img_height": h,
    }


@router.post("")
@router.post("/")
async def evaluate_answers(request: EvaluateRequest):
    print(f"\n--- Evaluate API Called for session: {request.session_id} ({len(request.questions)} questions) ---")
    session_dir = os.path.join(UPLOAD_DIR, request.session_id)
    as_path = os.path.join(session_dir, "answer_sheet.pdf")

    if not os.path.exists(as_path):
        raise HTTPException(status_code=404, detail="Answer sheet not found.")

    doc = pymupdf.open(as_path)
    sem = asyncio.Semaphore(MAX_CONCURRENCY)
    norm_to_qid = {gemini_service._normalize_qid(str(q.get("id"))): str(q.get("id")) for q in request.questions}

    # 1. Render PDF pages & run local OCR first (0 Gemini calls)
    page_dims: Dict[int, Dict[str, int]] = {}
    page_img_paths: Dict[int, str] = {}
    ocr_mapped_pages: Dict[int, Dict[str, dict]] = {}
    ongoing_q_id = None

    for page_num in range(len(doc)):
        pix = doc[page_num].get_pixmap()
        img_path = os.path.join(session_dir, f"page_{page_num}.png")
        pix.save(img_path)
        page_dims[page_num] = {"width": pix.width, "height": pix.height}
        page_img_paths[page_num] = img_path

        ocr_data = ocr_service.extract_data_with_boxes(img_path)
        mapped_on_page, ongoing_q_id = answer_locator.locate_answers(ocr_data, request.questions, ongoing_q_id)
        if mapped_on_page:
            ocr_mapped_pages[page_num] = mapped_on_page

    # 2. Scan pages where OCR found nothing using bounded parallel Gemini Vision
    pages_to_scan = [p for p in range(len(doc)) if p not in ocr_mapped_pages]
    scanned_blocks_by_page: Dict[int, list] = {}

    async def _scan_one(p: int):
        async with sem:
            blocks = await asyncio.to_thread(gemini_service.scan_page_answers, page_img_paths[p])
            if not blocks:  # single retry for transient empty response
                blocks = await asyncio.to_thread(gemini_service.scan_page_answers, page_img_paths[p])
            return p, blocks

    if pages_to_scan:
        print(f"Scanning {len(pages_to_scan)}/{len(doc)} pages with Gemini Vision (max {MAX_CONCURRENCY} concurrent)...")
        for p, blocks in await asyncio.gather(*[_scan_one(p) for p in pages_to_scan]):
            scanned_blocks_by_page[p] = blocks
            print(f"Page {p + 1} scanned: {[b['id'] for b in blocks]}")

    # 3. Deterministic Python stitching across all pages (handles 20-30+ pages & multi-page continuations)
    mapped_answers_all_pages: Dict[str, List[Dict[str, Any]]] = {}
    last_q_id = None

    for page_num in range(len(doc)):
        w, h = page_dims[page_num]["width"], page_dims[page_num]["height"]
        img_path = page_img_paths[page_num]

        if page_num in ocr_mapped_pages:
            ordered = sorted(ocr_mapped_pages[page_num].items(), key=lambda kv: kv[1]["y0"])
            for q_id, bbox in ordered:
                mapped_answers_all_pages.setdefault(q_id, []).append({
                    "page": page_num + 1, "bbox": bbox, "img_width": w, "img_height": h, "img_path": img_path
                })
                last_q_id = q_id
            continue

        for block in scanned_blocks_by_page.get(page_num, []):
            raw_id = block["id"]
            if raw_id == "continuation":
                q_id = last_q_id
            else:
                q_id = norm_to_qid.get(raw_id)
                if q_id:
                    last_q_id = q_id
            if not q_id:
                continue
            mapped_answers_all_pages.setdefault(q_id, []).append({
                "page": page_num + 1, "bbox": block["bbox"], "img_width": w, "img_height": h, "img_path": img_path
            })

    # 4. Grade located questions in bounded parallel batches
    unlocated_q_ids = [str(q.get("id")) for q in request.questions if not mapped_answers_all_pages.get(str(q.get("id")))]
    if unlocated_q_ids:
        print(f"Unlocated / blank questions (0 marks): {unlocated_q_ids}")

    gradable_questions = [q for q in request.questions if mapped_answers_all_pages.get(str(q.get("id")))]
    print(f"Grading {len(gradable_questions)}/{len(request.questions)} located questions in parallel batches of {BATCH_SIZE}...")

    batch_jobs = []
    for i in range(0, len(gradable_questions), BATCH_SIZE):
        batch = gradable_questions[i:i + BATCH_SIZE]
        unique_pages: Dict[int, str] = {}
        batch_specs = []
        for q in batch:
            q_id = str(q.get("id"))
            locs = sorted(mapped_answers_all_pages[q_id], key=lambda l: l["page"])
            for loc in locs:
                unique_pages[loc["page"]] = loc["img_path"]
            batch_specs.append({
                "id": q_id,
                "text": q.get("text", ""),
                "max_marks": int(q.get("marks", 2)),
                "answer_key": q.get("answer_key", ""),
                "pages": [loc["page"] for loc in locs],
            })
        batch_jobs.append((batch_specs, sorted(unique_pages.items(), key=lambda item: item[0])))

    async def _grade_batch(specs, imgs):
        async with sem:
            return await asyncio.to_thread(gemini_service.evaluate_answers_batch, specs, imgs)

    eval_by_qid: Dict[str, Dict[str, Any]] = {}
    if batch_jobs:
        for batch_res in await asyncio.gather(*[_grade_batch(s, imgs) for s, imgs in batch_jobs]):
            eval_by_qid.update(batch_res)

    for q in gradable_questions:
        q_id = str(q.get("id"))
        if q_id not in eval_by_qid:
            locs = sorted(mapped_answers_all_pages[q_id], key=lambda l: l["page"])
            async with sem:
                eval_by_qid[q_id] = await asyncio.to_thread(
                    gemini_service.evaluate_answer,
                    q.get("text", ""),
                    [l["img_path"] for l in locs],
                    int(q.get("marks", 2)),
                    q.get("answer_key", ""),
                )

    # 5. Assemble final response
    results = []
    for q in request.questions:
        q_id = str(q.get("id"))
        max_marks = int(q.get("marks", 2))
        locations = sorted(mapped_answers_all_pages.get(q_id, []), key=lambda l: l["page"])

        if not locations:
            results.append({
                "question_id": q_id,
                "marks_awarded": 0,
                "total_marks": max_marks,
                "evaluation": "Incorrect",
                "student_answer": "",
                "feedback": "Answer could not be located in the provided answer sheet.",
                "insight": "Student left this question blank or it was not scannable.",
                "answer_locations": [],
            })
            continue

        eval_result = eval_by_qid.get(q_id, {})
        results.append({
            "question_id": q_id,
            "marks_awarded": eval_result.get("marks_awarded", 0),
            "total_marks": max_marks,
            "evaluation": eval_result.get("evaluation", "Unknown"),
            "student_answer": eval_result.get("student_answer", ""),
            "rubric_breakdown": eval_result.get("rubric_breakdown", []),
            "feedback": eval_result.get("feedback", "Evaluation failed."),
            "insight": eval_result.get("insight", ""),
            "confidence_score": eval_result.get("confidence_score", 100),
            "requires_review": eval_result.get("requires_review", False),
            "answer_locations": [_pad_bbox(loc) for loc in locations],
        })

    return {
        "message": "Answers evaluated successfully",
        "answer_sheet_pages": len(doc),
        "results": results,
    }
