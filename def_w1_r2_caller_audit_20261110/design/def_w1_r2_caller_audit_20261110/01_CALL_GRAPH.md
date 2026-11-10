# 完整调用图（逐文件阅读源码追踪，不只是 grep）
```mermaid
flowchart TD
  subgraph START[启动 / 导入]
    IMP["import paper.account_isolation<br/>模块体: pin_official_identity() (L433)"]
  end
  subgraph JOBS[作业 / 脚本入口]
    J1["src/jobs/scout.py:83 · quant_auditor.py:31 · weekly_review.py:29<br/>morning_brief.py:150 · common/experiment_registry.py:42<br/>scripts/run_collectors, phase2/3*, nightly_quant_audit, data_quality_audit, run_core_strategies ..."]
    BP["src/jobs/builder_paper.py:64 init_db()<br/>:110-111 PaperEngine('us'/'crypto')"]
    SC["scripts/init_desk.py · paper_smoke.py · validate_paper_engine.py<br/>wpj_j1_negative_runner.py · wpk_intentional_double_fill_defect.py"]
    SCN["src/paper/scenarios.py:38/78 eng.submit()"]
  end
  INIT["common/db.py:201 init_db(path=DB_PATH)<br/>executescript(SCHEMA) → migrate_paper_idempotency → <b>migrate_account_isolation (L214)</b> → commit"]
  SEED["common/db.py:223 seed_paper_accounts(conn)<br/><b>migrate_account_isolation (L228)</b> → INSERT accounts"]
  ENG["paper/engine.py:55 PaperEngine.__init__<br/>get_conn → isolation_level=None → migrate_paper_idempotency → <b>migrate_account_isolation (L65)</b>"]
  ENS["paper/account_isolation.py:959 ensure_paper_account(conn)<br/>refuse_official_db → in_txn → <b>migrate_account_isolation (L971)</b> → INSERT account/event"]
  SUB["order_txn.py:554 submit_idempotent<br/>idempotency → <b>migrate (L556)</b> → partial_fills"]
  CAN["order_txn.py:930 cancel_remaining<br/>idempotency → <b>migrate (L937)</b> → partial_fills → BEGIN IMMEDIATE"]
  APF["order_txn.py:978 apply_fill_event<br/>idempotency → <b>migrate (L999)</b> → partial_fills → BEGIN IMMEDIATE"]
  CON["order_txn.py:1130 consistency_report<br/>idempotency → <b>migrate (L1133)</b> → partial_fills → recover_unapplied_fills"]
  EM["PaperEngine.submit / cancel_remaining / apply_fill_event / consistency (engine.py:230-310)"]
  REC["PaperEngine.recover → recover_unapplied_fills（不调用迁移）<br/>mark_to_market / _set_status（不调用迁移）"]
  MAI["migrate_account_isolation(conn)<br/>refuse_official_db → in_transaction 拒绝 → BEGIN IMMEDIATE → 锁内复核 → 迁移"]
  RO["refuse_official_db<br/>启动锁存 → 身份/路径/nlink/sidecar/fd 扫描"]
  MPI["idempotency.migrate_paper_idempotency<br/><b>无正式库检查；末尾无条件 conn.commit()</b>"]
  J1 --> INIT
  BP --> INIT
  BP --> ENG
  SC --> INIT
  SC --> SEED
  SC --> ENG
  SCN --> EM
  EM --> SUB & CAN & APF & CON
  INIT --> MPI
  ENG --> MPI
  SUB --> MPI
  CAN --> MPI
  APF --> MPI
  CON --> MPI
  INIT --> MAI
  SEED --> MAI
  ENG --> MAI
  ENS --> RO
  ENS --> MAI
  SUB --> MAI
  CAN --> MAI
  APF --> MAI
  CON --> MAI
  MAI --> RO
  IMP -.记录身份/锁存失败.-> RO
```
说明：
- 直接调用点 8 个：engine.py:65、db.py:214、db.py:228、order_txn.py:556/937/999/1133、account_isolation.py:971（ensure_paper_account；指令中称 create_account，代码中名为 ensure_paper_account，src/ 与 scripts/ 中无调用方，仅测试调用）。
- 启动路径：任何导入 paper.engine / paper.order_txn（顶层导入）或调用 init_db/seed_paper_accounts（函数内延迟导入）的进程都会执行模块体中的 pin_official_identity()。
- `init_db()` 不带参数时使用 `DB_PATH = DESK_ROOT/db/desk.sqlite`；在正式工作区中即正式库。
- `_finish_existing → recover_unapplied_fills`、`PaperEngine.recover`、`mark_to_market`、`_set_status`、`check_kill_switches` 不调用迁移（构造之后不再复核身份）。
