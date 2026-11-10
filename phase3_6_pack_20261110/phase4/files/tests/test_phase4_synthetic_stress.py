"""Phase 4 / P4-B6 — 合成压力测试（仅合成数据、仅临时 SQLite）。

覆盖：
  S1 账户隔离：两市场 × 两账户的随机合成事件流，任一账户的操作不改变其他账户。
  S2 订单幂等：整条事件流原样重放、成交事件乱序重放 → 现金/持仓/账本 tip/成交数完全不变。
  S3 事件完整性：篡改成交价格、删除成交行、篡改账本哈希 → 一致性报告必须检出。
  S4 崩溃恢复：在“成交已持久化、现金未应用”处模拟崩溃 → 恢复后一致且不重复记账。
  S5 反证：关闭成交事件去重（monkeypatch）后，同一检查器必须报告不一致（证明检查器有效）。
  S6 正式库防护：is_official_desk_db 识别正式库路径；本模块前后正式库 sha256/mtime 不变（只读哈希）。

绝不打开正式 desk.sqlite 做 SQL；只对其文件做只读哈希。所有数据为合成，不代表任何真实市场成交。
"""
from __future__ import annotations

import hashlib
import math  # noqa: F401
import random
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common.db import get_conn, init_db, seed_paper_accounts  # noqa: E402
from paper import order_txn as OT  # noqa: E402
from paper import partial_fills as PF  # noqa: E402
from paper.account_isolation import OFFICIAL_DESK_DB, ensure_paper_account, is_official_desk_db  # noqa: E402
from paper.engine import PaperEngine  # noqa: E402
from paper.idempotency import GENESIS_HASH, PARTIALLY_FILLED, TERMINAL_NO_RESUBMIT, IdempotencyConflict, SimulatedCrash, ledger_hash  # noqa: E402
from paper.order_txn import apply_fill_event, consistency_report  # noqa: E402

SEEDS = [11, 23, 47]
ACCOUNTS = {"us": ["us_a", "us_b"], "crypto": ["cr_a", "cr_b"]}
SYMBOLS = {"us": ["SPY", "QQQ", "MSFT", "NVDA"], "crypto": ["BTC", "ETH", "BNB"]}
PRICE = {"SPY": 500.0, "QQQ": 400.0, "MSFT": 300.0, "NVDA": 100.0, "BTC": 50000.0, "ETH": 3000.0, "BNB": 500.0}


def _formal_fingerprint():
    p = OFFICIAL_DESK_DB
    if not p.exists():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns


@pytest.fixture(scope="module", autouse=True)
def formal_db_untouched():
    before = _formal_fingerprint()
    yield
    assert _formal_fingerprint() == before, "正式 desk.sqlite 在测试期间发生变化"


def _fresh_db(tmp_path: Path) -> Path:
    db = tmp_path / "synthetic_phase4.sqlite"
    assert not is_official_desk_db(db)
    init_db(db)
    conn = get_conn(db)
    seed_paper_accounts(conn, 10000, 10000)
    for m, accts in ACCOUNTS.items():
        for a in accts:
            ensure_paper_account(conn, m, a, 10000)
    conn.commit()
    conn.close()
    return db


def _engines(db: Path) -> dict:
    return {(m, a): PaperEngine(m, db_path=db, account_id=a) for m, accts in ACCOUNTS.items() for a in accts}


def _gen_stream(seed: int, n: int = 60) -> list[dict]:
    """合成事件流：submit(full/partial/reject/cancel) + 后续 fill 事件 + 重复提交。"""
    rnd = random.Random(seed)
    ev: list[dict] = []
    for i in range(n):
        m = rnd.choice(["us", "crypto"])
        a = rnd.choice(ACCOUNTS[m])
        sym = rnd.choice(SYMBOLS[m])
        px = PRICE[sym] * (1 + rnd.uniform(-0.01, 0.01))
        qty = round(rnd.uniform(0.5, 3.0) * (100.0 / PRICE[sym]), 6)  # 名义金额约 $50–$300，避免合成流耗尽 $10,000
        mode = rnd.choice(["full", "partial", "partial", "reject", "cancel"])
        coid = f"S{seed}-{i}"
        ev.append({"kind": "submit", "m": m, "a": a, "sym": sym, "qty": qty, "px": round(px, 4), "mode": mode, "coid": coid})
        if mode == "partial":
            k = rnd.randint(1, 3)
            each = int(qty * 0.6 * 0.999 / k * 1e6) / 1e6  # 向下取整，保证不超过剩余数量（超量会被 FillOversizeError 正确拒绝）
            for j in range(k):
                ev.append({"kind": "fill", "m": m, "a": a, "coid": coid, "fid": f"{coid}-F{j}", "qty": each, "px": round(px, 4)})
        if rnd.random() < 0.25:
            ev.append(dict(ev[-1 if mode != "partial" else -(k + 1)]))  # 重复事件
    return ev


