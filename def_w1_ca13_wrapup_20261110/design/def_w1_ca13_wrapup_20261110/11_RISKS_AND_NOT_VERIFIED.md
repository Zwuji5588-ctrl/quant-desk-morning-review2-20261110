# 未解决风险 / NOT VERIFIED

1. **原指令附件缺失**：`/home/box/agent-data/agents/4E02ED53-…/attachments/e7fbbef5….txt` 在盒子上不存在（全盘搜索 + 等待后仍无）。
   本轮按父代理转述的要点执行；`INSTRUCTION_t44ua8_20261110.txt` 未能复制，sha256 未记录。附件中若有转述之外的要求 → NOT VERIFIED。
2. **删除授权**：我无法看到用户原文，只能依据父代理的转述（明确给出了分支名与 SHA 条件）执行删除；所有前置条件均已先核验。
3. **GitHub 端残留**：删除分支后，提交 3764bc25 仍可通过 API / SHA URL 访问；GitHub 缓存、任何已有 clone / fork / 下载副本均不受影响。
   仓库为 private 且 forks_count 0，但无法证明没有人克隆过 → NOT VERIFIED。彻底清除需要 GitHub Support（未执行，需用户决定）。
4. **本地仍含该常量的副本**：见 02_SCRUB_REPORT.md（旧 ZIP、t44ua7 上传树及其 .git、用户附件、所有 worktree / 正式仓库的 db.py、
   RULES.md / README.md / ARCHITECTURE.md / snapshot.json / PHASE1_STATUS.json / wpE2E 副本、所有本地 git 历史）。未删除（未获授权）。
5. **seed_real_holdings 的调用方**（init_desk.py、paper_smoke.py、validate_paper_engine.py）运行时会抛 RealHoldingsSeedRemoved；
   本轮未修改这些脚本，也未运行它们（运行可能涉及正式路径）。
6. **共享连接线程竞态窗口**仍然存在（见 07）。
7. **p1f13 的 approval 不是签名**，只能防止无意的漂移（见 P1F13_MIGRATION.md）。
8. **正式工作区 porcelain**：19:51 时 96 行相同；20:05 时多了 1 个未跟踪文件 `findings/findings_20261110T120135+0000.jsonl`
   （写入时间 20:01:35 UTC+8，内容是联网抓取的行情摘要）。它与 findings/ 中每约 4 小时出现一次的文件模式一致（04:07、08:06、12:09、16:02 UTC+8…），
   推断来自外部定时 scout 任务，而非本轮（本轮所有测试都在 /tmp 归档副本中运行，没有联网抓取行情）。归因 → NOT VERIFIED。
   20 个已修改文件、32 个账本、HOLD/gate/ER 登记、db stat/列表均与基线一致。本轮未删除或改动该文件。
9. h01 / g01 两个基线失败仍未解决（不在本轮范围内）。
