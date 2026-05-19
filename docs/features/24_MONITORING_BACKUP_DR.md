# Feature 24: Monitoring, Backup & DR (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

StockAI employs an enterprise-grade observability and disaster recovery stack. **Prometheus** scrapes operational metrics from the FastAPI backend and Celery workers, visualizing them in **Grafana**. To prevent data loss, automated daily tasks securely encrypt and back up the TimescaleDB database and SQLite training caches to an S3-compatible **MinIO** object store.

---

## Architecture & Data Flow

```mermaid
graph TD
    subgraph Observability
        API[FastAPI /metrics] -->|Scrape| PROM[Prometheus :9090]
        CEL[Celery Workers] -->|Metrics| PROM
        PROM --> GRAF[Grafana :3002]
        GRAF --> DASH[Ops Dashboards]
    end

    subgraph Backup & Disaster Recovery
        SCHED[Celery Beat Schedule] --> BACKUP[Backup Task]
        BACKUP -->|pg_dump| DB[(TimescaleDB)]
        DB --> DUMP[SQL Dump File]
        DUMP --> ENCRYPT[AES-256 Encryption]
        ENCRYPT --> MINIO[(MinIO S3 Bucket)]
    end
```

---

## Detailed Configuration Specifications

### Prometheus Target Configuration (`prometheus.yml`)

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'fastapi'
    static_configs:
      - targets: ['api:8000']
  
  - job_name: 'celery'
    static_configs:
      - targets: ['flower:5555'] # Flower exposes Prometheus metrics
```

### Backup Configuration

| Variable | Default | Purpose |
|---|---|---|
| `MINIO_BUCKET` | `stockai-artifacts` | Destination bucket |
| Backup Path | `/backups/db/` | Folder inside bucket |
| `BACKUP_ENCRYPTION_KEY` | `""` (Required) | AES-256 key for securing SQL dumps |
| `BACKUP_RETENTION_DAYS` | `30` | Auto-deletes backups older than 30 days to save space |

---

## Code-Level Implementation Details

### Source File: `scripts/backup_database.py`

This script executes inside the API container, utilizing the `pg_dump` binary installed in the base image.

```python
import os
import subprocess
import boto3
from datetime import datetime
from cryptography.fernet import Fernet
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def generate_key(password: str) -> bytes:
    """Derives a Fernet-compatible key from the env password."""
    salt = b'stockai_static_salt_123'
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))

def execute_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dump_file = f"/tmp/stockai_backup_{timestamp}.sql"
    enc_file = f"{dump_file}.enc"
    
    # 1. Execute pg_dump
    db_url = os.environ.get("DATABASE_URL_SYNC")
    cmd = ["pg_dump", "-d", db_url, "-F", "c", "-f", dump_file]
    subprocess.run(cmd, check=True)
    
    # 2. Encrypt
    key = generate_key(os.environ.get("BACKUP_ENCRYPTION_KEY"))
    f = Fernet(key)
    with open(dump_file, "rb") as file_in:
        encrypted_data = f.encrypt(file_in.read())
        
    with open(enc_file, "wb") as file_out:
        file_out.write(encrypted_data)
        
    # 3. Upload to MinIO
    s3 = boto3.client('s3', endpoint_url="http://minio:9000",
                      aws_access_key_id=os.environ.get("MINIO_ACCESS_KEY"),
                      aws_secret_access_key=os.environ.get("MINIO_SECRET_KEY"))
                      
    s3.upload_file(enc_file, "stockai-artifacts", f"backups/db/stockai_backup_{timestamp}.sql.enc")
    
    # 4. Cleanup temp files
    os.remove(dump_file)
    os.remove(enc_file)
```

---

## API & Data Contracts

### Request: `GET /metrics`

**Response Payload (Prometheus Text Format):**
```text
# HELP api_requests_total Total API requests
# TYPE api_requests_total counter
api_requests_total{method="GET",path="/api/v1/system/info",status="200"} 14532
# HELP db_query_duration_seconds Database query latency
# TYPE db_query_duration_seconds histogram
db_query_duration_seconds_bucket{le="0.01"} 1204
db_query_duration_seconds_bucket{le="0.05"} 1420
db_query_duration_seconds_sum 15.42
db_query_duration_seconds_count 1450
```

---

## UI / UX Design Specifications

### System Operations Panel (`#systemView`)

The backup status is explicitly displayed to admins.

### Design Tokens

| Element | Style |
|---|---|
| **Last Backup Success** | `color: #10b981; font-family: monospace` (e.g., `4 hours ago`) |
| **Backup Status Alert**| `color: #ef4444` (If last backup is > 24h old, red warning icon appears) |

### User Interaction Flow
1. **Manual Trigger:** An admin clicks "Trigger Manual Backup".
2. **API Call:** A POST request hits `/api/v1/system/backup`.
3. **Asynchronous Execution:** The API immediately returns a 202 Accepted. A Celery task is spawned.
4. **Polling:** The frontend polls the task status.
5. **Completion:** When complete, a toast appears: "Backup successful. 452MB uploaded to MinIO." The "Last Backup" timestamp updates instantly.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **pg_dump limitations:** `pg_dump` takes a logical backup, locking tables momentarily and consuming heavy CPU/Disk IO. For a 50GB+ TimescaleDB instance, this is inefficient. **Improvement:** Implement WAL (Write-Ahead Log) archiving using `pgBackRest` or `wal-g`. This allows continuous, incremental physical backups to MinIO and Point-in-Time Recovery (PITR).

### UI/UX Roadmap

1. **Grafana Embedding:** Currently, users must open a separate tab on port `:3002` to see Grafana. **Improvement:** Configure Grafana to allow anonymous viewing from specific referrers, and embed the core System Health Grafana dashboard directly into the Frontend UI using an `<iframe>` within the `#systemView` panel.
