#!/bin/bash
# remediation-design formal read-only recheck (derived from phase3_formal_recheck_readonly.sh; sqlite immutable=1 so no -wal/-shm is touched). Only read commands: git rev-parse/status/log, sha256sum -c, grep, sqlite (mode=ro).
W=/workspace/phase3_work
cd /workspace/quant-desk || exit 9
echo "# 正式基线只读复核（第三阶段验收）  时间(UTC): $(date -u +%FT%TZ)"
echo "## 1. HEAD / 分支"
h=$(git rev-parse HEAD); echo "HEAD=$h branch=$(git branch --show-current) master=$(git rev-parse refs/heads/master)  期望 7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853 $([ $h = 7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853 ] && echo MATCH || echo MISMATCH)"
echo "round2 分支 sprint/morning-20261110-data-gates=$(git rev-parse refs/heads/sprint/morning-20261110-data-gates)（期望 c194df06db9febd04367423198268ed0d2e8270a）"
echo "review3 分支 sprint/morning-20261110-review3-hardening=$(git rev-parse refs/heads/sprint/morning-20261110-review3-hardening)"
echo "review3 分支（被审计，须保持 3a079d7）=$(git rev-parse refs/heads/sprint/morning-20261110-review3-hardening)"
echo "phase3 验收分支 sprint/morning-20261110-phase3-acceptance=$(git rev-parse refs/heads/sprint/morning-20261110-phase3-acceptance)"
echo "reflog 最新 3 条:"; git reflog -3 --date=iso | cat
echo "## 2. HOLD"
sha256sum reports/phase3k/hold_registry.jsonl; echo "基线 sha: 4a2a2ddb2e388b51a1c4b7e48bfc960053553f66abb58e794f07ce98f3a67c19"
/workspace/quant-desk/.venv/bin/python -c "
import json; R=[json.loads(l) for l in open('reports/phase3k/hold_registry.jsonl') if l.strip()]
print('行数:', len(R), ' records:', [(r.get('type'), r.get('state'), r.get('seq')) for r in R], ' state==RELEASED 记录数:', sum(r.get('state') == 'RELEASED' for r in R))"
/workspace/quant-desk/.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "/workspace/quant-desk-review3/src")
from pathlib import Path
from paper import failstop as FS
from paper import brief_facts as BF
p = Path("/workspace/quant-desk/reports/phase3k/hold_registry.jsonl")
print("failstop.chain_verify(只读):", FS.chain_verify(p))
print("brief_facts.hold_state_checked(只读，review3 代码):", BF.hold_state_checked(p))
PY
echo "## 3. 32 个账本 + 补充账本"
echo "清单行数: $(grep -c . $W/formal_ledgers_sha256.txt)"; sha256sum -c $W/formal_ledgers_sha256.txt 2>&1 | awk '{print}' | tail -32 | sed 's/^/  /' | grep -c ': OK$' | sed 's/^/OK 数: /'; sha256sum -c --quiet $W/formal_ledgers_sha256.txt && echo "32 账本: 全部 OK"
grep -E '^[0-9a-f]{64}  [^-]' $W/formal_ledgers_sha256_supplement_midtask.txt | sha256sum -c --quiet && echo "补充账本: 全部 OK"
echo "## 4. 8 笔历史 pending"
t=0; for f in reports/phase3c/challengers/*/chain.jsonl reports/phase3d/risk1/*/chain.jsonl; do n=$(grep -cE '"pending": "(buy|sell)"' $f); [ $n -gt 0 ] && echo "$f pending_lines=$n"; t=$((t+n)); done; echo "合计 $t（期望 8；按 bar_close_state.state.pending=buy/sell 行计数，与第二轮口径相同）"
echo "## 5. 模拟账户 / 订单 / 持仓（sqlite mode=ro）"
/workspace/quant-desk/.venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect("file:/workspace/quant-desk/db/desk.sqlite?mode=ro&immutable=1", uri=True)
for r in c.execute("SELECT * FROM paper_accounts"): print("account", r)
print("paper_orders 行数:", c.execute("SELECT count(*) FROM paper_orders").fetchone()[0])
print("paper_positions 行数:", c.execute("SELECT count(*) FROM paper_positions").fetchone()[0])
print("job_runs 最新3条:", c.execute("SELECT id, job_name, started_at_utc, status FROM job_runs ORDER BY id DESC LIMIT 3").fetchall())
print("builder_paper 最新:", c.execute("SELECT id, started_at_utc, status FROM job_runs WHERE job_name='builder_paper' ORDER BY id DESC LIMIT 1").fetchone())
PY
echo "## 6. desk.sqlite 哈希"
sha256sum db/desk.sqlite; stat -c '%y %n' db/desk.sqlite; echo "第二轮复核值: 4349b2c7c8b1b31f8ed4da54220fc8c7416e2d6e3c4f501371922c741436b849"
echo "## 7. ER_v1 防护拦截日志"
stat -c '%y %s bytes' reports/phase3k/guard_blocks.jsonl
echo "## 8. 正式工作区 git status 与第二轮中途快照比对"
git status --porcelain | diff $W/formal_git_status_midtask.txt - && echo "与第二轮快照完全相同" || echo "(差异如上)"

echo "## 附加：本轮相关分支"; for b in sprint/remediation-design-20261110 sprint/phase4-forward-sim-prep sprint/phase5-strategy-review sprint/phase6-live-readiness; do echo "$b=$(git -C /workspace/quant-desk rev-parse refs/heads/$b)"; done; ls -la --time-style=full-iso /workspace/quant-desk/db/
