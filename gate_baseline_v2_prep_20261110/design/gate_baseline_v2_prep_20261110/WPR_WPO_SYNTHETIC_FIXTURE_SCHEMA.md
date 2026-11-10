# wpr / wpo 合成 SQLite 夹具 schema（由代码在测试运行时生成；**不提交任何 .sqlite / WAL / SHM**）

生成者：`tests/test_wpr_wpo_synthetic_db.py::build_db()`。每个测试在 pytest `tmp_path` 下从零创建；不复制正式库、不读取正式库的任何表/行/schema。
默认 journal 模式（DELETE），建库后断言不存在 `-wal` / `-shm` / `-journal` 文件。

## 1. 路径
| 用途 | 路径（`<tmp_path>` = pytest 临时目录，位于 /tmp 下） |
|---|---|
| 合成“正式库” | `<tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite`；测试期间 `paper.account_isolation.OFFICIAL_DESK_DB` 被 monkeypatch 指向它 |
| 合成工作库（非正式，正向对照） | `<tmp_path>/synthetic_work/work.sqlite` |
| 别名 | `links/alias.sqlite`（文件符号链接）、`links/dbdir/desk.sqlite`（目录符号链接）、`links/b.sqlite → a.sqlite → 正式`（链式）、`elsewhere/alias_hardlink.sqlite`（硬链接）、`..`、`./`、`//`、相对路径、`file:` URI |

## 2. Schema（最小字段，仅覆盖拒绝路径与迁移正向对照所需）
```sql
CREATE TABLE synthetic_fixture(marker TEXT NOT NULL, purpose TEXT NOT NULL, created_by TEXT NOT NULL);
CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL,
  initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL,
  status TEXT DEFAULT 'active', updated_at_utc TEXT NOT NULL, notes TEXT);
-- SQLite 自动生成：CREATE TABLE sqlite_sequence(name,seq)
```
`paper_accounts` 的列取自 `src/paper/account_isolation.py` 迁移代码所需的旧（WP-N 前）布局（只读源码），数值为合成。

## 3. 行
| 表 | 行 |
|---|---|
| synthetic_fixture | ('SYNTHETIC-GBV2-WPR-WPO', 'refusal-path coverage only', 'tests/test_wpr_wpo_synthetic_db.py') |
| paper_accounts | ('us', 'USD', 1000.0, 1000.0, 1000.0, 1000.0, '2026-11-10T00:00:00+00:00', notes 'SYNTHETIC') |

## 4. 哈希（本次绿灯运行观测值）
- 新建合成库文件 sha256：`1dab28b6b24c…`（每次生成相同字节；完整值见 `logs/wpr_wpo_evidence/wpr_wpo_synthetic_evidence.jsonl`）。
- 被迁移后的合成库（P4 正向对照、F01 硬链接发现）：`dc43805509cf…`。

## 5. 安全守卫
- autouse 守卫拦截任何解析到 `/workspace/quant-desk/` 之下的 `sqlite3.connect`（tmp 除外）并使测试失败。
- 守卫结束时确认 `OFFICIAL_DESK_DB` 仍指向合成路径。
- 正式常量只做**字符串**比对（测试 S1），不访问文件系统。
