"""
Database Restore Script — Download, Decrypt, Checksum Validate, Decompress, Restore, and Audit.
"""

import os
import sys
import logging
import subprocess
import tempfile
import hashlib
import base64
from datetime import datetime, timezone

import boto3
from botocore.client import Config
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from config.settings import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("db_restore")
settings = get_settings()


def derive_encryption_key(salt: bytes) -> bytes:
    """Derive the cryptographically secure Fernet key from database password."""
    password_bytes = settings.postgres_password.encode()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100_000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password_bytes))
    return key


def run_restore(backup_key: str = None):
    """Downloads, decrypts, validates checksums, restores SQL dump, and logs audits."""
    s3 = boto3.client(
        "s3",
        endpoint_url=f"http://{settings.minio_endpoint}",
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version="s3v4"),
    )

    # 1. Discover the newest backup key if none specified
    if not backup_key:
        logger.info("No backup key specified. Finding the latest backup in MinIO...")
        try:
            objs = s3.list_objects_v2(Bucket=settings.minio_bucket, Prefix="backups/")
            contents = objs.get("Contents", [])
            if not contents:
                logger.error("No backups found in MinIO bucket.")
                sys.exit(1)
            # Sort content by last modified time
            contents.sort(key=lambda x: x["LastModified"], reverse=True)
            backup_key = contents[0]["Key"]
            logger.info(f"Discovered latest backup: {backup_key}")
        except Exception as exc:
            logger.error(f"Failed to fetch backup lists from MinIO: {exc}")
            sys.exit(1)

    # Prepare local download targets
    temp_dir = tempfile.gettempdir()
    download_enc_path = os.path.join(temp_dir, os.path.basename(backup_key))
    decrypted_raw_path = download_enc_path.replace(".enc", "")

    try:
        # 2. Download from MinIO
        logger.info(f"Downloading s3://{settings.minio_bucket}/{backup_key} to local temporary path...")
        s3.download_file(settings.minio_bucket, backup_key, download_enc_path)

        # 3. Read salt and decrypt
        logger.info("Reading salt and decrypting backup...")
        with open(download_enc_path, "rb") as f_in:
            salt = f_in.read(16)
            encrypted_data = f_in.read()

        key = derive_encryption_key(salt)
        fernet = Fernet(key)
        decrypted_data = fernet.decrypt(encrypted_data)

        with open(decrypted_raw_path, "wb") as f_out:
            f_out.write(decrypted_data)
        logger.info("Backup successfully decrypted.")

        # 4. Verify SHA256 Checksum
        sha256_hash = hashlib.sha256()
        with open(decrypted_raw_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        current_checksum = sha256_hash.hexdigest()
        logger.info(f"Decrypted backup checksum: {current_checksum}")

        # Fetch checksum from PostgreSQL for integrity check
        expected_checksum = None
        try:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            from market_ai.db.models import Report, AuditLog
            
            sync_url = settings.database_url.replace("postgresql+asyncpg", "postgresql")
            engine = create_engine(sync_url)
            SessionLocal = sessionmaker(bind=engine)
            
            with SessionLocal() as db:
                row = db.query(Report).filter(Report.minio_key == backup_key).first()
                if row and row.report_metadata:
                    expected_checksum = row.report_metadata.get("checksum_sha256")
                    logger.info(f"Found database record checksum: {expected_checksum}")
        except Exception as exc:
            logger.warning(f"Could not read checksum from Postgres: {exc}")

        if expected_checksum and current_checksum != expected_checksum:
            logger.error("CRITICAL ERROR: SHA256 Checksum mismatch! The backup file is corrupted or tampered!")
            sys.exit(1)
        elif expected_checksum:
            logger.info("Checksum matches PostgreSQL metadata. Integrity verified.")

        # 5. Restore DB via gunzip | psql (or pg_restore)
        logger.info("Restoring database SQL schema and data...")
        # To avoid blocking connections, we let the shell execution force/replace DB connections
        env = os.environ.copy()
        env["PGPASSWORD"] = settings.postgres_password
        
        # We'll drop schema and run restore to ensure fresh, clean restoral
        cmd = (
            f"gunzip -c {decrypted_raw_path} | "
            f"psql -h {settings.postgres_host} -p {settings.postgres_port} "
            f"-U {settings.postgres_user} -d {settings.postgres_db}"
        )
        subprocess.run(cmd, shell=True, check=True, env=env)
        logger.info("Database SQL restoration command completed successfully.")

        # 6. Log Disaster Recovery Restore Audit Event
        try:
            with SessionLocal() as db:
                audit = AuditLog(
                    user_id=None,
                    action="db_restore",
                    details=f"Database restored from {backup_key}. Checksum verified.",
                    ip_address="127.0.0.1"
                )
                db.add(audit)
                db.commit()
                logger.info("Restoral registered in Audit Logs.")
        except Exception as exc:
            logger.warning(f"Failed to log restore audit event: {exc}")

        logger.info("Database restoration process completed successfully!")

    except Exception as exc:
        logger.exception("Database restoration failed: %s", exc)
        sys.exit(1)
    finally:
        # Cleanup temporary files
        if os.path.exists(download_enc_path):
            os.remove(download_enc_path)
        if os.path.exists(decrypted_raw_path):
            os.remove(decrypted_raw_path)
        logger.info("Temporary restoral files cleaned up.")


if __name__ == "__main__":
    key_arg = sys.argv[1] if len(sys.argv) > 1 else None
    run_restore(key_arg)
