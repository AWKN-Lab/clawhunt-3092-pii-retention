"""create site_pii_purge_log + site_privacy_erasure_request

Revision ID: 0001
Revises:
Create Date: 2026-11-27

任务编码：S4-SITE-034。对应平台验收标准（#3092，逐字）：
1. 已同步满 30 天的申请经任务处理后，联系人与手机号已匿名，application_no 保留（测试通过）
2. 匿名化后附件在对象存储 mock 中已被删除（测试通过）
3. 未通过短信验证的删除申请提交被拒绝（测试通过）
4. 每条匿名化在 site_pii_purge_log 中都有对应记录（测试通过）

DDL 与 src/pii_retention/models.py 的定义逐字一致，alembic check
用模型 metadata 做真比对。两张表都是本次迁移创建的，downgrade
是 upgrade 的精确逆操作。
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "site_pii_purge_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("subject_type", sa.String(length=64), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("purged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_purge_log_subject",
        "site_pii_purge_log",
        ["subject_type", "subject_id"],
    )
    op.create_table(
        "site_privacy_erasure_request",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("mobile_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'done', 'rejected')",
            name="ck_erasure_request_status_values",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_erasure_request_mobile_hash",
        "site_privacy_erasure_request",
        ["mobile_hash"],
    )


def downgrade() -> None:
    # downgrade 是 upgrade 的精确逆操作：两张表都是本次迁移创建的。
    op.drop_index("ix_erasure_request_mobile_hash", table_name="site_privacy_erasure_request")
    op.drop_table("site_privacy_erasure_request")
    op.drop_index("ix_purge_log_subject", table_name="site_pii_purge_log")
    op.drop_table("site_pii_purge_log")
