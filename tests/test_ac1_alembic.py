"""AC1（迁移）：alembic upgrade head 与 downgrade -1 均成功。

平台验收标准逐字（#3092 第 1 条是业务验收，本文件覆盖迁移往返）：
迁移本身须 upgrade / downgrade 往返成功，alembic check 零漂移。
"""

from sqlalchemy import create_engine, inspect

from tests.conftest import ROOT, run_alembic


def test_upgrade_head_then_check_zero_drift(db_path):
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"

    current = run_alembic("current", db_path=db_path)
    assert current.returncode == 0
    assert "0001" in current.stdout, f"alembic current 未见 0001：\n{current.stdout}"

    check = run_alembic("check", db_path=db_path)
    assert check.returncode == 0, f"alembic check 失败：\n{check.stdout}\n{check.stderr}"
    assert "No new upgrade operations detected." in check.stdout, (
        f"alembic check 未报零漂移：\n{check.stdout}\n{check.stderr}"
    )

    engine = create_engine(f"sqlite:///{db_path}")
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "site_pii_purge_log" in tables
    assert "site_privacy_erasure_request" in tables
    assert "alembic_version" in tables


def test_downgrade_minus_1_removes_both_tables(db_path):
    run_alembic("upgrade", "head", db_path=db_path)
    proc = run_alembic("downgrade", "-1", db_path=db_path)
    assert proc.returncode == 0, f"downgrade -1 失败：\n{proc.stdout}\n{proc.stderr}"

    engine = create_engine(f"sqlite:///{db_path}")
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    # 两张表都是本次迁移创建的，downgrade 是 upgrade 的精确逆操作，
    # 所以两张表都消失。
    assert "site_pii_purge_log" not in tables
    assert "site_privacy_erasure_request" not in tables


def test_upgrade_downgrade_upgrade_roundtrip(db_path):
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    proc = run_alembic("downgrade", "-1", db_path=db_path)
    assert proc.returncode == 0, f"downgrade -1 失败：\n{proc.stdout}\n{proc.stderr}"
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"二次 upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    check = run_alembic("check", db_path=db_path)
    assert check.returncode == 0
    assert "No new upgrade operations detected." in check.stdout
