"""SQLAlchemy 模型：#3092 个人信息保存期限执行（匿名化与删除申请）。

任务编码：S4-SITE-034。平台验收标准逐字见各测试文件头。

本单新建 2 张表（迁移 0001 只建这两张表）：
- ``site_pii_purge_log``：匿名化留痕。每条匿名化写一条，字段
  subject_type / subject_id / fields / purged_at 与任务描述逐字一致。
- ``site_privacy_erasure_request``：个人信息删除申请。官网 /privacy
  页提交后生成待处理记录，状态 pending / done / rejected；只存
  mobile_hash（手机号 SHA256），不存手机号原文。

官网入会申请表本身属于 S4-SITE-030 / S4-SITE-031 模块，本单不建表：
匿名化函数操作的是该表的行（见 src/pii_retention/anonymize.py 的
SiteApplication），测试用内存中的虚构行覆盖。

业务表通用字段：id（UUID）、org_id、site_id、created_at、created_by、
updated_at、deleted_at（软删除）。金额一律以“分”存整数（本单无金额
字段）。配置与密钥只从环境变量读取。

测试数据全部虚构，不出现任何真实客户名称与真实个人信息。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Index,
    MetaData,
    String,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

#: 删除申请状态（任务描述逐字：状态 pending/done/rejected）。
ERASURE_STATUSES = ("pending", "done", "rejected")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class SitePiiPurgeLog(Base):
    """匿名化留痕表：每条匿名化一条记录。"""

    __tablename__ = "site_pii_purge_log"
    __table_args__ = (
        Index(
            "ix_purge_log_subject",
            "subject_type",
            "subject_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    # 被匿名化的对象类型，如 site_application；对象主键。
    subject_type: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    # 本次匿名化处理掉的字段名清单，如
    # ["contact_name", "visitor_name", "mobile", "wechat_id",
    #  "mobile_hash", "attachments"]。
    fields: Mapped[list] = mapped_column(JSON, nullable=False)
    purged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PrivacyErasureRequest(Base):
    """个人信息删除申请表：官网 /privacy 页提交，内容管理员后台处理。"""

    __tablename__ = "site_privacy_erasure_request"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'done', 'rejected')",
            name="ck_erasure_request_status_values",
        ),
        Index("ix_erasure_request_mobile_hash", "mobile_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    # 申请人手机号的 SHA256 摘要（只存摘要，不存手机号原文）。
    mobile_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    # pending 待处理 / done 已处理 / rejected 已拒绝。
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    # 拒绝原因：如“已签约会员的数据不在官网侧删除，由会员数据中台处理”。
    reason: Mapped[str | None] = mapped_column(String(512), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