def _apply(engs: dict, ev: dict, per_event_check=None) -> None:
    e = engs[(ev["m"], ev["a"])]
    before = {k: _snap(v) for k, v in engs.items()} if per_event_check else None
    if ev["kind"] == "submit":
        e.test_hooks = {"sim": "partial", "partial_frac": 0.4} if ev["mode"] == "partial" else ({"sim": ev["mode"]} if ev["mode"] in ("reject", "cancel") else {})
        try:
            e.submit(ev["sym"], "buy", ev["qty"], fill_price=ev["px"], client_order_id=ev["coid"])
        finally:
            e.test_hooks = {}
    else:
        apply_fill_event(e, fill_event_id=ev["fid"], qty=ev["qty"], fill_price=ev["px"], client_order_id=ev["coid"], account_id=ev["a"])
    if per_event_check:
        per_event_check(before, {k: _snap(v) for k, v in engs.items()}, (ev["m"], ev["a"]))


def _order_row(e, coid: str) -> dict:
    row = e.conn.execute("SELECT * FROM paper_orders WHERE market=? AND account_id=? AND idempotency_key LIKE ?",
                         (e.market, e.account_id, f"%{coid}")).fetchall()
    rows = [dict(r) for r in row if str(r["idempotency_key"]).endswith(coid)]
    assert len(rows) == 1, (coid, len(rows))
    return rows[0]


def _life(engs: dict, ev: dict) -> str:
    return _order_row(engs[(ev["m"], ev["a"])], ev["coid"])["lifecycle"]


def _snap(e) -> dict:
    acct = e.account()
    n_fills = e.conn.execute(
        "SELECT COUNT(*) c FROM paper_fills f JOIN paper_orders o ON o.id=f.order_id WHERE o.market=? AND o.account_id=?",
        (e.market, e.account_id)).fetchone()["c"]
    n_orders = e.conn.execute("SELECT COUNT(*) c FROM paper_orders WHERE market=? AND account_id=?", (e.market, e.account_id)).fetchone()["c"]
    return {"cash": round(float(acct["cash"]), 8), "reserved": round(float(acct.get("reserved_cash") or 0), 8),
            "pos": {p["symbol"]: round(float(p["qty"]), 10) for p in e.positions()},
            "tip": OT.tip_hash(e.conn, e.market, e.account_id), "n_fills": int(n_fills), "n_orders": int(n_orders)}


INVARIANTS = ("cash_match", "positions_match", "qty_consistent", "tip_match", "reserved_match")


def _violations(engs: dict) -> dict:
    out = {}
    for k, e in engs.items():
        r = consistency_report(e)
        bad = [x for x in INVARIANTS if not r.get(x)]
        if r.get("duplicate_keys"):
            bad.append("duplicate_keys")
        if bad:
            out[k] = bad
    return out


def _isolation_check(before: dict, after: dict, actor) -> None:
    for k in before:
        if k != actor:
            assert before[k] == after[k], f"账户隔离破坏：{actor} 的事件改变了 {k}"


@pytest.mark.parametrize("seed", SEEDS)
def test_s1_s2_isolation_and_idempotent_replay(tmp_path, seed):
    db = _fresh_db(tmp_path)
    engs = _engines(db)
    stream = _gen_stream(seed)
    for ev in stream:
        _apply(engs, ev, per_event_check=_isolation_check)
    assert _violations(engs) == {}
    snap1 = {k: _snap(e) for k, e in engs.items()}
    assert sum(s["n_fills"] for s in snap1.values()) > 0, "合成流应至少产生一笔模拟成交"
    # S2a：原样重放全部成交事件 + 终态订单（FILLED/REJECTED/CANCELLED/UNKNOWN）的提交事件 → 完全不变。
    # 注：PARTIALLY_FILLED 订单的重复提交按现有设计会“继续请求剩余数量”，不是纯空操作，见 test_s2c。
    for ev in stream:
        if ev["kind"] == "submit" and _life(engs, ev) not in TERMINAL_NO_RESUBMIT:
            continue
        _apply(engs, ev)
    assert {k: _snap(e) for k, e in engs.items()} == snap1
    # S2b：成交事件乱序重放
    fills = [ev for ev in stream if ev["kind"] == "fill"]
    random.Random(seed + 1).shuffle(fills)
    for ev in fills:
        _apply(engs, ev)
    assert {k: _snap(e) for k, e in engs.items()} == snap1
    assert _violations(engs) == {}
    # 订单数 == 不同 client_order_id 数（重复提交没有生成新订单）
    for k, e in engs.items():
        coids = {ev["coid"] for ev in stream if ev["kind"] == "submit" and (ev["m"], ev["a"]) == k}
        assert snap1[k]["n_orders"] == len(coids)


