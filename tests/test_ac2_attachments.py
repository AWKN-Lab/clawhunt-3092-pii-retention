"""AC2：匿名化后附件在对象存储 mock 中已被删除（测试通过）。

平台验收标准逐字：
2. 匿名化后附件在对象存储 mock 中已被删除（测试通过）
"""

from datetime import timedelta

from src.pii_retention.anonymize import anonymize_application
from src.pii_retention.storage import ObjectStorageMock
from tests.conftest import NOW, make_application


def _synced_app():
    return make_application(
        synced_ok=True,
        synced_at=NOW - timedelta(days=31),
        attachments=["att/app-0001/id-card.pdf", "att/app-0001/license.pdf"],
    )


def test_attachments_deleted_from_storage_mock(session):
    app = _synced_app()
    storage = ObjectStorageMock()
    storage.put("att/app-0001/id-card.pdf", b"fake-id-card")
    storage.put("att/app-0001/license.pdf", b"fake-license")
    anonymize_application(app, storage, session, NOW)
    assert storage.exists("att/app-0001/id-card.pdf") is False
    assert storage.exists("att/app-0001/license.pdf") is False
    assert storage.get("att/app-0001/id-card.pdf") is None
    assert app.attachments == []


def test_unrelated_objects_untouched(session):
    app = _synced_app()
    storage = ObjectStorageMock()
    storage.put("att/app-0001/id-card.pdf", b"fake-id-card")
    storage.put("att/app-0002/other.pdf", b"other-application")
    anonymize_application(app, storage, session, NOW)
    assert storage.exists("att/app-0002/other.pdf") is True
    assert storage.get("att/app-0002/other.pdf") == b"other-application"


def test_no_attachments_still_purges(session):
    app = make_application(synced_ok=True, synced_at=NOW - timedelta(days=31))
    storage = ObjectStorageMock()
    anonymize_application(app, storage, session, NOW)
    assert app.mobile == ""
    assert app.attachments == []
