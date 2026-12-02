"""接口常量：主题枚举、邮件状态、限制值与错误码。"""
from __future__ import annotations

# 与前端 src/data/site.ts 的 contactTopics 一一对应
TOPICS = [
    {"value": "home", "label": "关于这个家"},
    {"value": "photo", "label": "关于照片"},
    {"value": "business", "label": "商务合作"},
    {"value": "greeting", "label": "只是打个招呼"},
    {"value": "other", "label": "其他"},
]
TOPIC_LABELS = {item["value"]: item["label"] for item in TOPICS}
TOPIC_VALUES = tuple(item["value"] for item in TOPICS)

EMAIL_QUEUED = "queued"
EMAIL_SENT = "sent"
EMAIL_FAILED = "failed"

DEFAULT_SOURCE = "website-contact-form"
MAX_BODY_BYTES = 16 * 1024
IDEMPOTENCY_TTL_HOURS = 24
MAX_EMAIL_ATTEMPTS = 4  # 首次发送 + 3 次重试
RETRY_BACKOFF_SECONDS = [30, 5 * 60, 30 * 60]  # 30s / 5min / 30min
