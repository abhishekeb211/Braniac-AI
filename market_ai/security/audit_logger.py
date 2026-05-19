import json
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from market_ai.db.models import AuditLog, User

logger = logging.getLogger("market_ai.audit")

async def log_audit_event(
    db: AsyncSession,
    actor: str,
    action: str,
    resource_id: str,
    ip_address: str,
    severity: str = "INFO"
) -> None:
    """Persists audit trails securely to a relational database table and writes structured logs to standard streams."""
    # 1. Resolve actor (username) to user_id
    user_id = None
    if actor:
        try:
            result = await db.execute(select(User).where(User.username == actor))
            user = result.scalar_one_or_none()
            if user:
                user_id = user.id
        except Exception as e:
            logger.error(f"Error resolving actor '{actor}': {e}")

    # 2. Formulate structured logs for standard streams (stdout JSON)
    log_record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "actor": actor,
        "action": action,
        "resource_id": resource_id,
        "ip_address": ip_address
    }
    # Log formatted JSON representation to stdout
    logger.info(f"AUDIT_RECORD:{json.dumps(log_record)}")

    # 3. Save relational database audit log model
    try:
        audit_entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type="resource",
            entity_id=resource_id,
            payload={"severity": severity, "actor_username": actor},
            ip_addr=ip_address,
            outcome="success"
        )
        db.add(audit_entry)
        await db.commit()
    except Exception as exc:
        logger.exception("CRITICAL: Failed to write database audit log entry: %s", exc)
        await db.rollback()
        raise exc
