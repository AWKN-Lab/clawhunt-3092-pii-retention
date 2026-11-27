"""pytest 配置：仓根进 sys.path；Alembic 与临时 SQLite 夹具。

每个测试用全新的临时 SQLite 文件：先 ``alembic upgrade head`` 建库，
再用 SQLAlchemy 会话操作；结束时关闭连接并删除文件。
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.pii_retention.anonymize import SiteApplication  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(ROOT, "migrations", "alembic.ini")

# 虚构数据：固定 UUID、编号、手机号与时间，不含任何真实客户信息。
ORG_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
SITE_A = uuid.UUID("33333333-3333-4333-8333-333333333333")
NOW = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)
MOBILE = "13800000001"
MOBILE_HASH = "a" * 64


def run_alembic(*args: str, db_path: str) -> subprocess.CompletedProcess:
    """在仓根跑 alembic CLI，数据库指向临时 SQLite 文件。返回 CompletedProcess。"""
    env = dict(os.environ, ALEMBIC_SQL_URL=f"sqlite:///{db_path}")
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", ALEMBIC_INI, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def make_application(
    app_id: uuid.UUID | None = None,
    application_no: str = "APP-2026-0001",
    contact_name: str = "虚构联系人",
    visitor_name: str = "虚构访客",
    mobile: str = MOBILE,
    wechat_id: str = "wxid_fictional_001",
    mobile_hash: str = MOBILE_HASH,
    industry: str = "虚构产业",
    source: str = "官网",
    submitted_at: datetime = datetime(2026, 1, 10, 9, 0, 0, tzinfo=timezone.utc),
    synced_at: datetime | None = None,
    synced_ok: bool = False,
    is_duplicate: bool = False,
    visit_date=None,
    attachments: list[str] | None = None,
    is_signed_member: bool = False,
) -> SiteApplication:
    """一条虚构申请 / 预约副本行。编号、姓名、手机号均为虚构值。"""
    return SiteApplication(
        id=app_id or uuid.uuid4(),
        org_id=ORG_A,
        site_id=SITE_A,
        application_no=application_no,
        contact_name=contact_name,
        visitor_name=visitor_name,
        mobile=mobile,
        wechat_id=wechat_id,
        mobile_hash=mobile_hash,
        industry=industry,
        source=source,
        submitted_at=submitted_at,
        synced_at=synced_at,
        synced_ok=synced_ok,
        is_duplicate=is_duplicate,
        visit_date=visit_date,
        attachments=list(attachments or []),
        is_signed_member=is_signed_member,
    )


@pytest.fixture()
def db_path(tmp_path):
    """全新临时 SQLite 文件路径（文件本身由 alembic 创建）。"""
    return str(tmp_path / "test-3092.db")


@pytest.fixture()
def upgraded_db(db_path):
    """upgrade head 后的数据库路径。"""
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"alembic upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    yield db_path
    run_alembic("downgrade", "base", db_path=db_path)


@pytest.fixture()
def session(upgraded_db):
    """SQLAlchemy 会话（purge log 与删除申请表所在库）。"""
    engine = create_engine(f"sqlite:///{upgraded_db}")
    sess = Session(engine)
    yield sess
    sess.close()
    engine.dispose()
