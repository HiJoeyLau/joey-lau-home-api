"""接口响应模型：字段与文档保持一致（camelCase）。"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class ContactTopicItem(BaseModel):
    value: str
    label: str


class ContactTopicListResponse(BaseModel):
    data: List[ContactTopicItem]


class ContactMessageResponse(BaseModel):
    id: str
    topic: str
    emailStatus: str
    submittedAt: str
    emailSentAt: Optional[str] = None
