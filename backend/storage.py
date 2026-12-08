from io import BytesIO
from minio import Minio
from backend.config import (
    MINIO_ACCESS_KEY,
    MINIO_ENDPOINT,
    MINIO_SECRET_KEY,
    MINIO_SECURE,
    NORMALIZED_BUCKET,
    RAW_BUCKET,
)


def get_minio_client() -> Minio:
    return Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )


def ensure_buckets() -> None:
    client = get_minio_client()
    for bucket in (RAW_BUCKET, NORMALIZED_BUCKET):
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)


def upload_bytes(bucket: str, object_name: str, data: bytes, content_type: str = "image/jpeg") -> str:
    client = get_minio_client()
    client.put_object(
        bucket_name=bucket,
        object_name=object_name,
        data=BytesIO(data),
        length=len(data),
        content_type=content_type,
    )
    return f"{bucket}/{object_name}"


def download_bytes(bucket: str, object_name: str) -> bytes:
    client = get_minio_client()
    response = client.get_object(bucket, object_name)
    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()