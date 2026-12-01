from fastapi import APIRouter, UploadFile, File, HTTPException
import shutil
import os
import uuid

router = APIRouter()

# Simple in-memory store for session paths (In production use DB)
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/")
async def upload_files(
    question_paper: UploadFile = File(...),
    answer_sheet: UploadFile = File(...)
):
    session_id = str(uuid.uuid4())
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    
    qp_path = os.path.join(session_dir, "question_paper.pdf")
    as_path = os.path.join(session_dir, "answer_sheet.pdf")
    
    try:
        with open(qp_path, "wb") as buffer:
            shutil.copyfileobj(question_paper.file, buffer)
        with open(as_path, "wb") as buffer:
            shutil.copyfileobj(answer_sheet.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save files: {str(e)}")
    
    return {
        "message": "Files uploaded successfully",
        "session_id": session_id,
        "question_paper_path": qp_path,
        "answer_sheet_path": as_path
    }
