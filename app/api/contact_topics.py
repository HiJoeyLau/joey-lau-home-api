"""接口一：GET /api/v1/contact-topics。"""
from __future__ import annotations

from fastapi import APIRouter, Response

from app.constants import TOPICS
from app.schemas import ContactTopicListResponse

router = APIRouter(tags=["contact"])


@router.get(
    "/contact-topics",
    response_model=ContactTopicListResponse,
    summary="获取联系表单主题选项",
)
def get_contact_topics(response: Response) -> ContactTopicListResponse:
    # 文档 3.1：公开接口，可被 CDN 缓存 1 小时
    response.headers["Cache-Control"] = "public, max-age=3600"
    return ContactTopicListResponse(data=TOPICS)
