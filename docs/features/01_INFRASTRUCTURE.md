# Feature 01: Infrastructure & Docker Stack (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

StockAI runs as a fully containerized microservices platform orchestrated by Docker Compose. The architecture enforces strict **public/private network segregation** — only the Frontend Dashboard and FastAPI API are exposed externally. All backend services (PostgreSQL, Redis, MinIO, MLflow, Celery, Flower, Prometheus, Grafana) communicate exclusively over an isolated private Docker network.

This design prevents accidental exposure of database credentials, internal APIs, and model-tracking interfaces to unauthorized external access.

---

## Architecture & Data Flow

```mermaid
graph TB
    subgraph Public Network - 172.21.0.0/16
        FE[Frontend Dashboard :3005]
        API[FastAPI API :8000]
        FL[Flower :5555]
        GR[Grafana :3002]
    end

    subgraph Private Network - 172.28.0.0/16
        PG[(PostgreSQL + TimescaleDB :5432)]
        RD[(Redis :6379)]
        MN[(MinIO :9000)]
        ML[MLflow :5001]
        CW[Celery Worker]
        CB[Celery Beat]
        IW[India Data Worker]
        CR[Crypto Data Worker]
        PR[Prometheus :9090]
    end

    FE -->|Reverse Proxy /api/| API
    API --> PG
    API --> RD
    API --> MN
    API --> ML
    CB -->|Schedules| CW
    CW --> PG
    CW --> RD
    CW --> MN
    PR -->|Scrapes /metrics| API
    GR --> PR
```

---

## Detailed Configuration Specifications

### Network Configuration (Docker Compose)

```yaml
networks:
  public-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.21.0.0/16
  private-network:
    driver: bridge
    internal: true # STRICT ISOLATION: No outbound internet from pure private nodes unless NAT is configured
    ipam:
      config:
        - subnet: 172.28.0.0/16
```

### Named Volumes & Persistence

Data durability is managed through Docker named volumes. Backups target these volumes.

| Volume | Service | Mount Path | Retention Policy | Backup Strategy |
|---|---|---|---|---|
| `postgres_data` | PostgreSQL | `/var/lib/postgresql/data` | Indefinite | Daily `pg_dump` to MinIO |
| `redis_data` | Redis | `/data` | Ephemeral (Tasks) | None required |
| `minio_data` | MinIO | `/data` | Indefinite | S3 Replication (Future) |
| `mlflow_data` | MLflow | `/data` | Indefinite | File-level sync |
| `grafana_data` | Grafana | `/var/lib/grafana` | Config-based | Dashboard JSON exports |

---

## Technical Specifications: Service Matrix

| Service | Image/Dockerfile | Exposed Ports | Health Check Command | Memory Limit |
|---|---|---|---|---|
| `api` | `Dockerfile` (Python 3.11) | `8000:8000` | `curl -f http://localhost:8000/api/v1/health` | 2GB |
| `postgres`| `timescale/timescaledb:latest-pg16` | None (Private) | `pg_isready -U stockai -d stockai` | 4GB |
| `redis` | `redis:7-alpine` | None (Private) | `redis-cli ping` | 1GB |
| `minio` | `minio/minio:latest` | `127.0.0.1:9001:9001` (Console)| `curl -f http://localhost:9000/minio/health/live` | 2GB |
| `celery` | `Dockerfile.worker` | None | `celery inspect ping -A services.worker.celery_app` | 4GB |

### Example CLI Execution

**Starting the stack:**
```bash
> docker compose up -d --build
[+] Running 14/14
 ✔ Network stock-market_private-network  Created
 ✔ Network stock-market_public-network   Created
 ✔ Container stockai_redis               Started
 ✔ Container stockai_postgres            Started
 ...
```

**Verifying Health:**
```bash
> curl http://localhost:8000/api/v1/system/health/deep
```
```json
{
  "status": "healthy",
  "components": {
    "postgres": {"status": "up", "latency_ms": 4.2},
    "redis": {"status": "up", "latency_ms": 1.1},
    "minio": {"status": "up", "latency_ms": 12.5}
  },
  "timestamp": "2026-05-12T14:30:00Z"
}
```

---

## Code-Level Implementation Details

### FastAPI Lifecycle Events (Startup/Shutdown)

```python
# services/api/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup Phase
    logger.info("Initializing database connection pools...")
    await db_manager.connect()
    
    logger.info("Verifying Redis connectivity...")
    await redis_client.ping()
    
    logger.info("Validating Safety Gates...")
    validate_safety_gates(settings) # Raises ValueError if Real Money is enabled
    
    yield # Application Runs Here
    
    # Shutdown Phase
    logger.info("Closing database connections...")
    await db_manager.disconnect()
    logger.info("Application shutdown complete.")
```

---

## UI / UX Design Specifications

While infrastructure is backend-heavy, its status is reflected on the **System Operations (`#systemView`)** dashboard.

### Design Tokens (CSS Variables)

| Token | Hex / Value | Purpose |
|---|---|---|
| `--status-healthy` | `#10b981` (Green) | Component is up and latency < 50ms |
| `--status-degraded` | `#f59e0b` (Amber) | Component is up but latency > 50ms |
| `--status-down` | `#ef4444` (Red) | Component health check failed |
| `--panel-bg` | `rgba(15, 23, 42, 0.6)` | Glassmorphism base background |

### User Interaction Flow: System Dashboard

1. **On Load:** Skeleton loaders pulse in the `#infrastructureStatus` grid.
2. **API Call:** Frontend fetches `/api/v1/system/health/deep`.
3. **Success State:** Skeletons are replaced by stylized cards for Postgres, Redis, MinIO, and Celery. A glowing green dot indicates `status-healthy`.
4. **Error State:** If the API call times out or returns 503, the entire panel borders pulse red (`--status-down`), and a Toast notification appears: "Critical: Backend Services Unreachable."

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **PostgreSQL Connection Pooling:** Currently relying on `asyncpg` default pool. **Improvement:** Introduce `PgBouncer` as a dedicated sidecar container to handle high-concurrency connection scaling when scaling the FastAPI instances horizontally.
2. **Redis Persistence:** Redis is currently ephemeral. **Improvement:** Configure `appendonly yes` (AOF) in `redis.conf` to prevent Celery task loss during unexpected container restarts.
3. **Secret Management:** `.env` files are mounted directly. **Improvement:** Migrate to Docker Secrets or HashiCorp Vault for injecting credentials securely at runtime.

### UI/UX Roadmap

1. **Live Log Streaming:** Add a WebSocket endpoint to stream Docker container logs (`docker logs -f stockai_api`) directly into a terminal-like window on the System Operations dashboard.
2. **Container Restart Buttons:** Allow Admins to restart specific worker containers directly from the UI without needing SSH access.
