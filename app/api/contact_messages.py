"""接口二、接口三：创建留言与查询投递状态。"""
from __future__ import annotations

import json
import logging
from datetime import timedelta

from fastapi import APIRouter, Request, Response

from app.config import settings
from app.constants import (
    EMAIL_QUEUED,
    IDEMPOTENCY_TTL_HOURS,
    MAX_BODY_BYTES,
)
from app.database import session_scope
from app.errors import ApiError
from app.maintenance import is_expired
from app.models import ContactMessage, IdempotencyKey
from app.rate_limit import SlidingWindowRateLimiter
from app.schemas import ContactMessageResponse
from app.utils import generate_message_id, now_iso, now_local, to_iso
from app.validation import validate_contact_payload

logger = logging.getLogger("app.contact")

router = APIRouter(tags=["contact"])

_rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_hour, 3600)


def _to_response(record: ContactMessage) -> ContactMessageResponse:
    """只暴露文档 4.4 定义的五个字段，避免泄露用户隐私。"""
    return ContactMessageResponse(
        id=record.id,
        topic=record.topic,
        emailStatus=record.email_status,
        submittedAt=record.submitted_at,
        emailSentAt=record.email_sent_at,
    )


def _rate_headers(remaining: int, reset_at: int) -> dict:
    return {
        "X-RateLimit-Limit": str(settings.rate_limit_per_hour),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset_at),
    }


@router.post(
    "/contact-messages",
    response_model=ContactMessageResponse,
    status_code=201,
    summary="提交联系表单",
)
async def create_contact_message(
    request: Request, response: Response
) -> ContactMessageResponse:
    # 1. 入口校验：Content-Type 与请求体大小
    content_type = request.headers.get("content-type", "")
    if not content_type.lower().startswith("application/json"):
        raise ApiError(
            415, "UNSUPPORTED_MEDIA_TYPE", "请求体必须是 application/json"
        )

    raw_body = await request.body()
    if len(raw_body) > MAX_BODY_BYTES:
        raise ApiError(400, "VALIDATION_ERROR", "请求体超过 16 KB 限制")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "请求体不是合法的 JSON")

    # 2. 频率限制：单 IP 10 次/小时
    client_ip = request.client.host if request.client else "unknown"
    allowed, remaining, reset_at, retry_after = _rate_limiter.consume(client_ip)
    rate_headers = _rate_headers(remaining, reset_at)
    if not allowed:
        raise ApiError(
            429,
            "RATE_LIMITED",
            "提交过于频繁，请稍后再试",
            headers={**rate_headers, "Retry-After": str(retry_after)},
        )

    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    with session_scope() as db:
        # 3. 幂等判断：24 小时内命中直接返回首次创建的留言
        if idempotency_key:
            existing = db.get(IdempotencyKey, idempotency_key)
            if existing is not None:
                if existing.expires_at > now_iso():
                    record = db.get(ContactMessage, existing.message_id)
                    if record is not None:
                        response.status_code = 201
                        response.headers["Location"] = (
                            f"{settings.api_prefix}/contact-messages/{record.id}"
                        )
                        for key, value in rate_headers.items():
                            response.headers[key] = value
                        return _to_response(record)
                # 已过期的幂等键直接清理，按新请求处理
                db.delete(existing)
                db.commit()

        # 4. 字段校验
        cleaned, details = validate_contact_payload(payload)
        if details:
            raise ApiError(
                400, "VALIDATION_ERROR", "请求参数校验失败", details=details
            )

        # 5. 持久化留言，初始状态 queued，等待 worker 发信
        submitted_at = now_iso()
        record = ContactMessage(
            id=generate_message_id(),
            name=cleaned["name"],
            email=cleaned["email"],
            topic=cleaned["topic"],
            note=cleaned["note"],
            source=cleaned["source"],
            email_status=EMAIL_QUEUED,
            submitted_at=submitted_at,
            email_sent_at=None,
            email_attempts=0,
            next_attempt_at=submitted_at,
            last_error=None,
        )
        db.add(record)

        if idempotency_key:
            db.add(
                IdempotencyKey(
                    key=idempotency_key,
                    message_id=record.id,
                    expires_at=to_iso(
                        now_local() + timedelta(hours=IDEMPOTENCY_TTL_HOURS)
                    ),
                )
            )

        try:
            db.commit()
        except Exception as exc:  # noqa: BLE001 - 写库失败统一返回 500
            db.rollback()
            logger.exception("留言写入失败")
            raise ApiError(500, "INTERNAL_ERROR", "服务端内部错误") from exc

        # 6. 立即返回 201，邮件由后台 worker 异步发送
        response.status_code = 201
        response.headers["Location"] = (
            f"{settings.api_prefix}/contact-messages/{record.id}"
        )
        for key, value in rate_headers.items():
            response.headers[key] = value
        return _to_response(record)


@router.get(
    "/contact-messages/{message_id}",
    response_model=ContactMessageResponse,
    summary="查询留言的邮件投递状态",
)
def get_contact_message(message_id: str) -> ContactMessageResponse:
    with session_scope() as db:
        record = db.get(ContactMessage, message_id)
        if record is None or is_expired(record.submitted_at):
            raise ApiError(404, "MESSAGE_NOT_FOUND", "留言不存在或已被清理")
        return _to_response(record)
