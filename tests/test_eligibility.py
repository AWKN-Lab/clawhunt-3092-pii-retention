"""其余保留期限规则（任务描述逐字）：未同步 / 重复满 12 个月、到访过期满
12 个月的预约也要匿名化；已签约会员官网侧不删除。
"""

from datetime import date, datetime, timezone

from src.pii_retention.anonymize import is_eligible, run_daily_purge
from src.pii_retention.storage import ObjectStorageMock
from tests.conftest import NOW, make_application


def test_unsynced_12_months_is_eligible():
    app = make_application(
        synced_ok=False,
        synced_at=None,
        submitted_at=datetime(2025, 11, 1, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is True


def test_duplicate_12_months_is_eligible():
    app = make_application(
        synced_ok=False,
        is_duplicate=True,
        submitted_at=datetime(2025, 10, 1, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is True


def test_unsynced_11_months_is_not_eligible():
    app = make_application(
        synced_ok=False,
        submitted_at=datetime(2025, 12, 20, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is False


def test_visit_date_over_12_months_is_eligible():
    app = make_application(
        visit_date=date(2025, 10, 15),
        submitted_at=datetime(2025, 10, 1, 9, 0, 0, tzinfo=timezone.utc),
    )
    assert is_eligible(app, NOW) is True


def test_signed_member_never_purged_by_daily_task(session):
    app = make_application(
        synced_ok=True,
        synced_at=NOW.replace(year=2026, month=1, day=1),
        is_signed_member=True,
    )
    assert is_eligible(app, NOW) is False
    report = run_daily_purge([app], ObjectStorageMock(), session, NOW)
    assert report["purged"] == 0
    assert app.contact_name == "虚构联系人"
