"""邮件组装与发送。

- 未配置 SMTP_HOST / RESEND_API_KEY 时进入 outbox 模式：把邮件写入
  data/outbox/{id}.eml，方便本地查看完整邮件内容，不真的联网发信。
- 配置 RESEND_API_KEY 时通过 Resend 的 HTTPS 接口发信（适合封禁 SMTP 端口的免费云平台）。
- 配置 SMTP 后使用标准库 smtplib 发信，收件人固定为站点所有者。
"""
from __future__ import annotations

import json
import logging
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage

from app.config import settings
from app.constants import TOPIC_LABELS
from app.models import ContactMessage

logger = logging.getLogger("app.mailer")

RESEND_ENDPOINT = "https://api.resend.com/emails"


def build_email(record: ContactMessage) -> EmailMessage:
    """按文档 4.7 的模板组装通知邮件。"""
    topic_label = TOPIC_LABELS.get(record.topic, record.topic)
    subject = f"[联系表单] {topic_label} · {record.name}"

    submitted_display = record.submitted_at.replace("T", " ").replace("+08:00", "")
    body = (
        "收到一条新的联系表单留言\n"
        "\n"
        f"留言编号：{record.id}\n"
        f"提交时间：{submitted_display} (Asia/Shanghai)\n"
        f"称呼：{record.name}\n"
        f"邮箱：{record.email}\n"
        f"主题：{topic_label}\n"
        "\n"
        "留言：\n"
        f"{record.note or '（未填写留言）'}\n"
        "\n"
        "---\n"
        "直接回复此邮件即可联系对方。\n"
    )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.mail_from
    message["To"] = settings.owner_email
    message["Reply-To"] = record.email
    message.set_content(body)
    return message


def _write_to_outbox(record: ContactMessage, message: EmailMessage) -> None:
    settings.outbox_dir.mkdir(parents=True, exist_ok=True)
    path = settings.outbox_dir / f"{record.id}.eml"
    path.write_bytes(bytes(message))
    logger.info("outbox 模式：邮件已写入 %s", path)


def _send_via_smtp(message: EmailMessage) -> None:
    if settings.smtp_use_ssl:
        client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15)
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)

    with client as smtp:
        if settings.smtp_use_tls and not settings.smtp_use_ssl:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)


def _send_via_resend(message: EmailMessage) -> None:
    """调用 Resend HTTPS 接口发信，绕开云平台对 SMTP 端口的封锁。"""
    payload = {
        "from": settings.resend_from,
        "to": [settings.owner_email],
        "subject": message["Subject"],
        "text": message.get_content()
    }
    reply_to = message["Reply-To"]
    if reply_to:
        payload["reply_to"] = str(reply_to)

    request = urllib.request.Request(
        RESEND_ENDPOINT,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.resend_api_key}",
            "Content-Type": "application/json",
            # Resend 前置了 Cloudflare，缺少 UA 会被 1010 拦截
            "User-Agent": "joey-lau-home-api/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Resend 发送失败：HTTP {exc.code} {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Resend 网络异常：{exc.reason}") from exc


def deliver(record: ContactMessage) -> None:
    """发送通知邮件，失败时抛出异常交给 worker 做退避重试。"""
    message = build_email(record)
    if settings.email_delivery_mode == "outbox":
        _write_to_outbox(record, message)
        return
    if settings.email_delivery_mode == "resend":
        _send_via_resend(message)
        return
    _send_via_smtp(message)
