"""DEF-B2 调度器行为证据（只读）。正式库以 sqlite URI mode=ro&immutable=1 打开（不建 -wal/-shm、不加锁）；
其余只读取文件元数据/内容。不写正式工作区任何文件。"""
import hashlib, json, os, sqlite3, sys
from pathlib import Path
F = Path("/workspace/quant-desk")
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
db = F / "db/desk.sqlite"
print("desk.sqlite sha256 before:", sha(db))
st0 = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in (F / "db").iterdir()}
c = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
print("\n## job_runs 按 job/status 汇总"); [print(" ", r) for r in c.execute("select job_name,status,count(*),min(started_at_utc),max(started_at_utc) from job_runs group by 1,2 order by 1,2")]
print("\n## status!='ok' 的行数:", c.execute("select count(*) from job_runs where status!='ok'").fetchone()[0])
print("\n## 同一 job 在 30 分钟内重复启动（可能的重试）:")
rows = c.execute("select id,job_name,started_at_utc from job_runs order by id").fetchall()
from datetime import datetime
last = {}
for i, j, s in rows:
    t = datetime.fromisoformat(s)
    if j in last and (t - last[j][1]).total_seconds() < 1800:
        print(f"  id {last[j][0]} -> {i} {j} 间隔 {(t-last[j][1]).total_seconds():.0f}s")
    last[j] = (i, t)
print("\n## morning_brief job_runs:"); [print(" ", r) for r in c.execute("select id,started_at_utc,status,message from job_runs where job_name='morning_brief'")]
print("\n## builder_paper job_runs:"); [print(" ", r) for r in c.execute("select id,started_at_utc,finished_at_utc,status,message from job_runs where job_name='builder_paper'")]
c.close()
print("\n## reports/brief_* 文件"); [print(f"  {p.name} {p.stat().st_size}B mtime={p.stat().st_mtime}") for p in sorted((F / "reports").glob("brief_*"))]
print("\n## brief_registry.jsonl 记录（字段键与 consistency 是否存在）")
for l in (F / "reports/brief_registry.jsonl").read_text().splitlines():
    r = json.loads(l); print(" ", r.get("seq"), r["path"], r["run_id"], r["data_date"], "version", r.get("version"), "has_consistency", "consistency" in r, sorted(r))
print("\n## Builder 例程运行后的 operator 记录（例程代理写入，仓库外调度器行为的唯一落地证据）")
for p in sorted((F / "reports/phase3e/runs").glob("*/post_run_operator_record.json")):
    r = json.loads(p.read_text()); print(" ", p.parent.name, {k: r.get(k) for k in ("routine", "beijing_wall", "command", "exit_code")})
for p in sorted((F / "reports/phase3e/runs").glob("*/builder_status.json")):
    b = json.loads(p.read_text()); print("  builder_status keys", p.parent.name, sorted(b)[:40], "has orders:", "orders" in b, "has fill_events:", "fill_events" in b)
auto = Path("/home/box/sand-data/agents")
print("\n## 例程定义目录（本机可见部分）:")
for a in sorted(auto.glob("*/automations")):
    print(" ", a, "entries:", len(list(a.iterdir())))
st1 = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in (F / "db").iterdir()}
print("\ndesk.sqlite sha256 after:", sha(db), "db dir unchanged by this script:", st0 == st1)
