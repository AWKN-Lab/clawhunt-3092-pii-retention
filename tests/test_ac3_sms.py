"""AC3：未通过短信验证的删除申请提交被拒绝（测试通过）。

平台验收标准逐字：
3. 未通过短信验证的删除申请提交被拒绝（测试通过）
"""

import pytest
from datetime import timezone

from src.pii_retention.erasure import StubSmsVerifier, submit_erasure_request
from src.pii_retention.models import PrivacyErasureRequest
from tests.conftest import MOBILE, NOW, ORG_A, SITE_A


def test_unverified_submission_rejected(session):
    verifier = StubSmsVerifier({MOBILE: "123456"})
    with pytest.raises(ValueError, match="短信验证未通过"):
        submit_erasure_request(
            session, MOBILE, "000000", verifier, ORG_A, SITE_A, NOW
        )
    rows = session.query(PrivacyErasureRequest).all()
    assert rows == []


def test_verified_submission_creates_pending(session):
    verifier = StubSmsVerifier({MOBILE: "123456"})
    row = submit_erasure_request(
        session, MOBILE, "123456", verifier, ORG_A, SITE_A, NOW
    )
    assert row.status == "pending"
    assert row.mobile_hash != MOBILE
    assert len(row.mobile_hash) == 64
    # SQLite 存 DateTime(timezone=True) 读回是 naive 时间，补 tzinfo 再比。
    assert row.requested_at.replace(tzinfo=timezone.utc) == NOW


def test_unknown_mobile_rejected(session):
    verifier = StubSmsVerifier({MOBILE: "123456"})
    with pytest.raises(ValueError, match="短信验证未通过"):
        submit_erasure_request(
            session, "13900000002", "123456", verifier, ORG_A, SITE_A, NOW
        )
    rows = session.query(PrivacyErasureRequest).all()
    assert rows == []
