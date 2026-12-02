"""数据维护：清理超过保留期（默认 90 天）的留言。"""
from __future__ import annotations

from sqlalchemy import delete

from app.database import session_scope
from app.models import ContactMessage
from app.utils import retention_cutoff_iso


def purge_expired_messages() -> int:
    """删除超过保留期的留言，返回删除条数。"""
    cutoff = retention_cutoff_iso()
    with session_scope() as db:
        result = db.execute(
            delete(ContactMessage).where(ContactMessage.submitted_at < cutoff)
        )
        db.commit()
        return result.rowcount or 0


def is_expired(submitted_at: str) -> bool:
    return submitted_at < retention_cutoff_iso()
