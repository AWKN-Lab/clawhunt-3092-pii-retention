# 验收证据（#3092，S4-SITE-034）

任务：会员空间平台 · 个人信息保存期限执行：匿名化任务与删除申请处理。
样品仓：https://github.com/AWKN-Lab/clawhunt-3092-pii-retention（公开仓，main 分支）。

## 测试结果（全部实跑，Python 3.12.3，SQLAlchemy 2.1.9，Alembic 1.20.1，pytest 9.2.0，临时 SQLite）

- pytest：25 passed in 107.59s（`evidence/pytest-20261127.log`）
  - `test_ac1_alembic.py` 3 项：upgrade head + check 零漂移、downgrade -1 删两表、往返
  - `test_ac1_synced.py` 3 项：满 30 天匿名且 application_no 保留、29 天不处理、统计字段保留
  - `test_ac2_attachments.py` 3 项：附件从对象存储 mock 删除、无关对象不动、无附件也能匿名化
  - `test_ac3_sms.py` 3 项：错验证码拒绝且不建记录、正确验证码建 pending、未知手机号拒绝
  - `test_ac4_purge_log.py` 3 项：单条一留痕、两条两留痕、未命中不写留痕
  - `test_eligibility.py` 5 项：未同步满 12 个月、重复满 12 个月、未同步 11 个月不命中、到访过期满 12 个月、已签约会员永不命中
  - `test_erasure_resolve.py` 3 项：后台处理调用同一匿名化函数、已签约会员拒绝处理、重复处理拒绝
  - `test_frontend_entry.py` 2 项：/privacy 页含「申请删除我的信息」入口与 mobile / sms_code 字段、调用 POST /api/site/privacy/erasure-requests
- Alembic 验证：ALEMBIC VERIFY: PASS（`evidence/alembic-20261127.log`）
- 变异自证：MUTATION CHECK: PASS（`evidence/mutation-check-20261127.log`）
  - A 相：25 passed in 102.29s
  - B 相：删附件删除循环后，`test_ac2_attachments.py` 1 failed, 2 passed in 10.92s，变红的正是目标断言 `assert storage.exists("att/app-0001/id-card.pdf") is False`
  - C 相：25 passed in 96.27s
  - 迁移文件 SHA256 变异前后一致：`27919d655b47aab4102064a0f761a26d180e47373a42cb9bf34a33abe766bbff`
- 一键复跑：`bash setup.sh`，实测 SELFTEST: PASS（`evidence/selftest-setup-sh-20261127.log`）

## 实测修掉的问题

- SQLite 存 `DateTime(timezone=True)` 读回是 naive 时间，两处时间相等断言
  （`requested_at`、`purged_at`）初版失败；测试里补 tzinfo 再比，生产用
  PostgreSQL 不受此影响。实现本身未改。

## 未执行（诚实记录）

- PostgreSQL 16 实测、真实库迁移、真实对象存储删除、短信网关对接、
  S2-IAM 鉴权、内容管理员后台 HTTP 层、定时任务调度器配置：均未执行，
  须中标后在集成环境里补（见 README 已知限制）。
