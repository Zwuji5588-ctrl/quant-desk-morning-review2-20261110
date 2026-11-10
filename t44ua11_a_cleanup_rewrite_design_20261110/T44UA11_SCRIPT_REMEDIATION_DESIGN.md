# T44UA11 三个脚本的修复方案（只设计；没有修改生产代码；没有运行脚本；没有使用正式数据库）

涉及的脚本（3d4b4de / 315f229 版本，内容与 t44ua10 审计时一致）：
- scripts/init_desk.py
- scripts/paper_smoke.py
- scripts/validate_paper_engine.py

三者共用同一段代码，即 `_OFFICIAL_DB_DIR` 到 `_parse_sim_db` 之间的部分。建议把这段代码抽到 `src/common/sim_db_guard.py`，三个脚本统一导入，避免修复时三处代码出现偏差。下文给出的是伪代码。

## R1（中）bind mount 别名：比较父目录的 (st_dev, st_ino)
问题：目前用 realpath 字符串比较目录。正式 db 目录如果通过 bind mount 出现在另一个路径，字符串会不同，检查就失效。

方案：
```
def _dir_id(path): st = os.stat(path); return (st.st_dev, st.st_ino)
forbidden_ids = {_dir_id(d) for d in (_OFFICIAL_DB_DIR, PATHS["db"]) if os.path.isdir(d)}
pfd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)   # 见 R2
pst = os.fstat(pfd)
if (pst.st_dev, pst.st_ino) in forbidden_ids: refuse("parent directory is the desk db directory (same inode)")
# 再对父目录的每一级祖先目录重复同样的检查，禁止在正式 db 目录的子目录中创建
```

说明：
- 同一个目录通过 bind mount 暴露时，st_dev 和 st_ino 相同，所以能被识别。
- 检查保留原有的 realpath 字符串比较，作为第二层防线。
- 如果 forbidden 目录不存在，就跳过这一项，但字符串比较仍然执行。

测试设计：
- 在临时目录中用 os.stat 模拟（monkeypatch _dir_id），构造“路径不同但 inode 相同”的情形；
- 如果容器允许 `mount --bind`，就在临时目录中实测。

## R2（低）父目录 TOCTOU：dir_fd 与 O_NOFOLLOW
问题：检查与 os.link 之间，父路径中的某一级可能被替换成符号链接。

方案：
- 解析阶段从根目录开始逐级打开路径，每一级都用 `os.open(component, O_DIRECTORY|O_NOFOLLOW, dir_fd=prev)`，最终得到父目录的 pfd。
- 后续所有操作都基于 pfd：
  - `os.stat(name, dir_fd=pfd, follow_symlinks=False)`；
  - `os.listdir(pfd)`；
  - 创建临时文件用 `os.open(tmpname, O_CREAT|O_EXCL|O_WRONLY|O_NOFOLLOW, dir_fd=pfd)`；
  - 发布用 `os.link(tmpname, name, src_dir_fd=pfd, dst_dir_fd=pfd, follow_symlinks=False)`；
  - 回滚用 `os.unlink(name, dir_fd=pfd)`。
- R1 的 inode 检查使用同一个 pfd 的 fstat，保证检查的对象与使用的对象是同一个目录。

sqlite3 只接受路径。处理方法是：临时库路径用 `/proc/self/fd/<pfd>/<tmpname>` 打开（Linux），或者在打开前后各做一次 fstat 比对，确认父目录 inode 没有改变。

## R3（低）SIGKILL 后临时文件残留检测
问题：进程被 SIGKILL 或断电时，finally 不会执行，会残留 `.<名>.tmp-<pid>-<hex>*`。

方案：
- 每次运行开始时，扫描目标父目录中所有匹配 `^\.(.+)\.tmp-(\d+)-[0-9a-f]{8}` 的文件：
  - 对应 pid 仍在运行（os.kill(pid, 0) 成功，并且 /proc/<pid>/cmdline 属于本脚本）时，只报告；
  - 否则把它标记为“残留”，输出到 stderr，并以退出码 3 拒绝运行。
