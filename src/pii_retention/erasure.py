"""个人信息删除申请：提交与后台处理（#3092 其二）。

任务描述逐字要点（S4-SITE-034）：
- /privacy 页面提供「申请删除我的信息」入口，填写手机号并通过短信
  验证码验证后调用 POST /api/site/privacy/erasure-requests，生成待处理
  记录（状态 pending/done/rejected）。
- 后台接口 GET /api/site-admin/privacy/erasure-requests 与
  POST /api/site-admin/privacy/erasure-requests/{id}/resolve 供内容
  管理员处理，处理时调用同一匿名化函数。
- 已签约会员的数据不在官网侧删除，回复说明由会员数据中台处理。

短信验证本身由短信网关提供（外部服务，本单只定义接口）；本模块的
StubSmsVerifier 只供测试。申请表只存 mobile_hash，不存手机号原文。
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from .anonymize import SiteApplication, anonymize_application
from .models import PrivacyErasureRequest
from .storage import ObjectStorageMock

#: 已签约会员删除申请的拒绝原因（任务描述逐字）。
SIGNED_MEMBER_REASON = "已签约会员的数据不在官网侧删除，由会员数据中台处理"


class SmsVerifier(Protocol):
    """短信验证码验证接口（由短信网关实现）。"""

    def verify(self, mobile: str, sms_code: str) -> bool: ...


class StubSmsVerifier:
    """测试用短信验证器：只有登记过的 (手机号, 验证码) 才算通过。"""

    def __init__(self, valid: dict[str, str] | None = None) -> None:
        self._valid = dict(valid or {})

    def verify(self, mobile: str, sms_code: str) -> bool:
        return self._valid.get(mobile) == sms_code


def hash_mobile(mobile: str) -> str:
    """手机号 SHA256 摘要（申请表只存摘要）。"""
    return hashlib.sha256(mobile.encode("utf-8")).hexdigest()


def submit_erasure_request(
    session: Session,
    mobile: str,
    sms_code: str,
    verifier: SmsVerifier,
    org_id: uuid.UUID,
    site_id: uuid.UUID,
    now: datetime,
    actor: str = "site-privacy",
) -> PrivacyErasureRequest:
    """提交删除申请：短信验证未通过直接拒绝，不建记录。

    对应接口 POST /api/site/privacy/erasure-requests。
    """
    if not verifier.verify(mobile, sms_code):
        raise ValueError("短信验证未通过，删除申请提交被拒绝")
    row = PrivacyErasureRequest(
        org_id=org_id,
        site_id=site_id,
        mobile_hash=hash_mobile(mobile),
        status="pending",
        requested_at=now,
        created_by=actor,
    )
    session.add(row)
    session.commit()
    return row


def resolve_erasure_request(
    session: Session,
    request_id: uuid.UUID,
    application: SiteApplication,
    storage: ObjectStorageMock,
    now: datetime,
    admin: str,
) -> PrivacyErasureRequest:
    """后台处理删除申请：调用同一匿名化函数；已签约会员拒绝处理。

    对应接口 POST /api/site-admin/privacy/erasure-requests/{id}/resolve。
    """
    row = session.get(PrivacyErasureRequest, request_id)
    if row is None:
        raise ValueError("删除申请不存在")
    if row.status != "pending":
        raise ValueError("删除申请已处理，不可重复处理")
    if application.is_signed_member:
        row.status = "rejected"
        row.reason = SIGNED_MEMBER_REASON
        row.resolved_at = now
        row.resolved_by = admin
        session.commit()
        return row
    anonymize_application(application, storage, session, now, actor=admin)
    row.status = "done"
    row.resolved_at = now
    row.resolved_by = admin
    session.commit()
    return row
