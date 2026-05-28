import os
import sys
import shutil
import tempfile
import traceback
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT_DIR))

from model import run_pipeline


app = FastAPI(title="AI Fashion Marketing Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = ROOT_DIR / "ui"


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def serve_frontend():
    index_path = FRONTEND_DIR / "index.html"

    if not index_path.exists():
        return {
            "message": "Backend running, but index.html was not found inside ui folder.",
            "expected_path": str(index_path),
        }

    return FileResponse(index_path)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "root_dir": str(ROOT_DIR),
        "frontend_dir": str(FRONTEND_DIR),
    }


@app.post("/new-product-agent")
async def new_product_agent(
    image: UploadFile = File(...),
    fabric: str = Form(...)
):
    allowed_types = ["image/jpeg", "image/png", "image/webp"]

    if image.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, PNG, and WEBP images are allowed."
        )

    temp_path = None

    try:
        suffix = Path(image.filename).suffix or ".jpg"

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = temp_file.name
            shutil.copyfileobj(image.file, temp_file)

        result = await run_in_threadpool(
            run_pipeline,
            image_path=temp_path,
            fabric=fabric
        )

        return {
            "attributes": result.get("attributes", {}),
            "similar_products": result.get("similar_products", []),
            "evidence_type": result.get("evidence_type"),
            "past_behavior": result.get("past_behavior"),
            "market_research": result.get("market_research"),
            "advice": result.get("advice", {}),
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)