- 不自动删除残留，保持 fail-closed。
- 另外提供 `--report-stale` 模式：只列出残留，不做任何处理。
- 临时文件中写入一个 owner 记录 `.<名>.tmp-…​.owner`（含 pid、启动时间、argv 哈希），便于人工判断。

## R4（低）主文件和伴随文件的发布顺序
问题：先链接主文件、后链接伴随文件时，中间如果被 SIGKILL，会留下一个没有 `.ledger.jsonl` 的“已发布”库。

方案（两种，推荐 B）：
- A：先链接全部伴随文件，最后链接主文件。主文件出现就代表发布完成；读取方以主文件是否存在为准。残留的孤立伴随文件由 R3 检测（规则：只有伴随文件、没有主文件，即为残留）。
- B：目录级原子发布。在父目录中建临时目录 `.<名>.pub-<pid>-<hex>/`，把主文件和伴随文件都放进去，然后执行一次 `os.rename(tmpdir, <名>.d)`，前提是目标不存在。发布单位从此变成目录。这个方案改变了接口，需要同步修改调用方和文档。

两种方案都保持“不覆盖已存在的目标”的原则。

## R5（低）reset_paper 独立入口的正式路径拒绝
问题：`validate_paper_engine.reset_paper(db_path)` 是可以导入的公开函数，本身不拒绝正式库。

方案：
- 函数第一行先执行 `_guard_not_official(db_path)`，具体步骤：
  1. 用 realpath 与 R1 的 inode 规则检查 db_path；
  2. 执行 `is_official_desk_db(db_path)`；
  3. 不允许 db_path 不存在，否则 get_conn 会在该位置新建一个文件。
- 打开连接后再调用一次 `refuse_official_db(conn)`，作为双重检查。
- 函数改名为 `_reset_paper`，并保留一个带同样防护的包装函数。

测试设计：
- 用一个合成临时库，monkeypatch `_OFFICIAL_DB_DIR` 指向临时目录；
- 断言 reset_paper 在打开数据库之前就抛出 SystemExit(2)，用 sqlite3.connect 的监视来确认。

## R6（低）validate_paper_engine 发布后报告失败的处理
现状：
- build_sim_db_atomically 成功后，库已经发布；
- 随后运行 pytest；
- 再用 _write_new（O_EXCL）写两个报告；
- 如果写报告失败（例如磁盘满，或报告名在这期间被占用），异常会直接抛出，留下“库已发布但没有报告”的状态。

方案：
- 在发布前先写报告：把 pytest 移到 work(tmp) 之后、发布之前执行（pytest 使用它自己的 tmp_path，与模拟库无关），报告作为伴随文件 `<tmp>.paper_engine_validation*.json` 随 R4 一起发布。这样要么库和报告全部发布，要么全部不发布。
- 如果不改顺序，则在发布后的报告写入外包一层 try/except：失败时在 stderr 写明“sim db published at X, report failed: …”，以退出码 4 结束，不删除已发布的库（避免误删），并在文档中明确说明这个状态。
- 同时修正 t44ua9 04 文档中的表述。

## R7（文档）ensure_layout 的间接目录创建
在三个脚本的文档字符串和 docs 中补充以下说明：
- `get_conn()` / `init_db()` 会调用 `src/common/paths.ensure_layout()`，对当前检出的 PATHS 中全部目录执行 `mkdir(parents=True, exist_ok=True)`，包括 db/、findings/、real_holdings/、reports/ 等；
- 这个函数只创建目录，不写文件，也不打开正式库；
- 在正式检出中这些目录已经存在，所以没有任何变化。

可选的长期修改：给 get_conn 增加参数 `ensure_layout=False`，脚本在临时库上不触发目录创建。这项修改需要单独审批，因为它影响 CA-1 设计。

## 实施与验收（以后执行，需要批准）
- 在新分支上采用测试先行：先写红灯测试，再修复。
- 所有数据库测试只使用新建的临时合成库；pytest 必须加载审计钩子（禁止打开正式 desk.sqlite/WAL/SHM）。
- 不运行正式脚本，也不运行 Builder。
- 验收标准：
  - R1 到 R6 各至少有 1 个红灯测试转为绿灯；
  - 三个脚本的共用代码只有一份；
  - 安全扫描为 0 命中；
  - 正式元数据前后一致。
