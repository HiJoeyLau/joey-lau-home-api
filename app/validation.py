"""请求体校验：严格按接口文档 4.2 的约束逐字段检查。"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from app.constants import DEFAULT_SOURCE, TOPIC_VALUES

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")

NAME_MAX = 50
EMAIL_MAX = 254
NOTE_MAX = 1000
SOURCE_MAX = 64


def validate_contact_payload(payload: Any) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """返回 (清洗后的字段, 字段级错误列表)。"""
    details: List[Dict[str, str]] = []
    cleaned: Dict[str, Any] = {}

    if not isinstance(payload, dict):
        return cleaned, [{"field": "body", "reason": "请求体必须是 JSON 对象"}]

    # name：去除首尾空格后 1–50 字符
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        details.append({"field": "name", "reason": "称呼不能为空"})
    elif len(name.strip()) > NAME_MAX:
        details.append({"field": "name", "reason": "称呼不能超过 50 个字符"})
    else:
        cleaned["name"] = name.strip()

    # email：合法邮箱，最长 254 字符
    email = payload.get("email")
    if not isinstance(email, str) or not email.strip():
        details.append({"field": "email", "reason": "邮箱不能为空"})
    elif len(email.strip()) > EMAIL_MAX:
        details.append({"field": "email", "reason": "邮箱不能超过 254 个字符"})
    elif not EMAIL_PATTERN.match(email.strip()):
        details.append({"field": "email", "reason": "邮箱格式不正确"})
    else:
        cleaned["email"] = email.strip()

    # topic：必须是枚举值之一
    topic = payload.get("topic")
    if not isinstance(topic, str) or topic not in TOPIC_VALUES:
        details.append(
            {
                "field": "topic",
                "reason": "主题必须是 home/photo/business/greeting/other 之一",
            }
        )
    else:
        cleaned["topic"] = topic

    # note：选填，最长 1000 字符，允许换行
    note = payload.get("note", "")
    if note is None:
        note = ""
    if not isinstance(note, str):
        details.append({"field": "note", "reason": "留言必须是字符串"})
    elif len(note) > NOTE_MAX:
        details.append({"field": "note", "reason": "留言不能超过 1000 个字符"})
    else:
        cleaned["note"] = note

    # source：选填，默认 website-contact-form，最长 64 字符
    source = payload.get("source", DEFAULT_SOURCE)
    if source is None:
        source = DEFAULT_SOURCE
    if not isinstance(source, str):
        details.append({"field": "source", "reason": "来源标识必须是字符串"})
    else:
        source = source.strip()
        if len(source) > SOURCE_MAX:
            details.append({"field": "source", "reason": "来源标识不能超过 64 个字符"})
        else:
            cleaned["source"] = source or DEFAULT_SOURCE

    return cleaned, details
