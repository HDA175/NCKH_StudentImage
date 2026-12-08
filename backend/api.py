from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from datetime import datetime
import mimetypes
from pathlib import Path
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from backend.config import NORMALIZED_BUCKET, RAW_BUCKET, SQL_DATABASE, SQL_SERVER
from backend.db import ensure_database, fetch_recent_jobs, insert_job_log, test_db_connection
from backend.storage import download_bytes, ensure_buckets, get_minio_client, upload_bytes
from image_core import process_image
from image_core.config import MODEL_PATH


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_buckets()
    except Exception as exc:
        print(f"[Cảnh báo] Chưa thể kết nối MinIO lúc khởi động: {exc}")

    try:
        ensure_database()
    except Exception as exc:
        print(f"[Cảnh báo] Chưa thể khởi tạo tự động SQL Server lúc khởi động: {exc}")
    yield


app = FastAPI(
    title="NCKH Serverless Student Image Standardization API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/v1/health")
def health_check():
    status = {
        "api": "ok",
        "minio": "error",
        "sql_server": "error",
        "yunet_model": Path(MODEL_PATH).exists(),
        "sql_target": f"{SQL_SERVER} / {SQL_DATABASE}",
    }
    try:
        client = get_minio_client()
        status["minio"] = (
            "ok"
            if client.bucket_exists(RAW_BUCKET) and client.bucket_exists(NORMALIZED_BUCKET)
            else "missing_buckets"
        )
    except Exception as exc:
        status["minio"] = f"error: {exc}"

    try:
        if test_db_connection():
            status["sql_server"] = "ok"
    except Exception as exc:
        status["sql_server"] = f"error: {exc}"

    return status


@app.post("/api/v1/normalize")
async def normalize_endpoint(
    file: UploadFile = File(...),
    image_type: str = Form("id_card"),
):
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Tệp tải lên rỗng.")

    ensure_buckets()

    original_name = file.filename or "upload.jpg"
    ext = Path(original_name).suffix.lower() or ".jpg"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]

    # 1. Lưu ảnh gốc lên MinIO (raw-images)
    raw_key = f"{image_type}/{stamp}_{unique_id}{ext}"
    raw_path = upload_bytes(
        RAW_BUCKET,
        raw_key,
        raw_bytes,
        content_type=file.content_type or "application/octet-stream",
    )

    # 2. Xử lý chuẩn hóa trên RAM qua module của Đức Anh
    result = process_image(raw_bytes, image_type=image_type)

    # 3. Lưu ảnh đã chuẩn hóa lên MinIO (normalized-images) nếu hợp lệ
    norm_path = None
    encoded_preview = None
    if result["success"] and result["image_bytes"]:
        norm_key = f"{image_type}/{stamp}_{unique_id}_norm.jpg"
        norm_path = upload_bytes(
            NORMALIZED_BUCKET,
            norm_key,
            result["image_bytes"],
            content_type="image/jpeg",
        )
        encoded_preview = base64.b64encode(result["image_bytes"]).decode("ascii")

    # 4. Ghi nhật ký xử lý vào SQL Server (tự tạo DB/bảng nếu chưa có)
    job_id = insert_job_log(
        {
            "original_filename": original_name,
            "image_type": result.get("image_type") or image_type,
            "status": "COMPLETED" if result["success"] else "REJECTED",
            "status_code": result["code"],
            "message": result["message"],
            "raw_bucket_path": raw_path,
            "normalized_bucket_path": norm_path,
            "face_count": result.get("face_count"),
            "source_width": result.get("source_width"),
            "source_height": result.get("source_height"),
            "output_width": result.get("width"),
            "output_height": result.get("height"),
            "original_size_bytes": result.get("original_size_bytes") or len(raw_bytes),
            "output_size_bytes": result.get("size_bytes"),
            "jpeg_quality": result.get("jpeg_quality"),
            "orientation_deg": result.get("orientation_correction_degrees", 0),
            "processing_ms": result["processing_ms"],
        }
    )

    return {
        "job_id": job_id,
        "success": result["success"],
        "code": result["code"],
        "message": result["message"],
        "image_type": result.get("image_type") or image_type,
        "raw_bucket_path": raw_path,
        "normalized_bucket_path": norm_path,
        "face_count": result.get("face_count"),
        "faces": result.get("faces", []),
        "source_resolution": (
            f"{result['source_width']}x{result['source_height']}"
            if result.get("source_width")
            else None
        ),
        "output_resolution": (
            f"{result['width']}x{result['height']}" if result.get("width") else None
        ),
        "original_size_bytes": result.get("original_size_bytes") or len(raw_bytes),
        "output_size_bytes": result.get("size_bytes"),
        "jpeg_quality": result.get("jpeg_quality"),
        "orientation_correction_degrees": result.get("orientation_correction_degrees", 0),
        "processing_ms": result["processing_ms"],
        "preview_base64": encoded_preview,
    }


@app.get("/api/v1/jobs")
def list_jobs(limit: int = 200):
    return {"items": fetch_recent_jobs(limit=limit)}


@app.get("/api/v1/storage/{bucket}/{object_path:path}")
def get_stored_image(bucket: str, object_path: str):
    if bucket not in (RAW_BUCKET, NORMALIZED_BUCKET):
        raise HTTPException(status_code=400, detail="Bucket không hợp lệ.")
    data = download_bytes(bucket, object_path)
    media_type, _ = mimetypes.guess_type(object_path)
    return Response(content=data, media_type=media_type or "image/jpeg")