# T44UA10 三个脚本补充代码审计（只读；不修改代码；只记录问题与建议）

被审文件（315f229，与 t44ua9 交付一致）：
| 文件 | sha256 |
|---|---|
| scripts/init_desk.py | c9ed736ae6319557ca6944dfd96933c3e0dbc978496a75fc69869e9d2998095a |
| scripts/paper_smoke.py | 00827bf1c5022563baec5a5fbba24bb89121e62e8d30ea2af5be302ef4915266 |
| scripts/validate_paper_engine.py | 9d918521105e93752738b3492ef161c69df0b737c1228924d6f781289d7c15ea |

三个脚本共用同一段代码（`_OFFICIAL_DB_DIR` … `_parse_sim_db`，逐字节相同，已 diff 核对）。审计方法：逐行静态阅读 + 对照 src/common/db.py、src/common/paths.py、src/paper/account_isolation.py、src/paper/journal_outbox.py。本轮没有运行脚本，也没有运行 pytest。

## 逐项结论

| # | 检查项 | 结论 | 说明 |
|---|---|---|---|
| 1 | --sim-db 是否在所有入口强制 | **通过** | 三个 main(argv) 第一行都是 `_parse_sim_db` → `resolve_new_sim_db`；缺失或空 → stderr "refusing: …" + SystemExit(2)。没有其他 CLI 入口。注意：validate_paper_engine.reset_paper(db_path) 是可导入的公开函数，本身不做正式库拒绝（只在 main 内对临时库调用）——见建议 R5。 |
| 2a | 符号链接 | 通过 | 目标 = realpath(父目录)/文件名；文件名本身是符号链接（包括悬空链接）会被 os.path.lexists 拒绝。 |
| 2b | 硬链接别名 | 通过 | 目标必须是新文件，不可能是现有文件的别名；is_official_desk_db 对目标和原始路径再查一次（不存在时返回 False）。 |
| 2c | 正式 db 目录的其他挂载路径（bind mount / 不同挂载点） | **问题（中）** | 目录比较只用 realpath 字符串；同一目录经 bind mount 暴露在另一路径时 realpath 不同，且目标不存在时 is_official_desk_db 返回 False → 会在正式 db 目录中**新建**一个模拟库文件（不会打开 desk.sqlite 本身，os.link 不覆盖）。建议 R1：再比较父目录的 (st_dev, st_ino) 与正式 db 目录及 PATHS["db"] 的 (st_dev, st_ino)。本机当前没有此类挂载（未验证全部挂载表）。 |
| 2d | 父目录在检查后被替换（TOCTOU） | 低风险 | 解析与 os.link 之间如果父路径的某一级被换成指向正式目录的符号链接，检查结果过期。单用户本机风险低。建议 R2：用 dir_fd（os.open 父目录 O_DIRECTORY|O_NOFOLLOW）配合 os.link(..., src_dir_fd/dst_dir_fd) 固定父目录。 |
| 2e | 并发创建同一目标 | 通过 | 每次运行使用唯一临时名（pid + 8 位随机十六进制）；os.link 遇到已存在目标抛 EEXIST，不覆盖；失败一方只回滚自己链接的文件。 |
| 3 | 正式库拒绝是否先于任何数据库打开 | 通过（脚本范围内） | resolve 只做 stat/lexists/iterdir；第一次 sqlite3.connect 发生在 work(tmp) 内且只针对临时文件。补充观察：src/common/db.py 的 get_conn() 本身没有正式库拒绝，init_db() 是先 get_conn 打开再 refuse_official_db（CA-1 设计如此）；脚本只会传入已验证的临时路径，因此不受影响，但这两个函数在脚本之外仍不是“先拒绝后打开”。 |
| 4 | 临时文件 / WAL / SHM / journal / ledger 伴随文件清理 | 基本通过 | finally 删除所有以临时名开头的文件（主文件、-wal/-shm/-journal、`.ledger.jsonl`、`.ledger.jsonl.bak.*`）。发布前 wal_checkpoint(TRUNCATE)+journal_mode=DELETE，并核对没有 -wal/-shm/-journal。**问题（低）**：进程被 SIGKILL/断电时 finally 不执行，残留 `.<名>.tmp-<pid>-<hex>*`；下一次运行的“旧伴随文件”检查只查 `<名>.` 前缀，查不到以点开头的临时残留（不会影响正确性，只是遗留合成文件）。建议 R3：启动时报告/拒绝同目录 `.<名>.tmp-*` 残留。 |
| 4b | 写到临时库目录之外的副作用 | **问题（低）** | get_conn()/init_db() 都调用 ensure_layout()，对当前检出的 PATHS 全部目录执行 mkdir(exist_ok)（db/、findings/、real_holdings/、reports/ 等）。只建目录、不写文件、不打开数据库；在正式检出中这些目录已存在，因此无变化。t44ua9 04 文档写“ensure_layout 未被直接调用”，但它被间接调用——文档应补充说明。 |
| 5 | os.link 发布过程中异常 | 通过（有一个窗口） | 任一 os.link 失败 → 已链接的目标与伴随文件全部 unlink，临时文件在 finally 删除 → 无部分文件。**窗口（低）**：目标主文件已链接、伴随文件尚未链接时进程被 SIGKILL → 留下没有 `.ledger.jsonl` 的已发布库；之后重跑会因目标已存在而拒绝。另：回滚时 unlink 只忽略 FileNotFoundError，其他 OSError 会掩盖原始异常并可能留下文件。建议 R4：先链接伴随文件、最后链接主文件；或发布到临时子目录后 rename 整个目录。 |
| 6 | validate_paper_engine：库发布后 pytest 或报告写入失败 | **与文档表述不完全一致（低）** | 库在 build_sim_db_atomically 成功后已发布；随后运行嵌套 pytest（tests/test_paper_engine.py，测试自身用 tmp_path）。pytest 失败 → 照常写两个报告并返回 pytest 的退出码（与 t44ua9 04“返回退出码而不是抛出”一致）。但如果报告写入失败（磁盘错误、或在预检之后有人创建了同名报告导致 O_EXCL 失败）→ 异常抛出，已发布的库**不回滚**，可能只写了第一份报告。t44ua9 05 表格中“异常时无部分写入”只对建库阶段成立（E1 只注入建库阶段异常）。建议 R6：文档收窄为“建库阶段无部分写入；发布后报告写入失败会留下已发布的库”，或把报告纳入同一发布事务。 |
| 7 | 是否仍有路径默认读写正式库 | 通过 | 三个脚本代码中没有无参 get_conn()/init_db()，PaperEngine 都带 db_path，没有 DB_PATH / PATHS["reports"]（t44ua9 S1 静态测试覆盖）；报告写在模拟库旁边。 |
| 8 | 是否仍调用 seed_real_holdings 或写 snapshot | 通过 | 代码中无 seed_real_holdings、无 snapshot.json（只在 init_desk 文档字符串中作为“已删除”说明出现）；init_db 会在临时库里建 real_holdings 表（空表，G1 断言 0 行）。 |

## 建议汇总（均未实施）
- R1（中）：父目录 (st_dev, st_ino) 与正式 db 目录 / PATHS["db"] 比较，防 bind mount 别名。
- R2（低）：dir_fd + O_NOFOLLOW 固定父目录，消除 TOCTOU。
- R3（低）：检测并报告 `.<名>.tmp-*` 残留。
- R4（低）：发布顺序改为先伴随文件后主文件，或目录级原子 rename。
- R5（低）：reset_paper 内部调用 refuse_official_db（防止被其他代码以正式路径导入调用）。
- R6（低）：修正文档关于 validate 发布后失败的表述，或把报告纳入发布。
- 文档：说明 ensure_layout 的间接调用（只建目录）。
