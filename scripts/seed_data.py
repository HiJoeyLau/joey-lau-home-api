#!/usr/bin/env python3
"""写入演示用虚拟留言数据，方便本地测试三个接口。

用法：
    python scripts/seed_data.py          # 增量写入（已存在的 ID 跳过）
    python scripts/seed_data.py --reset  # 先清空留言与幂等键，再写入
"""
from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.constants import EMAIL_FAILED, EMAIL_QUEUED, EMAIL_SENT  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import ContactMessage, IdempotencyKey  # noqa: E402
from app.utils import now_local, to_iso  # noqa: E402

DEMO_MESSAGES = [
    {
        "id": "cm_20261201_a1b2c3",
        "name": "阿泽",
        "email": "aze@example.com",
        "topic": "home",
        "note": "很喜欢你家的阳台布置，想问问那把藤椅在哪里买的？",
        "email_status": EMAIL_SENT,
        "submitted_offset_days": -2,
        "sent_offset_seconds": 3,
        "email_attempts": 1,
    },
    {
        "id": "cm_20261202_b2c3d4",
        "name": "小林",
        "email": "lin@example.com",
        "topic": "photo",
        "note": "想请教一下室内逆光照片的测光方式，谢谢。",
        "email_status": EMAIL_SENT,
        "submitted_offset_days": -1,
        "sent_offset_seconds": 4,
        "email_attempts": 1,
    },
    {
        "id": "cm_20261203_c3d4e5",
        "name": "Momo",
        "email": "momo@example.com",
        "topic": "greeting",
        "note": "只是来打个招呼，家里真的很好看。",
        "email_status": EMAIL_QUEUED,
        "submitted_offset_days": 0,
        "sent_offset_seconds": None,
        "email_attempts": 0,
        # 演示「排队中」状态：把下次尝试时间放到 1 天后，避免 worker 立刻发送
        "next_attempt_offset_hours": 24,
    },
    {
        "id": "cm_20261203_d4e5f6",
        "name": "某品牌市场部",
        "email": "brand@example.com",
        "topic": "business",
        "note": "想聊一下家居类内容合作，方便时请回信。",
        "email_status": EMAIL_FAILED,
        "submitted_offset_days": 0,
        "sent_offset_seconds": None,
        "email_attempts": 4,
        "last_error": "SMTP connection timeout（演示数据）",
    },
    {
        "id": "cm_20261120_e5f6a7",
        "name": "老周",
        "email": "zhou@example.com",
        "topic": "other",
        "note": "书架的分层高度是多少？想照着做一个。",
        "email_status": EMAIL_SENT,
        "submitted_offset_days": -13,
        "sent_offset_seconds": 2,
        "email_attempts": 1,
    },
    {
        # 超过 90 天保留期，用于演示「留言已被清理」的 404
        "id": "cm_20260801_000000",
        "name": "很久以前的人",
        "email": "old@example.com",
        "topic": "home",
        "note": "这条数据已经超过保留期。",
        "email_status": EMAIL_SENT,
        "submitted_offset_days": -100,
        "sent_offset_seconds": 3,
        "email_attempts": 1,
    },
]


def build_record(item: dict) -> ContactMessage:
    now = now_local()
    submitted_at = to_iso(now + timedelta(days=item["submitted_offset_days"]))
    email_sent_at = None
    if item.get("sent_offset_seconds") is not None:
        email_sent_at = to_iso(
            now
            + timedelta(days=item["submitted_offset_days"])
            + timedelta(seconds=item["sent_offset_seconds"])
        )

    next_attempt_at = None
    if item["email_status"] == EMAIL_QUEUED:
        next_attempt_at = to_iso(
            now + timedelta(hours=item.get("next_attempt_offset_hours", 1))
        )

    return ContactMessage(
        id=item["id"],
        name=item["name"],
        email=item["email"],
        topic=item["topic"],
        note=item["note"],
        source="website-contact-form",
        email_status=item["email_status"],
        submitted_at=submitted_at,
        email_sent_at=email_sent_at,
        email_attempts=item.get("email_attempts", 0),
        next_attempt_at=next_attempt_at,
        last_error=item.get("last_error"),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="写入联系表单演示数据")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="先删除全部留言与幂等键，再写入演示数据",
    )
    args = parser.parse_args()

    init_db()
    inserted = 0
    with SessionLocal() as db:
        if args.reset:
            db.query(IdempotencyKey).delete()
            db.query(ContactMessage).delete()
            db.commit()
            print("已清空现有留言与幂等键")

        for item in DEMO_MESSAGES:
            if db.get(ContactMessage, item["id"]) is not None:
                continue
            db.add(build_record(item))
            inserted += 1
        db.commit()

    print(f"演示数据写入完成：新增 {inserted} 条，共 {len(DEMO_MESSAGES)} 条模板")
    print("-" * 66)
    print(f"{'留言 ID':<26}{'状态':<10}主题")
    for item in DEMO_MESSAGES:
        print(f"{item['id']:<26}{item['email_status']:<10}{item['topic']}")


if __name__ == "__main__":
    main()
