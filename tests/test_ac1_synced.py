"""AC1：已同步满 30 天的申请经任务处理后，联系人与手机号已匿名，application_no 保留（测试通过）。

平台验收标准逐字：
1. 已同步满 30 天的申请经任务处理后，联系人与手机号已匿名，application_no 保留（测试通过）
"""

from datetime import datetime, timedelta, timezone

from src.pii_retention.anonymize import (
    ANONYMIZED_NAME,
    anonymize_application,
    is_eligible,
    run_daily_purge,
)
from src.pii_retention.storage import ObjectStorageMock
from tests.conftest import NOW, make_application


def test_synced_30_days_is_anonymized(session):
    app = make_application(
        synced_ok=True,
        synced_at=NOW - timedelta(days=30),
        submitted_at=datetime(2026, 10, 1, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is True
    storage = ObjectStorageMock()
    anonymize_application(app, storage, session, NOW)
    assert app.contact_name == ANONYMIZED_NAME
    assert app.visitor_name == ANONYMIZED_NAME
    assert app.mobile == ""
    assert app.wechat_id == ""
    assert app.mobile_hash != "a" * 64
    assert len(app.mobile_hash) == 32
    assert app.application_no == "APP-2026-0001"


def test_synced_29_days_is_not_purged(session):
    app = make_application(
        synced_ok=True,
        synced_at=NOW - timedelta(days=29),
        submitted_at=datetime(2026, 10, 1, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is False
    report = run_daily_purge([app], ObjectStorageMock(), session, NOW)
    assert report["purged"] == 0
    assert report["skipped"] == 1
    assert app.contact_name == "虚构联系人"
    assert app.mobile == "13800000001"


def test_stats_fields_retained_after_purge(session):
    app = make_application(
        synced_ok=True,
        synced_at=NOW - timedelta(days=45),
        submitted_at=datetime(2026, 10, 1, 9, 0, 0, tzinfo=timezone.utc),
        industry="虚构产业",
        source="官网",
    )
    storage = ObjectStorageMock()
    anonymize_application(app, storage, session, NOW)
    assert app.application_no == "APP-2026-0001"
    assert app.industry == "虚构产业"
    assert app.source == "官网"
    assert app.submitted_at == datetime(2026, 10, 1, 9, 0, 0, tzinfo=timezone.utc)
    assert app.synced_at == NOW - timedelta(days=45)
