"""FastAPI 应用入口：启动数据库、清理过期数据、运行邮件 worker。"""
from __future__ import annotations

import asyncio
import logging
import secrets
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import contact_messages, contact_topics
from app.config import settings
from app.database import init_db
from app.errors import ApiError, error_body, get_request_id
from app.maintenance import purge_expired_messages
from app.worker import email_worker_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    purged = purge_expired_messages()
    if purged:
        logger.info("已清理超过保留期的留言 %s 条", purged)
    worker_task = asyncio.create_task(email_worker_loop())
    try:
        yield
    finally:
        worker_task.cancel()
        with suppress(asyncio.CancelledError):
            await worker_task
        logger.info("邮件 worker 已停止")


app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description="Joey Lau 个人网站联系表单后端，实现 contact-form-api.md 中的 3 个接口。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "X-Request-Id",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
        "Retry-After",
        "Location",
    ],
)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or f"req_{secrets.token_hex(5)}"
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(
            exc.code, exc.message, exc.details, get_request_id(request)
        ),
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未预期异常：%s", exc)
    return JSONResponse(
        status_code=500,
        content=error_body(
            "INTERNAL_ERROR", "服务端内部错误", [], get_request_id(request)
        ),
    )


app.include_router(contact_topics.router, prefix=settings.api_prefix)
app.include_router(contact_messages.router, prefix=settings.api_prefix)
