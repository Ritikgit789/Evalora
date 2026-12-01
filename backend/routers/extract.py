from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os
from backend.pdf.question_parser import question_parser
from backend.pdf.utils import generate_pdf_checksum
from backend.db.queries import get_cached_questions, save_cached_questions

router = APIRouter()

class ExtractRequest(BaseModel):
    session_id: str

UPLOAD_DIR = "uploads"

def _needs_ai_fallback(qp_path: str, questions: list, ans_key_page: int) -> bool:
    """Determine if rule-based extraction missed questions or hit a scanned PDF."""
    if not questions:
        return True

    import fitz
    doc = fitz.open(qp_path)
    limit_page = min(ans_key_page, len(doc)) or len(doc)
    total_chars = sum(len(doc[p].get_text("text").strip()) for p in range(limit_page))
    if limit_page > 0 and (total_chars / limit_page) < 80:
        return True

    # Detect gaps in sequential integer question IDs (e.g. 1, 2, 4, 5 -> missing 3)
    import re
    nums = sorted({int(m.group(1)) for q in questions if (m := re.match(r'^(\d+)', str(q.get("id", ""))))})
    if len(nums) >= 3 and nums[-1] <= 100:
        missing = [n for n in range(1, nums[-1] + 1) if n not in nums]
        if len(missing) >= 2 or (nums[0] == 1 and len(missing) >= 1 and len(nums) >= 4):
            return True

    return False


@router.post("/questions")
async def extract_questions(request: ExtractRequest):
    print(f"\n--- Extract API Called for session: {request.session_id} ---")
    session_dir = os.path.join(UPLOAD_DIR, request.session_id)
    qp_path = os.path.join(session_dir, "question_paper.pdf")
    
    print(f"Looking for Question Paper at: {os.path.abspath(qp_path)}")
    if not os.path.exists(qp_path):
        print("ERROR: Question paper not found!")
        raise HTTPException(status_code=404, detail="Question paper not found for this session.")
        
    try:
        qp_checksum = generate_pdf_checksum(qp_path)
        cached_qs = get_cached_questions(qp_checksum)
        if cached_qs is not None:
            print(f"Cache HIT for checksum {qp_checksum[:12]}... ({len(cached_qs)} questions)")
            return {
                "message": "Questions extracted successfully (cached)",
                "total_questions": len(cached_qs),
                "questions": cached_qs,
                "cached": True
            }

        print("Starting question_parser...")
        questions, ans_key_page = question_parser.parse_pdf(qp_path)
        
        # --- AI FALLBACK ---
        # Trigger Gemini Vision only if PDF is scanned, empty, or has missing question numbers
        if _needs_ai_fallback(qp_path, questions, ans_key_page):
            print(f"Rule-based parser found {len(questions)} questions with gaps/scanned pages. Falling back to Gemini AI...")
            questions = [] # Reset to avoid duplicates
            import fitz
            from backend.services.gemini_service import gemini_service
            
            doc = fitz.open(qp_path)
            # Only process up to the Answer Key page to avoid hallucinating extra questions!
            limit_page = ans_key_page if ans_key_page < len(doc) else len(doc)
            
            for page_num in range(limit_page):
                img_path = os.path.join(session_dir, f"qp_page_{page_num}.png")
                doc[page_num].get_pixmap().save(img_path)
                
                page_qs = gemini_service.extract_questions_from_image(img_path)
                for q in page_qs:
                    q["page"] = page_num + 1
                    questions.append(q)
            
            print(f"Gemini AI successfully extracted {len(questions)} questions.")
        # -------------------

        print(f"Total questions ready: {len(questions)}")
        if questions:
            save_cached_questions(qp_checksum, questions)
            print(f"Cached {len(questions)} questions in DB for checksum {qp_checksum[:12]}...")

        return {
            "message": "Questions extracted successfully",
            "total_questions": len(questions),
            "questions": questions,
            "cached": False
        }
    except Exception as e:
        import traceback
        print(f"ERROR during extraction: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
