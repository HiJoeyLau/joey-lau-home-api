"""通用工具：本地时间、ISO 8601 格式化与留言 ID 生成。"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Asia/Shanghai")


def now_local() -> datetime:
    return datetime.now(LOCAL_TZ)


def to_iso(value: datetime) -> str:
    """统一输出带时区偏移的 ISO 8601，精确到秒。"""
    return value.astimezone(LOCAL_TZ).isoformat(timespec="seconds")


def now_iso() -> str:
    return to_iso(now_local())


def retention_cutoff_iso() -> str:
    from app.config import settings

    return to_iso(now_local() - timedelta(days=settings.retention_days))


def generate_message_id(at: datetime | None = None) -> str:
    """生成 cm_{YYYYMMDD}_{6位随机串} 格式的留言 ID。"""
    current = at or now_local()
    return f"cm_{current.strftime('%Y%m%d')}_{secrets.token_hex(3)}"
