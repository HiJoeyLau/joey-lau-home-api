"""SQLAlchemy ORM 模型：留言表与幂等键表。"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ContactMessage(Base):
    """联系表单留言。

    API 只暴露 id / topic / emailStatus / submittedAt / emailSentAt，
    其余字段（姓名、邮箱、正文、重试信息）仅服务端使用。
    """

    __tablename__ = "contact_messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    topic: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(
        String(64), nullable=False, default="website-contact-form"
    )

    email_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="queued", index=True
    )
    submitted_at: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    email_sent_at: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # 仅供邮件 worker 使用：失败次数、下次重试时间、最后一次错误
    email_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_attempt_at: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class IdempotencyKey(Base):
    """POST 幂等键，24 小时内重复提交直接返回首次创建的留言。"""

    __tablename__ = "idempotency_keys"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    message_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
