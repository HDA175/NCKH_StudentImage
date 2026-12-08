from typing import Any
import pyodbc
from backend.config import SQL_DATABASE, SQL_SERVER

_DB_INITIALIZED = False


def _pick_odbc_driver() -> str:
    preferred = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    ]
    installed = set(pyodbc.drivers())
    for driver in preferred:
        if driver in installed:
            return driver
    raise RuntimeError(f"Không tìm thấy SQL Server ODBC Driver. Các driver hiện có: {installed}")


def _build_conn_str(database: str) -> str:
    driver = _pick_odbc_driver()
    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
    )
    if "ODBC Driver" in driver:
        conn_str += "Encrypt=yes;TrustServerCertificate=yes;"
    return conn_str


def get_db_connection(database: str = SQL_DATABASE, autocommit: bool = False) -> pyodbc.Connection:
    return pyodbc.connect(_build_conn_str(database), autocommit=autocommit)


def ensure_database() -> None:
    """Tự động tạo Database và bảng dbo.ImageJobs nếu chưa tồn tại trên SQL Server."""
    global _DB_INITIALIZED
    if _DB_INITIALIZED:
        return

    safe_db_name = SQL_DATABASE.replace("]", "]]")

    # 1. Kết nối vào master với autocommit=True (bắt buộc để chạy CREATE DATABASE)
    with get_db_connection(database="master", autocommit=True) as master_conn:
        cursor = master_conn.cursor()
        cursor.execute("SELECT 1 FROM sys.databases WHERE name = ?;", (SQL_DATABASE,))
        if cursor.fetchone() is None:
            cursor.execute(f"CREATE DATABASE [{safe_db_name}];")

    # 2. Kết nối vào Database dự án để tạo bảng nếu chưa có
    create_table_sql = """
    IF OBJECT_ID(N'dbo.ImageJobs', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.ImageJobs (
            JobID INT IDENTITY(1,1) PRIMARY KEY,
            OriginalFileName NVARCHAR(255) NOT NULL,
            ImageType NVARCHAR(30) NOT NULL,
            Status NVARCHAR(20) NOT NULL,
            StatusCode NVARCHAR(50) NOT NULL,
            Message NVARCHAR(500) NULL,
            RawBucketPath NVARCHAR(500) NOT NULL,
            NormalizedBucketPath NVARCHAR(500) NULL,
            FaceCount INT NULL,
            SourceWidth INT NULL,
            SourceHeight INT NULL,
            OutputWidth INT NULL,
            OutputHeight INT NULL,
            OriginalSizeBytes INT NULL,
            OutputSizeBytes INT NULL,
            JpegQuality INT NULL,
            OrientationDeg INT DEFAULT 0,
            ProcessingMs FLOAT NOT NULL,
            CreatedAt DATETIME DEFAULT GETDATE()
        );
    END
    """
    with get_db_connection(database=SQL_DATABASE) as db_conn:
        cursor = db_conn.cursor()
        cursor.execute(create_table_sql)
        db_conn.commit()

    _DB_INITIALIZED = True


def test_db_connection() -> bool:
    ensure_database()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1;")
        return cursor.fetchone()[0] == 1


def insert_job_log(record: dict[str, Any]) -> int:
    ensure_database()
    sql = """
    INSERT INTO dbo.ImageJobs (
        OriginalFileName, ImageType, Status, StatusCode, Message,
        RawBucketPath, NormalizedBucketPath, FaceCount,
        SourceWidth, SourceHeight, OutputWidth, OutputHeight,
        OriginalSizeBytes, OutputSizeBytes, JpegQuality,
        OrientationDeg, ProcessingMs
    )
    OUTPUT INSERTED.JobID
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """
    params = (
        record["original_filename"],
        record["image_type"],
        record["status"],
        record["status_code"],
        record["message"],
        record["raw_bucket_path"],
        record["normalized_bucket_path"],
        record["face_count"],
        record["source_width"],
        record["source_height"],
        record["output_width"],
        record["output_height"],
        record["original_size_bytes"],
        record["output_size_bytes"],
        record["jpeg_quality"],
        record["orientation_deg"],
        record["processing_ms"],
    )
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        job_id = int(cursor.fetchone()[0])
        conn.commit()
        return job_id


def fetch_recent_jobs(limit: int = 200) -> list[dict[str, Any]]:
    ensure_database()
    sql = f"""
    SELECT TOP ({int(limit)})
        JobID, OriginalFileName, ImageType, Status, StatusCode, Message,
        RawBucketPath, NormalizedBucketPath, FaceCount,
        SourceWidth, SourceHeight, OutputWidth, OutputHeight,
        OriginalSizeBytes, OutputSizeBytes, JpegQuality,
        OrientationDeg, ProcessingMs, CreatedAt
    FROM dbo.ImageJobs
    ORDER BY JobID DESC;
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description]
        rows = []
        for row in cursor.fetchall():
            item = dict(zip(columns, row))
            if item.get("CreatedAt"):
                item["CreatedAt"] = item["CreatedAt"].strftime("%Y-%m-%d %H:%M:%S")
            rows.append(item)
        return rows