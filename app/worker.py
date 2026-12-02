"""邮件发送 worker：轮询 queued 留言，失败按 30s / 5min / 30min 退避重试。"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import or_, select

from app.config import settings
from app.constants import (
    EMAIL_FAILED,
    EMAIL_QUEUED,
    EMAIL_SENT,
    MAX_EMAIL_ATTEMPTS,
    RETRY_BACKOFF_SECONDS,
)
from app.database import session_scope
from app.mailer import deliver
from app.models import ContactMessage
from app.utils import now_iso, now_local, to_iso

logger = logging.getLogger("app.worker")


def process_due_messages() -> int:
    """找出到期需要发送的留言并处理，返回本轮处理条数。"""
    current = now_iso()
    with session_scope() as db:
        records = db.scalars(
            select(ContactMessage)
            .where(ContactMessage.email_status == EMAIL_QUEUED)
            .where(
                or_(
                    ContactMessage.next_attempt_at.is_(None),
                    ContactMessage.next_attempt_at <= current,
                )
            )
            .order_by(ContactMessage.submitted_at)
        ).all()

        for record in records:
            try:
                deliver(record)
            except Exception as exc:  # noqa: BLE001 - 需要记录任意发送异常
                record.email_attempts += 1
                record.last_error = str(exc)[:500]
                if record.email_attempts >= MAX_EMAIL_ATTEMPTS:
                    record.email_status = EMAIL_FAILED
                    record.next_attempt_at = None
                    logger.error(
                        "留言 %s 邮件发送失败，已重试 %s 次，置为 failed：%s",
                        record.id,
                        record.email_attempts,
                        exc,
                    )
                else:
                    delay = RETRY_BACKOFF_SECONDS[record.email_attempts - 1]
                    record.next_attempt_at = to_iso(
                        now_local() + timedelta(seconds=delay)
                    )
                    logger.warning(
                        "留言 %s 邮件发送失败（第 %s 次），%s 秒后重试：%s",
                        record.id,
                        record.email_attempts,
                        delay,
                        exc,
                    )
                db.commit()
            else:
                record.email_status = EMAIL_SENT
                record.email_sent_at = now_iso()
                record.next_attempt_at = None
                record.last_error = None
                record.email_attempts += 1
                db.commit()
                logger.info("留言 %s 邮件发送成功", record.id)

        return len(records)


async def email_worker_loop() -> None:
    logger.info("邮件 worker 已启动，发送模式=%s", settings.email_delivery_mode)
    while True:
        try:
            await asyncio.to_thread(process_due_messages)
        except Exception:  # noqa: BLE001 - worker 不能因单轮异常退出
            logger.exception("邮件 worker 本轮执行失败")
        await asyncio.sleep(settings.worker_poll_seconds)
