"""每日定时任务入口：#3092 匿名化任务的调度包装。

生产部署时由调度器（如 APScheduler / Celery beat / cron）每天调用
一次 ``run_daily_purge_job``；本模块只做取数、调用与汇总，不直接连
真实数据库与真实对象存储（调用方传入会话与存储实现）。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from .anonymize import SiteApplication, run_daily_purge
from .storage import ObjectStorageMock


def run_daily_purge_job(
    applications: list[SiteApplication],
    storage: ObjectStorageMock,
    session: Session,
    now: datetime,
) -> dict:
    """每日匿名化任务：返回 checked / purged / skipped 与 purge log id 清单。"""
    return run_daily_purge(applications, storage, session, now, actor="daily-purge")
