"""删除申请后台处理：调用同一匿名化函数；已签约会员拒绝处理。

任务描述逐字：后台接口供内容管理员处理，处理时调用同一匿名化函数；
已签约会员的数据不在官网侧删除，回复说明由会员数据中台处理。
"""

from datetime import timedelta

import pytest

from src.pii_retention.anonymize import ANONYMIZED_NAME
from src.pii_retention.erasure import (
    SIGNED_MEMBER_REASON,
    StubSmsVerifier,
    resolve_erasure_request,
    submit_erasure_request,
)
from src.pii_retention.models import SitePiiPurgeLog
from src.pii_retention.storage import ObjectStorageMock
from tests.conftest import MOBILE, NOW, ORG_A, SITE_A, make_application


def _pending_request(session):
    verifier = StubSmsVerifier({MOBILE: "123456"})
    return submit_erasure_request(
        session, MOBILE, "123456", verifier, ORG_A, SITE_A, NOW
    )


def test_resolve_calls_same_anonymize_function(session):
    row = _pending_request(session)
    app = make_application(synced_ok=True, synced_at=NOW - timedelta(days=10))
    storage = ObjectStorageMock()
    storage.put("att/app-0001/id-card.pdf", b"fake-id-card")
    app.attachments = ["att/app-0001/id-card.pdf"]
    resolved = resolve_erasure_request(
        session, row.id, app, storage, NOW, admin="内容管理员"
    )
    assert resolved.status == "done"
    assert resolved.resolved_by == "内容管理员"
    assert app.contact_name == ANONYMIZED_NAME
    assert app.mobile == ""
    assert storage.exists("att/app-0001/id-card.pdf") is False
    logs = session.query(SitePiiPurgeLog).all()
    assert len(logs) == 1
    assert str(logs[0].subject_id) == str(app.id)


def test_resolve_signed_member_rejected_without_purge(session):
    row = _pending_request(session)
    app = make_application(is_signed_member=True)
    storage = ObjectStorageMock()
    resolved = resolve_erasure_request(
        session, row.id, app, storage, NOW, admin="内容管理员"
    )
    assert resolved.status == "rejected"
    assert resolved.reason == SIGNED_MEMBER_REASON
    assert app.contact_name == "虚构联系人"
    assert app.mobile == MOBILE
    assert session.query(SitePiiPurgeLog).all() == []


def test_resolve_twice_rejected(session):
    row = _pending_request(session)
    app = make_application()
    storage = ObjectStorageMock()
    resolve_erasure_request(session, row.id, app, storage, NOW, admin="内容管理员")
    with pytest.raises(ValueError, match="已处理"):
        resolve_erasure_request(
            session, row.id, app, storage, NOW, admin="内容管理员"
        )
