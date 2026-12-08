import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_local_env() -> None:
    """Đọc tệp .env ở thư mục gốc dự án nếu tồn tại (không ghi đè biến môi trường có sẵn)."""
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_local_env()

# Cấu hình MinIO (S3 Local)
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "admin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "password123")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"

RAW_BUCKET = os.getenv("RAW_BUCKET", "raw-images")
NORMALIZED_BUCKET = os.getenv("NORMALIZED_BUCKET", "normalized-images")

# Cấu hình SQL Server (Windows Authentication)
SQL_SERVER = os.getenv("SQL_SERVER", r"LAPTOP-PLHJ1PM5\THANHTAISEVER")
SQL_DATABASE = os.getenv("SQL_DATABASE", "ImageNormDB")