def test_s2_same_key_different_content_conflicts(tmp_path):
    db = _fresh_db(tmp_path)
    e = PaperEngine("us", db_path=db, account_id="us_a")
    e.submit("SPY", "buy", 1.0, fill_price=500.0, client_order_id="K1")
    before = _snap(e)
    with pytest.raises(IdempotencyConflict):
        e.submit("SPY", "buy", 2.0, fill_price=500.0, client_order_id="K1")
    assert _snap(e) == before
    # 同一 fill_event_id 不同数量 → 拒绝
    e.test_hooks = {"sim": "partial", "partial_frac": 0.5}
    e.submit("QQQ", "buy", 2.0, fill_price=400.0, client_order_id="K2")
    e.test_hooks = {}
    apply_fill_event(e, fill_event_id="K2-F", qty=0.5, fill_price=400.0, client_order_id="K2", account_id="us_a")
    before = _snap(e)
    with pytest.raises(PF.FillReplayConflict):
        apply_fill_event(e, fill_event_id="K2-F", qty=0.7, fill_price=400.0, client_order_id="K2", account_id="us_a")
    assert _snap(e) == before


def _populated(tmp_path):
    db = _fresh_db(tmp_path)
    engs = _engines(db)
    for ev in _gen_stream(SEEDS[0]):
        _apply(engs, ev)
    assert _violations(engs) == {}
    return db, engs


def _victim(engs):
    for k, e in engs.items():
        row = e.conn.execute(
            "SELECT f.id, f.price FROM paper_fills f JOIN paper_orders o ON o.id=f.order_id WHERE o.market=? AND o.account_id=? ORDER BY f.id LIMIT 1",
            (e.market, e.account_id)).fetchone()
        if row:
            return k, e, row
    raise AssertionError("no fill to tamper")


def test_s3_tamper_fill_price_detected(tmp_path):
    db, engs = _populated(tmp_path)
    k, e, row = _victim(engs)
    c = sqlite3.connect(db)
    c.execute("DROP TRIGGER IF EXISTS trg_paper_fills_no_update")
    trig = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='paper_fills'")]
    for t in trig:
        c.execute(f"DROP TRIGGER IF EXISTS {t}")
    c.execute("UPDATE paper_fills SET price=price*1.5 WHERE id=?", (row["id"],))
    c.commit(); c.close()
    v = _violations(_engines(db))
    assert k in v and "cash_match" in v[k]


