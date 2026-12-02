"""统一错误响应：与接口文档 2.3 的结构保持一致。"""
from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import Request


class ApiError(Exception):
    """业务异常，由 main.py 的统一异常处理器转换为 JSON 错误体。"""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[List[Dict[str, str]]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        self.headers = headers or {}


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "") or ""


def error_body(
    code: str,
    message: str,
    details: Optional[List[Dict[str, str]]] = None,
    request_id: str = "",
) -> dict:
    return {
        "code": code,
        "message": message,
        "details": details or [],
        "requestId": request_id,
    }
