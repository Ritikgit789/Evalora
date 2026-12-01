from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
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
BATCH_SIZE = 5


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

    mapped_answers_all_pages: Dict[str, List[Dict[str, Any]]] = {}
    page_dims: Dict[int, Dict[str, int]] = {}
    page_img_paths: Dict[int, str] = {}
    page_ocr_data: Dict[int, dict] = {}

    # 1. Convert PDF pages to images and run local OCR + rule-based mapping (0 Gemini calls)
    doc = pymupdf.open(as_path)
    ongoing_q_id = None
    for page_num in range(len(doc)):
        pix = doc[page_num].get_pixmap()
        img_path = os.path.join(session_dir, f"page_{page_num}.png")
        pix.save(img_path)
        page_dims[page_num] = {"width": pix.width, "height": pix.height}
        page_img_paths[page_num] = img_path

        ocr_data = ocr_service.extract_data_with_boxes(img_path)
        page_ocr_data[page_num] = ocr_data
        mapped_on_page, ongoing_q_id = answer_locator.locate_answers(ocr_data, request.questions, ongoing_q_id)
        print(f"Page {page_num + 1}/{len(doc)} OCR mapped: {list(mapped_on_page.keys())} | ongoing: {ongoing_q_id}")
        for q_id, bbox in mapped_on_page.items():
            mapped_answers_all_pages.setdefault(q_id, []).append({
                "page": page_num + 1,
                "bbox": bbox,
                "img_width": pix.width,
                "img_height": pix.height,
                "img_path": img_path,
            })

    # 2. Page-level fallback discovery for questions missed by OCR (AT MOST 1 Gemini call per page)
    missing_q_ids = [str(q.get("id")) for q in request.questions if str(q.get("id")) not in mapped_answers_all_pages]
    if missing_q_ids:
        print(f"Running page-level Gemini fallback for missing IDs: {missing_q_ids}")
        for page_num in range(len(doc)):
            still_missing = [qid for qid in missing_q_ids if qid not in mapped_answers_all_pages]
            if not still_missing:
                break
            found_on_page = gemini_service.find_answers_on_page(page_img_paths[page_num], still_missing)
            print(f"Page {page_num + 1} Gemini fallback found: {list(found_on_page.keys())}")
            for q_id, bbox in found_on_page.items():
                mapped_answers_all_pages.setdefault(q_id, []).append({
                    "page": page_num + 1,
                    "bbox": bbox,
                    "img_width": page_dims[page_num]["width"],
                    "img_height": page_dims[page_num]["height"],
                    "img_path": page_img_paths[page_num],
                })

    # 3. Multi-page continuation check (runs AFTER both OCR and Gemini fallback so no question is skipped)
    for q in request.questions:
        q_id = str(q.get("id"))
        locs = mapped_answers_all_pages.get(q_id, [])
        if not locs:
            continue
        existing_pages = {loc["page"] for loc in locs}
        max_loc = max(locs, key=lambda l: l["page"])
        last_page = max_loc["page"]  # 1-indexed
        if last_page >= len(doc) or (last_page + 1) in existing_pages:
            continue
        if max_loc["bbox"]["y1"] <= 0.45 * max_loc["img_height"]:
            continue

        next_idx = last_page  # 0-indexed for page (last_page + 1)
        next_h = page_dims[next_idx]["height"]
        next_w = page_dims[next_idx]["width"]

        # Find top-most y0 of any other question already mapped on next_idx
        other_y0s = [
            loc["bbox"]["y0"]
            for other_id, other_locs in mapped_answers_all_pages.items()
            if other_id != q_id
            for loc in other_locs
            if loc["page"] == next_idx + 1
        ]
        limit_y = min(other_y0s) - 5 if other_y0s else next_h

        # Try local OCR words above limit_y first (0 Gemini calls)
        cont_bbox = None
        ocr = page_ocr_data.get(next_idx, {})
        if ocr and "text" in ocr:
            xs0, ys0, xs1, ys1 = [], [], [], []
            for idx_w, txt in enumerate(ocr["text"]):
                if not str(txt).strip() or int(ocr["conf"][idx_w]) <= 20:
                    continue
                wy0 = ocr["top"][idx_w]
                wy1 = wy0 + ocr["height"][idx_w]
                if wy1 < limit_y:
                    xs0.append(ocr["left"][idx_w])
                    ys0.append(wy0)
                    xs1.append(ocr["left"][idx_w] + ocr["width"][idx_w])
                    ys1.append(wy1)
            if len(xs0) >= 2:
                cont_bbox = {"x0": min(xs0), "y0": min(ys0), "x1": max(xs1), "y1": max(ys1)}
                print(f"Continuation Q{q_id} -> Page {next_idx + 1} captured via OCR geometry")

        if not cont_bbox:
            cont_bbox = gemini_service.find_continuation_box(
                page_img_paths[next_idx], q_id, max_y_ratio=(limit_y / next_h)
            )
            if cont_bbox:
                print(f"Continuation Q{q_id} -> Page {next_idx + 1} captured via Gemini")

        if cont_bbox:
            mapped_answers_all_pages[q_id].append({
                "page": next_idx + 1,
                "bbox": cont_bbox,
                "img_width": next_w,
                "img_height": next_h,
                "img_path": page_img_paths[next_idx],
            })

    # 3. Grade located questions in batches to minimize Gemini API calls & cost
    unlocated_q_ids = [str(q.get("id")) for q in request.questions if not mapped_answers_all_pages.get(str(q.get("id")))]
    if unlocated_q_ids:
        print(f"Unlocated / blank questions (0 marks): {unlocated_q_ids}")
    eval_by_qid: Dict[str, Dict[str, Any]] = {}
    gradable_questions = [q for q in request.questions if mapped_answers_all_pages.get(str(q.get("id")))]
    print(f"Grading {len(gradable_questions)}/{len(request.questions)} located questions in batches of {BATCH_SIZE}...")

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
                "pages": [loc["page"] for loc in locs],
            })

        ordered_images = sorted(unique_pages.items(), key=lambda item: item[0])
        batch_results = gemini_service.evaluate_answers_batch(batch_specs, ordered_images)
        eval_by_qid.update(batch_results)

        # Fallback per-question only if any item in the batch failed to return
        for q in batch:
            q_id = str(q.get("id"))
            if q_id not in eval_by_qid:
                locs = sorted(mapped_answers_all_pages[q_id], key=lambda l: l["page"])
                img_paths = [loc["img_path"] for loc in locs]
                eval_by_qid[q_id] = gemini_service.evaluate_answer(
                    q.get("text", ""), img_paths, int(q.get("marks", 2))
                )

    # 4. Assemble final response in original question order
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
