from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.routers import upload, extract, evaluate
from backend.db.connection import init_db

from fastapi.staticfiles import StaticFiles
import os

app = FastAPI(title="VedaAI Assessment API")
init_db()

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Configure CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, prefix="/api/upload", tags=["upload"])
app.include_router(extract.router, prefix="/api/extract", tags=["extract"])
app.include_router(evaluate.router, prefix="/api/evaluate", tags=["evaluate"])

@app.get("/")
def read_root():
    return {"message": "VedaAI Assessment API is running"}
