# 迁移说明

- 只有一条迁移：`versions/0001_create_pii_tables.py`，新建 2 张表
  `site_pii_purge_log` 与 `site_privacy_erasure_request`。
- DDL 与 `src/pii_retention/models.py` 逐字一致；`alembic check` 用模型
  metadata 做真比对，零漂移才算通过。
- 验证只在临时 SQLite 上跑（`scripts/verify_alembic.py`），不连真实库；
  PostgreSQL 16 实测在中标后集成环境里补。
- 申请表本身属于 S4-SITE-030 / S4-SITE-031 模块，本单不建表、不改表。
