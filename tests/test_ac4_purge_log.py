"""AC4：每条匿名化在 site_pii_purge_log 中都有对应记录（测试通过）。

平台验收标准逐字：
4. 每条匿名化在 site_pii_purge_log 中都有对应记录（测试通过）
"""

from datetime import timedelta, timezone

from src.pii_retention.anonymize import anonymize_application, run_daily_purge
from src.pii_retention.models import SitePiiPurgeLog
from src.pii_retention.storage import ObjectStorageMock
from tests.conftest import NOW, make_application


def test_each_purge_writes_one_log_row(session):
    app = make_application(synced_ok=True, synced_at=NOW - timedelta(days=30))
    anonymize_application(app, ObjectStorageMock(), session, NOW)
    rows = session.query(SitePiiPurgeLog).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.subject_type == "site_application"
    assert str(row.subject_id) == str(app.id)
    assert row.fields == [
        "contact_name",
        "visitor_name",
        "mobile",
        "wechat_id",
        "mobile_hash",
        "attachments",
    ]
    assert row.purged_at.replace(tzinfo=timezone.utc) == NOW


def test_two_purges_write_two_log_rows(session):
    apps = [
        make_application(
            application_no="APP-2026-0001",
            synced_ok=True,
            synced_at=NOW - timedelta(days=30),
        ),
        make_application(
            application_no="APP-2026-0002",
            synced_ok=True,
            synced_at=NOW - timedelta(days=60),
        ),
    ]
    report = run_daily_purge(apps, ObjectStorageMock(), session, NOW)
    assert report["purged"] == 2
    assert len(report["log_ids"]) == 2
    rows = session.query(SitePiiPurgeLog).all()
    assert len(rows) == 2
    assert {str(r.subject_id) for r in rows} == {str(a.id) for a in apps}


def test_skipped_application_writes_no_log(session):
    app = make_application(synced_ok=True, synced_at=NOW - timedelta(days=5))
    report = run_daily_purge([app], ObjectStorageMock(), session, NOW)
    assert report["purged"] == 0
    rows = session.query(SitePiiPurgeLog).all()
    assert rows == []
