"""整改设计 20261110 —— 第四阶段缺陷复现（只记录当前行为，非生产代码）。
必须放在第四阶段分支 6ca4125 的 `git archive` 临时副本中运行（复用其 tests/test_phase4_synthetic_stress.py 的合成库助手）。
只用临时 SQLite；绝不打开正式 desk.sqlite。test_cur_* 断言当前（有缺陷）的行为。"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
assert ROOT != Path("/workspace/quant-desk"), "复现脚本禁止在正式工作区运行"
sys.path.insert(0, str(ROOT / "src"))
_spec = importlib.util.spec_from_file_location("p4", ROOT / "tests/test_phase4_synthetic_stress.py")
P4 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P4)
from paper.order_txn import consistency_report, apply_fill_event  # noqa: E402
from paper.idempotency import IdempotencyConflict  # noqa: E402
from common.db import get_conn  # noqa: E402

INV = P4.INVARIANTS


def _acct_with_events(engs, n=3):
    for (m, a), e in engs.items():
        c = e.conn.execute("SELECT COUNT(*) c FROM paper_account_events WHERE market=? AND account_id=?", (m, a)).fetchone()["c"]
        if c >= n:
            return (m, a), e
    raise AssertionError("no account with enough events")


def _report_ok(db, key):
    e = P4._engines(db)[key]
    r = consistency_report(e)
    return all(r[x] for x in INV) and not r.get("duplicate_keys"), r


# ---------------------------------------------------------------- P4-F2
def test_cur_f2_non_tip_order_hash_tamper_undetected(tmp_path):
    db, engs = P4._populated(tmp_path)
    k, e = next((k, e) for k, e in engs.items() if len(P4._hashed_orders(e)) >= 2)
    old = P4._hashed_orders(e)[-1]["id"]
    c = sqlite3.connect(db); P4._drop_triggers(c, "paper_orders")
    c.execute("UPDATE paper_orders SET ledger_hash=? WHERE id=?", ("e" * 64, old)); c.commit(); c.close()
    ok, _ = _report_ok(db, k)
    assert ok                      # 当前：检不出


@pytest.mark.parametrize("mode", ["modify_middle", "delete_middle", "duplicate_middle", "swap_order"])
def test_cur_f2_account_event_chain_tamper_undetected_by_report(tmp_path, mode):
    db, engs = P4._populated(tmp_path)
    (m, a), e = _acct_with_events(engs)
    ids = [r["id"] for r in e.conn.execute("SELECT id FROM paper_account_events WHERE market=? AND account_id=? ORDER BY id", (m, a))]
    mid = ids[len(ids) // 2]
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row; P4._drop_triggers(c, "paper_account_events")
    if mode == "modify_middle":
        c.execute("UPDATE paper_account_events SET cash_delta=cash_delta+1 WHERE id=?", (mid,))
    elif mode == "delete_middle":
        c.execute("DELETE FROM paper_account_events WHERE id=?", (mid,))
    elif mode == "duplicate_middle":
        cols = [r[1] for r in c.execute("PRAGMA table_info(paper_account_events)") if r[1] != "id"]
        c.execute(f"INSERT INTO paper_account_events ({','.join(cols)}) SELECT {','.join(cols)} FROM paper_account_events WHERE id=?", (mid,))
    else:
        r1, r2 = [dict(x) for x in c.execute("SELECT * FROM paper_account_events WHERE id IN (?,?) ORDER BY id", (ids[0], ids[1]))]
        for src, dst in ((r1, r2["id"]), (r2, r1["id"])):
            c.execute("UPDATE paper_account_events SET event_type=?, cash_delta=?, reserved_delta=?, cash_after=?, reserved_after=?, prev_hash=?, event_hash=?, order_id=? WHERE id=?",
                      (src["event_type"], src["cash_delta"], src["reserved_delta"], src["cash_after"], src["reserved_after"], src["prev_hash"], src["event_hash"], src["order_id"], dst))
    c.commit(); c.close()
    ok, r = _report_ok(db, (m, a))
    assert ok, r                                     # 当前：生产一致性报告不检查账户事件链
    cc = get_conn(db)
    assert P4._verify_account_event_chain(cc, m, a)[0] is False   # 测试侧独立校验器能检出
    cc.close()


def test_cur_f2_independent_verifier_only_in_tests():
    src = (ROOT / "src/paper/order_txn.py").read_text()
    assert "paper_account_events" not in src.split("def consistency_report", 1)[1]   # 生产检查没有读账户事件链


# ---------------------------------------------------------------- P4-F1
def test_cur_f1_resubmit_partially_filled_creates_new_sim_fill(tmp_path):
    db = P4._fresh_db(tmp_path)
    e = P4.PaperEngine("us", db_path=db, account_id="us_a")
    e.test_hooks = {"sim": "partial", "partial_frac": 0.4}
    e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1")
    n1 = P4._snap(e)["n_fills"]; f1 = float(P4._order_row(e, "P1")["filled_qty"])
    e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1")       # 同 coid、同内容的重复 submit
    e.test_hooks = {}
    n2 = P4._snap(e)["n_fills"]; f2 = float(P4._order_row(e, "P1")["filled_qty"])
    assert n2 == n1 + 1 and f2 > f1                     # 当前：隐式触发新的模拟成交（非纯幂等重放）
    assert P4._snap(e)["n_orders"] == 1 and f2 <= 2.0 + 1e-9


def test_cur_f1_same_coid_different_content_conflicts(tmp_path):
    db = P4._fresh_db(tmp_path)
    e = P4.PaperEngine("us", db_path=db, account_id="us_a")
    e.test_hooks = {"sim": "partial", "partial_frac": 0.4}
    e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1")
    with pytest.raises(IdempotencyConflict):
        e.submit("NVDA", "buy", 3.0, fill_price=100.0, client_order_id="P1")   # 已满足目标语义


def test_cur_f1_fill_event_id_reuse_with_different_content_rejected(tmp_path):
    db = P4._fresh_db(tmp_path)
    e = P4.PaperEngine("us", db_path=db, account_id="us_a")
    e.test_hooks = {"sim": "partial", "partial_frac": 0.4}
    e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1"); e.test_hooks = {}
    apply_fill_event(e, fill_event_id="X1", qty=0.1, fill_price=100.0, client_order_id="P1", account_id="us_a")
    with pytest.raises(Exception) as ei:
        apply_fill_event(e, fill_event_id="X1", qty=0.2, fill_price=100.0, client_order_id="P1", account_id="us_a")
    assert "different" in str(ei.value) or "conflict" in type(ei.value).__name__.lower()   # 已满足目标语义