def test_s3_delete_fill_detected(tmp_path):
    db, engs = _populated(tmp_path)
    k, e, row = _victim(engs)
    c = sqlite3.connect(db)
    for t in [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='paper_fills'")]:
        c.execute(f"DROP TRIGGER IF EXISTS {t}")
    c.execute("DELETE FROM paper_fills WHERE id=?", (row["id"],))
    c.commit(); c.close()
    v = _violations(_engines(db))
    assert k in v and ({"cash_match", "qty_consistent"} & set(v[k]))


def _drop_triggers(c, table):
    for t in [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name=?", (table,))]:
        c.execute(f"DROP TRIGGER IF EXISTS {t}")


def _hashed_orders(e):
    return e.conn.execute(
        """SELECT id FROM paper_orders WHERE market=? AND account_id=? AND ledger_hash IS NOT NULL AND ledger_hash!=''
           ORDER BY filled_at_utc DESC, id DESC""", (e.market, e.account_id)).fetchall()


def test_s3_tamper_tip_order_ledger_hash_detected(tmp_path):
    db, engs = _populated(tmp_path)
    k, e = next((k, e) for k, e in engs.items() if len(_hashed_orders(e)) >= 2)
    tip_order = _hashed_orders(e)[0]["id"]
    c = sqlite3.connect(db); _drop_triggers(c, "paper_orders")
    c.execute("UPDATE paper_orders SET ledger_hash=? WHERE id=?", ("f" * 64, tip_order))
    c.commit(); c.close()
    v = _violations(_engines(db))
    assert k in v and "tip_match" in v[k]


@pytest.mark.xfail(strict=True, reason="已知缺口 P4-F2：consistency_report 只比对最新成交订单的 ledger_hash 与 paper_ledger_tips，"
                                       "非最新订单的 ledger_hash 被篡改不会被检出（order_txn.account_ledger_tip_expected 文档已说明中间哈希会被覆盖）。"
                                       "strict=True：一旦现有代码开始检出，本测试会转为 XPASS→失败，提醒更新文档。")
def test_s3_gap_non_tip_order_ledger_hash_tamper_not_detected(tmp_path):
    db, engs = _populated(tmp_path)
    k, e = next((k, e) for k, e in engs.items() if len(_hashed_orders(e)) >= 2)
    old_order = _hashed_orders(e)[-1]["id"]
    c = sqlite3.connect(db); _drop_triggers(c, "paper_orders")
    c.execute("UPDATE paper_orders SET ledger_hash=? WHERE id=?", ("e" * 64, old_order))
    c.commit(); c.close()
    v = _violations(_engines(db))
    assert k in v  # 期望检出；目前检不出 → xfail


def _verify_account_event_chain(conn, market, account_id) -> tuple[bool, int | None]:
    """独立校验器（测试侧，设计提案）：逐条重算 paper_account_events 的哈希链。"""
    prev = GENESIS_HASH
    rows = conn.execute("SELECT * FROM paper_account_events WHERE market=? AND account_id=? ORDER BY id", (market, account_id)).fetchall()
    for r in rows:
        rec = {"market": r["market"], "account_id": r["account_id"], "order_id": r["order_id"], "event_type": r["event_type"],
               "cash_delta": float(r["cash_delta"]), "reserved_delta": float(r["reserved_delta"]),
               "cash_after": float(r["cash_after"]), "reserved_after": float(r["reserved_after"])}
        if r["prev_hash"] != prev or ledger_hash(prev, rec) != r["event_hash"]:
            return False, int(r["id"])
        prev = r["event_hash"]
    return True, None


def test_s3_account_event_chain_independent_verifier(tmp_path):
    db, engs = _populated(tmp_path)
    n_total = 0
    for (m, a), e in engs.items():
        ok, bad = _verify_account_event_chain(e.conn, m, a)
        assert ok, ((m, a), bad)
        n_total += e.conn.execute("SELECT COUNT(*) c FROM paper_account_events WHERE market=? AND account_id=?", (m, a)).fetchone()["c"]
    assert n_total > 0
    (m, a), e = next(((k, e) for k, e in engs.items() if e.conn.execute(
        "SELECT COUNT(*) c FROM paper_account_events WHERE market=? AND account_id=?", k).fetchone()["c"] >= 2))
    victim = e.conn.execute("SELECT id FROM paper_account_events WHERE market=? AND account_id=? ORDER BY id LIMIT 1", (m, a)).fetchone()["id"]
    c = sqlite3.connect(db); _drop_triggers(c, "paper_account_events")
    c.execute("UPDATE paper_account_events SET cash_delta=cash_delta+1 WHERE id=?", (victim,))
    c.commit(); c.close()
    c = get_conn(db)
    ok, bad = _verify_account_event_chain(c, m, a)
    assert not ok and bad == victim
    # 其他账户的链不受影响
    for (m2, a2) in [(mm, aa) for mm, accts in ACCOUNTS.items() for aa in accts if (mm, aa) != (m, a)]:
        assert _verify_account_event_chain(c, m2, a2)[0]
    c.close()


def test_s2c_resubmit_partially_filled_continues_but_bounded(tmp_path):
    """设计行为记录 P4-F1：同 client_order_id 重复提交 PARTIALLY_FILLED 订单 → 继续向模拟器请求剩余数量。
    要求：不新建订单、累计成交不超过委托数量、不变量保持。前瞻模拟调度器不得把“重复提交”当作无害重试。"""
    db = _fresh_db(tmp_path)
    e = PaperEngine("us", db_path=db, account_id="us_a")
    e.test_hooks = {"sim": "partial", "partial_frac": 0.4}
    e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1")
    o1 = _order_row(e, "P1"); assert o1["lifecycle"] == PARTIALLY_FILLED
    n_fills_1 = _snap(e)["n_fills"]
    for _ in range(6):
        e.submit("NVDA", "buy", 2.0, fill_price=100.0, client_order_id="P1")
    e.test_hooks = {}
    o2 = _order_row(e, "P1")
    s = _snap(e)
    assert s["n_orders"] == 1
    assert s["n_fills"] > n_fills_1, "现有设计：重复提交会继续成交（若此断言失败，说明语义已变，需更新 RUNBOOK）"
    assert float(o2["filled_qty"]) <= 2.0 + 1e-9
    r = consistency_report(e)
    assert all(r[x] for x in INVARIANTS)


def test_s4_crash_after_fill_persist_recovers_without_double_count(tmp_path):
    db = _fresh_db(tmp_path)
    e = PaperEngine("crypto", db_path=db, account_id="cr_a")
    e.test_hooks = {"crash_after": "after_fill_persist", "commit_after": "after_fill_persist"}
    with pytest.raises(SimulatedCrash):
        e.submit("ETH", "buy", 0.5, fill_price=3000.0, client_order_id="CRASH-1")
    e.conn.close()
    # “重启”：新引擎实例
    e2 = PaperEngine("crypto", db_path=db, account_id="cr_a")
    r = consistency_report(e2)  # 内部调用 recover_unapplied_fills
    assert all(r[x] for x in INVARIANTS), {x: r[x] for x in INVARIANTS}
    s1 = _snap(e2)
    assert s1["n_fills"] == 1
    # 重启后再次提交同一 client_order_id → 不得产生第二笔成交
    e2.submit("ETH", "buy", 0.5, fill_price=3000.0, client_order_id="CRASH-1")
    assert _snap(e2) == s1
    # 其他账户不受影响
    other = PaperEngine("crypto", db_path=db, account_id="cr_b")
    assert float(other.account()["cash"]) == 10000.0 and other.positions() == []


def test_s5_counterproof_dedupe_disabled_is_detected(tmp_path, monkeypatch):
    """反证：把成交事件去重关掉，同样的重放必须让快照或不变量出现差异。"""
    db = _fresh_db(tmp_path)
    engs = _engines(db)
    stream = _gen_stream(SEEDS[1])
    for ev in stream:
        _apply(engs, ev)
    snap1 = {k: _snap(e) for k, e in engs.items()}
    monkeypatch.setattr(OT, "lookup_fill_event", lambda conn, fid: None)
    orig = PF.lookup_fill_event
    monkeypatch.setattr(PF, "lookup_fill_event", lambda conn, fid: None)
    detected = False
    for ev in [x for x in stream if x["kind"] == "fill"]:
        try:
            _apply(engs, ev)
        except Exception:  # noqa: BLE001 — 数据库唯一约束等第二道防线也算“检出”
            detected = True
    monkeypatch.setattr(PF, "lookup_fill_event", orig)
    snap2 = {k: _snap(e) for k, e in engs.items()}
    detected = detected or snap2 != snap1 or bool(_violations(engs))
    assert detected, "关闭去重后仍未检出任何差异 —— 说明测试无效"


def test_s6_official_db_path_recognised_and_refused():
    assert is_official_desk_db(OFFICIAL_DESK_DB) is (OFFICIAL_DESK_DB.exists())
    assert not is_official_desk_db(Path("/tmp/not_official.sqlite"))


def test_s5b_counterproof_cross_account_economics_is_detected(tmp_path, monkeypatch):
    """反证：把成交的资金记账错误地指向同市场另一账户，隔离检查或不变量必须报警。"""
    db = _fresh_db(tmp_path)
    engs = _engines(db)
    swap = {"us_a": "us_b", "us_b": "us_a", "cr_a": "cr_b", "cr_b": "cr_a"}
    orig = OT._order_account_id
    monkeypatch.setattr(OT, "_order_account_id", lambda eng, order: swap[orig(eng, order)])
    detected = False
    for ev in _gen_stream(SEEDS[2]):
        try:
            _apply(engs, ev, per_event_check=_isolation_check)
        except AssertionError:
            detected = True
            break
        except Exception:  # noqa: BLE001 — 数据库约束拦截同样算检出
            detected = True
            break
    monkeypatch.setattr(OT, "_order_account_id", orig)
    detected = detected or bool(_violations(engs))
    assert detected, "错误跨账户记账未被检出 —— 隔离测试无效"


def test_s2d_oversize_fill_rejected_state_unchanged(tmp_path):
    """E06：超出剩余数量的成交事件（哪怕只超 1e-7）必须被 FillOversizeError 拒绝且状态不变。"""
    db = _fresh_db(tmp_path)
    e = PaperEngine("us", db_path=db, account_id="us_b")
    e.test_hooks = {"sim": "partial", "partial_frac": 0.4}
    e.submit("MSFT", "buy", 1.0, fill_price=300.0, client_order_id="OV1")
    e.test_hooks = {}
    before = _snap(e)
    with pytest.raises(PF.FillOversizeError):
        apply_fill_event(e, fill_event_id="OV1-F", qty=0.6 + 1e-7, fill_price=300.0, client_order_id="OV1", account_id="us_b")
    assert _snap(e) == before
