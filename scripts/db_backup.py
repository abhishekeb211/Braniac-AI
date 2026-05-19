"""
Database Backup Script — pg_dump, Gzip, AES Encryption, SHA256 Checksum, MinIO Upload, & Retention.
"""

import os
import logging
import subprocess
import tempfile
import hashlib
import base64
from datetime import datetime, timezone, timedelta

import boto3
from botocore.client import Config
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from config.settings import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("db_backup")
settings = get_settings()


def derive_encryption_key(salt: bytes) -> bytes:
    """Derive a cryptographically secure Fernet key from database password."""
    password_bytes = settings.postgres_password.encode()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100_000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password_bytes))
    return key


def run_backup():
    """Execute the secure backup, encryption, upload, and retention process."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_filename = f"stockai_backup_{timestamp}.sql.gz"
    encrypted_filename = f"{backup_filename}.enc"
    
    temp_dir = tempfile.gettempdir()
    temp_raw_path = os.path.join(temp_dir, backup_filename)
    temp_enc_path = os.path.join(temp_dir, encrypted_filename)
    
    try:
        # 1. Run pg_dump
        logger.info("Starting pg_dump...")
        env = os.environ.copy()
        env["PGPASSWORD"] = settings.postgres_password
        
        cmd = (
            f"pg_dump -h {settings.postgres_host} -p {settings.postgres_port} "
            f"-U {settings.postgres_user} {settings.postgres_db} | gzip > {temp_raw_path}"
        )
        subprocess.run(cmd, shell=True, check=True, env=env)
        logger.info("Local compressed dump created.")

        # 2. Compute Checksum of compressed dump
        sha256_hash = hashlib.sha256()
        with open(temp_raw_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        checksum = sha256_hash.hexdigest()
        logger.info(f"SHA256 Checksum: {checksum}")

        # 3. Encrypt the compressed dump
        logger.info("Encrypting compressed dump with AES-256 (Fernet)...")
        salt = os.urandom(16)
        key = derive_encryption_key(salt)
        fernet = Fernet(key)
        
        with open(temp_raw_path, "rb") as f_in:
            data = f_in.read()
            
        encrypted_data = fernet.encrypt(data)
        
        # Save salt + encrypted body together
        with open(temp_enc_path, "wb") as f_out:
            f_out.write(salt + encrypted_data)
        logger.info("Backup successfully encrypted.")

        # 4. Upload to MinIO
        logger.info(f"Uploading backup to MinIO bucket: {settings.minio_bucket}")
        s3 = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
            config=Config(signature_version="s3v4"),
        )
        
        try:
            s3.head_bucket(Bucket=settings.minio_bucket)
        except Exception:
            logger.info("Creating MinIO bucket...")
            s3.create_bucket(Bucket=settings.minio_bucket)
            
        object_name = f"backups/{encrypted_filename}"
        s3.upload_file(temp_enc_path, settings.minio_bucket, object_name)
        logger.info(f"Backup uploaded to s3://{settings.minio_bucket}/{object_name}")

        # 5. Record metadata in PostgreSQL
        # We run this imports/db logic inside a sync wrapper to ensure seamless standalone CLI execution
        try:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            from market_ai.db.models import Report
            
            # Construct sync postgres url from settings
            sync_url = settings.database_url.replace("postgresql+asyncpg", "postgresql")
            engine = create_engine(sync_url)
            SessionLocal = sessionmaker(bind=engine)
            
            with SessionLocal() as db:
                meta = {
                    "checksum_sha256": checksum,
                    "original_size": os.path.getsize(temp_raw_path),
                    "encrypted_size": os.path.getsize(temp_enc_path),
                }
                report = Report(
                    report_date=datetime.now(timezone.utc),
                    report_type="backup",
                    minio_key=object_name,
                    status="completed",
                    report_metadata=meta
                )
                db.add(report)
                db.commit()
                logger.info("Backup metadata registered in PostgreSQL.")
        except Exception as exc:
            logger.warning(f"Could not register backup metadata in DB: {exc}")

        # 6. Apply Retention Policy (cleanup old backups > 30 days)
        apply_retention_policy(s3)

    except Exception as exc:
        logger.exception("Backup execution failed: %s", exc)
        raise exc
    finally:
        # Cleanup local files
        if os.path.exists(temp_raw_path):
            os.remove(temp_raw_path)
        if os.path.exists(temp_enc_path):
            os.remove(temp_enc_path)
        logger.info("Temporary backup files cleaned up.")


def apply_retention_policy(s3_client):
    """Deletes backup objects older than 30 days in MinIO."""
    logger.info("Applying backup retention policy (30 days retention)...")
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=settings.minio_bucket, Prefix="backups/")
        
        now = datetime.now(timezone.utc)
        retention_limit = now - timedelta(days=30)
        
        deleted_count = 0
        for page in pages:
            if "Contents" not in page:
                continue
            for obj in page["Contents"]:
                last_modified = obj["LastModified"]
                if last_modified < retention_limit:
                    key = obj["Key"]
                    logger.info(f"Retention threshold breached. Deleting older backup: {key}")
                    s3_client.delete_object(Bucket=settings.minio_bucket, Key=key)
                    deleted_count += 1
                    
        logger.info(f"Retention policy check complete. Deleted {deleted_count} stale backups.")
    except Exception as exc:
        logger.error(f"Failed to enforce retention policy: {exc}")


if __name__ == "__main__":
    run_backup()
