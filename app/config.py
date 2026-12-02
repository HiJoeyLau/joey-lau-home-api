"""应用配置：统一从环境变量 / .env 读取，不向前端下发任何服务端敏感配置。"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    """集中管理服务端配置。"""

    def __init__(self) -> None:
        data_dir = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))

        self.base_dir = BASE_DIR
        self.data_dir = data_dir
        self.database_url = os.getenv(
            "DATABASE_URL", f"sqlite:///{data_dir / 'contact.db'}"
        )

        self.api_prefix = "/api/v1"
        self.api_title = "Joey Lau 联系表单 API"
        self.api_version = "1.0.0"

        # 邮件相关配置只在服务端使用，绝不出现在接口响应中
        self.owner_email = os.getenv("MAIL_TO", "hi_joeylau@163.com")
        self.mail_from = os.getenv("MAIL_FROM", "no-reply@joeylau.studio")
        self.smtp_host = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port = int(os.getenv("SMTP_PORT", "465"))
        self.smtp_user = os.getenv("SMTP_USER", "").strip()
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_use_ssl = _env_bool("SMTP_USE_SSL", True)
        self.smtp_use_tls = _env_bool("SMTP_USE_TLS", False)

        # 未配置 SMTP 时，邮件写入本地发件箱目录，方便本地调试
        self.outbox_dir = Path(
            os.getenv("OUTBOX_DIR", str(data_dir / "outbox"))
        )

        # Resend HTTPS 邮件接口：Render 免费实例封禁 SMTP 端口时使用
        self.resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
        self.resend_from = os.getenv("RESEND_FROM", "onboarding@resend.dev").strip()

        self.rate_limit_per_hour = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))
        self.retention_days = int(os.getenv("MESSAGE_RETENTION_DAYS", "90"))
        self.worker_poll_seconds = float(os.getenv("WORKER_POLL_SECONDS", "2"))

        origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:4173,http://127.0.0.1:4173",
        )
        self.cors_origins = [item.strip() for item in origins.split(",") if item.strip()]

    @property
    def email_delivery_mode(self) -> str:
        """resend：HTTPS 邮件接口；smtp：真实发信；outbox：本地文件模拟发送。"""
        if self.resend_api_key:
            return "resend"
        return "smtp" if self.smtp_host else "outbox"


settings = Settings()
