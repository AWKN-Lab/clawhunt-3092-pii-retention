"""匿名化函数与每日定时任务：#3092 其一。

任务描述逐字要点（S4-SITE-034）：
- 每日定时任务按数据最小化原则清理官网侧副本：已同步到招商线索池满
  30 天的入会申请（线索池中的数据由招商模块按其规则管理）、未同步成功
  或判为重复且提交满 12 个月的申请、到访日期已过 12 个月的预约。
- 处理方式：联系人与访客姓名替换为「已匿名」，mobile 与 wechat_id
  置空，mobile_hash 改为随机值，附件从对象存储删除；保留编号、产业
  方向、来源、时间等统计字段；每条写入 site_pii_purge_log
  （subject_type、subject_id、fields、purged_at）。
- 已签约会员的数据不在官网侧删除（由会员数据中台处理）。

本模块是唯一的匿名化实现：每日定时任务与删除申请的后台处理都调用
同一个 ``anonymize_application``（见 erasure.py），不各写一份。
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from .models import SitePiiPurgeLog
from .storage import ObjectStorageMock

#: 姓名匿名化后的替换值（任务描述逐字）。
ANONYMIZED_NAME = "已匿名"

#: 本次匿名化实际处理掉的字段名清单（写入 purge log 的 fields）。
PURGED_FIELDS = [
    "contact_name",
    "visitor_name",
    "mobile",
    "wechat_id",
    "mobile_hash",
    "attachments",
]


@dataclass
class SiteApplication:
    """官网侧入会申请 / 预约副本行（内存表示）。

    申请表本身属于 S4-SITE-030 / S4-SITE-031 模块，本单不建表；
    这里只描述匿名化函数要读写的字段。编号、产业方向、来源、时间等
    统计字段在匿名化后保留原值。
    """

    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    application_no: str
    contact_name: str
    visitor_name: str = ""
    mobile: str = ""
    wechat_id: str = ""
    mobile_hash: str = ""
    industry: str = ""
    source: str = ""
    submitted_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    # 同步到招商线索池的时间；未同步成功时为 None。
    synced_at: datetime | None = None
    synced_ok: bool = False
    is_duplicate: bool = False
    # 预约的到访日期；入会申请为 None。
    visit_date: date | None = None
    # 附件在对象存储里的键清单。
    attachments: list[str] = field(default_factory=list)
    # 已签约会员：官网侧不删除，由会员数据中台处理。
    is_signed_member: bool = False


def _months_ago(moment: datetime, months: int) -> datetime:
    """返回 moment 往前推 months 个月的那一刻（按年月算，不按 30 天折算）。"""
    year = moment.year
    month = moment.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(
        moment.day,
        [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
         31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1],
    )
    return moment.replace(year=year, month=month, day=day)


def is_eligible(app: SiteApplication, now: datetime) -> bool:
    """定时任务是否应对这条副本做匿名化（数据最小化三类其一即命中）。

    已签约会员永不命中（官网侧不删除）。
    """
    if app.is_signed_member:
        return False
    # 其一：已同步到招商线索池满 30 天。
    if app.synced_ok and app.synced_at is not None:
        if (now - app.synced_at).days >= 30:
            return True
    # 其二：未同步成功或判为重复，且提交满 12 个月。
    if (not app.synced_ok or app.is_duplicate) and app.submitted_at <= _months_ago(
        now, 12
    ):
        return True
    # 其三：到访日期已过 12 个月（预约）。
    if app.visit_date is not None and app.visit_date <= _months_ago(now, 12).date():
        return True
    return False


def anonymize_application(
    app: SiteApplication,
    storage: ObjectStorageMock,
    session: Session,
    now: datetime,
    actor: str = "daily-purge",
) -> SitePiiPurgeLog:
    """对一条副本做匿名化，并写一条 purge log；返回写好的 log 行。

    同一函数供每日定时任务与删除申请后台处理共用。只替换非空的姓名；
    mobile 与 wechat_id 置空；mobile_hash 改为随机值；附件从对象存储
    删除；编号、产业方向、来源、时间等统计字段保留原值。
    """
    if app.contact_name:
        app.contact_name = ANONYMIZED_NAME
    if app.visitor_name:
        app.visitor_name = ANONYMIZED_NAME
    app.mobile = ""
    app.wechat_id = ""
    app.mobile_hash = secrets.token_hex(16)
    for key in list(app.attachments):
        storage.delete(key)
    app.attachments = []
    log = SitePiiPurgeLog(
        org_id=app.org_id,
        site_id=app.site_id,
        subject_type="site_application",
        subject_id=app.id,
        fields=list(PURGED_FIELDS),
        purged_at=now,
        created_by=actor,
    )
    session.add(log)
    session.commit()
    return log


def run_daily_purge(
    applications: list[SiteApplication],
    storage: ObjectStorageMock,
    session: Session,
    now: datetime,
    actor: str = "daily-purge",
) -> dict:
    """每日定时任务：逐条判断、命中即匿名化，返回汇总报告。"""
    checked = len(applications)
    purged_ids: list[str] = []
    log_ids: list[str] = []
    for app in applications:
        if not is_eligible(app, now):
            continue
        log = anonymize_application(app, storage, session, now, actor=actor)
        purged_ids.append(str(app.id))
        log_ids.append(str(log.id))
    return {
        "checked": checked,
        "purged": len(purged_ids),
        "skipped": checked - len(purged_ids),
        "purged_ids": purged_ids,
        "log_ids": log_ids,
    }
