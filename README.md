# 会员空间平台 · 个人信息保存期限执行：匿名化任务与删除申请处理

ClawHunt #3092，任务编码 S4-SITE-034。最小可验证样品：每日定时任务按
数据最小化原则清理官网侧副本（匿名化函数），加上个人信息删除申请的
提交接口与后台处理（调用同一匿名化函数），以及 2 张表的迁移。

## 一键复跑

```bash
bash setup.sh
```

自测三步：Alembic 验证（临时 SQLite：upgrade / check / downgrade /
upgrade）→ pytest 全量 → MANIFEST 核验。任一步失败即退出非零。
实测：`SELFTEST: PASS`（见 `evidence/selftest-setup-sh-20261127.log`）。

依赖：Python >= 3.11，SQLAlchemy 2.1.9，Alembic 1.20.1，pytest 9.2.0
（见 `requirements.txt`）。setup.sh 找不到能 import pytest 的解释器时
会建本地 `.venv` 并安装依赖；`.venv` 不进仓。

## 交付物

- 匿名化函数与每日定时任务：`src/pii_retention/anonymize.py`
  （`anonymize_application`、`is_eligible`、`run_daily_purge`）、
  `src/pii_retention/scheduler.py`（`run_daily_purge_job`）
- 删除申请接口与前端入口：`src/pii_retention/erasure.py`
  （`submit_erasure_request`、`resolve_erasure_request`）、
  `web/privacy.html`（/privacy 页「申请删除我的信息」入口）
- 2 张表的迁移：`migrations/versions/0001_create_pii_tables.py`
  （`site_pii_purge_log`、`site_privacy_erasure_request`）
- 模型：`src/pii_retention/models.py`
- 对象存储 mock：`src/pii_retention/storage.py`
  （只用于测试与本地验证，不连真实对象存储）
- 测试：`tests/`，25 项，全部实跑通过
- 验收证据：`ACCEPTANCE-EVIDENCE.md`、`evidence/`（原始日志）

## 保留期限规则（任务描述逐字）

每日定时任务清理官网侧副本的三类：

1. 已同步到招商线索池满 30 天的入会申请（线索池中的数据由招商模块
   按其规则管理）；
2. 未同步成功或判为重复且提交满 12 个月的申请；
3. 到访日期已过 12 个月的预约。

处理方式：联系人与访客姓名替换为「已匿名」，mobile 与 wechat_id
置空，mobile_hash 改为随机值，附件从对象存储删除；保留编号、产业
方向、来源、时间等统计字段；每条写入 `site_pii_purge_log`
（subject_type、subject_id、fields、purged_at）。

已签约会员的数据不在官网侧删除，由会员数据中台处理：每日任务永不
命中已签约会员；删除申请后台处理时，已签约会员记为 rejected，原因
为「已签约会员的数据不在官网侧删除，由会员数据中台处理」。

## 接口

| 接口 | 说明 |
|---|---|
| `POST /api/site/privacy/erasure-requests` | 提交删除申请：填手机号 + 短信验证码，验证通过后生成 pending 记录；只存 mobile_hash，不存手机号原文 |
| `GET /api/site-admin/privacy/erasure-requests` | 后台列表（内容管理员；本样品只实现模型与处理函数，管理端 HTTP 层由 S2-IAM 鉴权后挂接） |
| `POST /api/site-admin/privacy/erasure-requests/{id}/resolve` | 后台处理：调用同一匿名化函数；已签约会员拒绝处理 |

短信验证本身由短信网关提供（外部服务）；本样品的 `StubSmsVerifier`
只供测试。前端入口见 `web/privacy.html`。

## 验收标准逐条对照

平台验收标准逐字（#3092，4 条）：

1. 已同步满 30 天的申请经任务处理后，联系人与手机号已匿名，application_no 保留（测试通过）—— `tests/test_ac1_synced.py` 3 项：满 30 天匿名且编号保留；29 天不处理；统计字段保留。
2. 匿名化后附件在对象存储 mock 中已被删除（测试通过）—— `tests/test_ac2_attachments.py` 3 项：两附件均删；无关对象不动；无附件也能匿名化。
3. 未通过短信验证的删除申请提交被拒绝（测试通过）—— `tests/test_ac3_sms.py` 3 项：错验证码拒绝且不建记录；正确验证码建 pending 记录；未知手机号拒绝。
4. 每条匿名化在 site_pii_purge_log 中都有对应记录（测试通过）—— `tests/test_ac4_purge_log.py` 3 项：单条一留痕且字段齐全；两条两留痕；未命中不写留痕。

其余测试：迁移往返 3 项（`tests/test_ac1_alembic.py`）、保留期限
另两类与已签约会员排除 5 项（`tests/test_eligibility.py`）、后台处理
3 项（`tests/test_erasure_resolve.py`，含“调用同一匿名化函数”与
“已签约会员拒绝处理”）、前端入口 2 项（`tests/test_frontend_entry.py`）。

## 测试结果（全部实跑）

- pytest：25 passed in 107.59s（见 `evidence/pytest-20261127.log`）
- Alembic 验证：ALEMBIC VERIFY: PASS（upgrade head、alembic check 两次
  均报 `No new upgrade operations detected.`、downgrade -1、二次 upgrade
  head；见 `evidence/alembic-20261127.log`）
- 变异自证：MUTATION CHECK: PASS（A 相 25 passed in 102.29s；B 相删
  附件删除循环后 `test_ac2_attachments.py` 1 failed, 2 passed in 10.92s，
  变红的正是目标断言 `assert storage.exists(...) is False`；C 相
  25 passed in 96.27s；迁移文件 SHA256 变异前后一致
  `27919d655b47aab4102064a0f761a26d180e47373a42cb9bf34a33abe766bbff`；
  见 `evidence/mutation-check-20261127.log`）
- MANIFEST：除 MANIFEST 自身与自测输出日志外全部文件 SHA256 核验通过
  （`bash setup.sh` 第 3/3 步）

## 已知限制与未覆盖项（诚实记录）

- 验证只在临时 SQLite 上跑，未在 PostgreSQL 16 上跑过；PostgreSQL
  实测、真实库迁移须中标后在集成环境里补。SQLite 存
  `DateTime(timezone=True)` 读回是 naive 时间，测试里补 tzinfo 再比
  （生产用 PostgreSQL 不受此影响）。
- 申请表本身属于 S4-SITE-030 / S4-SITE-031 模块，本单不建表、不改表；
  匿名化函数操作的是该表行的内存表示（`SiteApplication`），落库到
  真实申请表须中标后按真实 schema 对接。
- 对象存储 mock 只用于测试；生产附件删除须接真实对象存储客户端，
  删除失败须重试并记 purge log 的异常分支（本样品未实现重试）。
- 短信网关、S2-IAM 身份与角色、内容管理员后台 HTTP 层不在本单范围：
  本样品提供验证接口（`SmsVerifier`）、处理函数与前端入口静态页，
  中标后按 S2-IAM 接口桩或 mock 对接。
- 每日定时任务的调度器（APScheduler / Celery beat / cron）由部署方
  配置，本样品只提供 `run_daily_purge_job` 入口与汇总报告。
- 只用虚构测试数据，交付物不出现客户名称与任何真实个人信息。
