# T44UA11 固定 SHA 迁移方案（只设计；不修改任何 SHA 引用、登记、账本或冻结文件）

明细表 tables/T44UA11_FIXED_SHA_REFERENCES_AB.tsv 共 4659 行。它在 t44ua10 引用表后追加了两列：B 组新 SHA，以及本轮 A 组新 SHA。表中不含行内容。

4659 处引用中，4655 处能在 B 组映射中找到。无法映射的 4 处都是 0e4b693 / 42994b4（reflog-only），只出现在 t44ua9 自己的扫描日志里，标记为 UNMAPPED。

## 1. 引用分组与处理
| 组 | 规模（t44ua10） | 处理原则 |
|---|---|---|
| 正式 reports/experiment_registry.jsonl（20 个冻结文件之一） | 238 处完整 SHA，涉及 10 个提交：1ade662、1e931c3、342930a、66644ea、79aa017、7c3e4b7、b3ec1b5、b474562、f5d8b3c、fd6c61f | **不修改**。旧 SHA 永久作为历史证据文本，通过对照表解释。B 组预览例：7c3e4b7→af3ed5bb…，f5d8b3c→6b10ba5d…。 |
| 26 个正式账本文件 | 31 处（79aa017、7509f44、1e931c3） | **不修改**。处理方式同上。 |
| 测试 | 38 处，10 个文件 | 正式重写**之后**另开分支修改，需要审批。测试不应直接比较 git SHA，应改为：(a) 比较文件内容 sha256（H01/G01 已有：ea6a54ee… / 8f61aa80…）；(b) 必须引用提交时，通过对照表把旧 SHA 解析为新 SHA，测试只断言“该旧 SHA 在对照表中，并且映射到的新提交树与预期内容哈希一致”。 |
| fixture | 7 处，3 个文件 | 候选 fixture 中的 previous.commit / approved_commit 等字段保留旧值，作为“历史批准记录”；同时新增 resolved_commit 字段，由对照表生成。v2 候选本来就是“未采用”，等方案 B 决定后再登记。 |
| 代码 | 13 处，3 个文件（phase3_formal_recheck_readonly.sh、phase3_independent_restore.sh、phase3m_crypto_tests.py） | 恢复脚本是按提交 SHA 校验旧 bundle 的，旧 bundle 只能在证据环境中恢复旧对象。修改方案是：增加 `--sha-map` 参数，先查询对照表；在新历史中校验 resolved 后的新 SHA；在证据环境中仍校验旧 SHA。 |
| 文档/日志 | 315f229 中 2993 处，397 个文件；7c3e4b7 中 118 处 | 不修改。它们是各轮报告的出处记录，读者通过对照表查询。 |
| H01/G01 v1/v2 锚点：9a4cb1d（v1 基线）、aa5a98c（DEF-H3）、f4b7f32、61b014b、e04428e | 见明细表 | 锚点的语义以**内容哈希**为准。v1 测试文件 sha 不变，重写不改变树，A/B 两组树 204/204 相同。提交 SHA 只是定位用。B 组预览：9a4cb1d→a6fa71db…，aa5a98c→3675f69a…，f4b7f32→66efcfb1…，61b014b→476f8aab…，e04428e→7d51a7b7…。 |

## 2. gate/ER/HOLD 内容哈希与提交 SHA 的区别
- **gate / ER / HOLD 登记记录的是文件内容的 sha256**，即字节级别的哈希。重写只删除 8 个敏感路径，并清洗 22 个敏感 blob，gate/ER 文件和测试文件的 blob 都不变。因此这些登记在重写后仍然**完全有效**：t44ua10 统计 gate/ER/HOLD 中的提交 SHA 为 0 处。
- **提交 SHA** 是对“树 + 父提交 + 作者/提交者/时间 + 提交信息”的哈希。只要任何祖先改变，它就会改变。所以全部 204 个提交都会换 SHA，即使树没有变（例如 315f229、3d4b4de、dfc3ebe）。
- --preserve-commit-hashes 只是不改写提交信息中的 SHA **文本**，并不保留提交对象的 SHA。

## 3. 旧→新 SHA 查询设计（不修改正式证据，旧敏感对象不可达）
1. **对照包（主方案，不依赖 replace refs）**：正式重写时由 filter-repo 生成 commit-map 与 ref-map，转换为以下文件：
   - `SHA_MAP_commits.tsv`，列为 old_sha、new_sha、tree_sha、author_time、subject_first_line，不含文件内容；
   - `SHA_MAP_refs.tsv`；
   - 两个 reflog-only 提交单独列出，标记为 `EXCLUDED_REFLOG_ONLY`，并给出取代它们的映射提交。

   这些文件连同 SHA256SUMS 一起，用普通推送（不 force）上传到私有审计仓库的**孤立分支**。孤立分支与新旧历史都不相连，不会让旧对象变成可达。本轮 tables/T44UA11_LOOKUP_B_PRESERVE.tsv 就是这个格式的预览。
2. **只读查询工具（只设计）**：`sha_lookup <token>` 支持 7 到 40 位缩写，规则如下：
   - 在 old_sha 列中做唯一前缀匹配；多个匹配时全部列出，并返回非零退出码；
   - 输出新 SHA、ref 和 tree_sha；
   - 校验时用 `git cat-file -e <new>` 确认新提交存在，并确认树等于 tree_sha；
   - 不需要旧对象。
3. **便利层（可选，非唯一）**：
   - 在本地执行 `git notes --ref=oldsha add`，在新提交上记录旧 SHA；
   - 也可以只在本地使用 `refs/replace`。

   这两者都不作为唯一方案，因为 GitHub 不支持 replace refs，notes 也不一定被拉取。
4. **新历史提交信息中的追溯**：B 组保留了原始信息。另外可以在每个新提交上附加 trailer，但这会改变 SHA，**不建议**。建议只依赖对照包。
5. **旧对象的去向**：
   - 旧对象只保存在离线证据 bundle 中，访问受控，不放在共享仓库，也不放在 GitHub；
   - 共享仓库在重写后执行 reflog expire 与 gc --prune=now；
   - 审计人员需要查看旧内容时，必须在隔离环境中从证据 bundle 恢复，并遵守不输出持仓数值的规则。
6. **完整性**：
   - 对照包的 SHA256SUMS 会写入下一轮审计报告；
   - 正式 experiment_registry 与账本中的每个旧 SHA 都应能在对照包中唯一解析。本轮预览中这 269 处全部能在 B 组映射中找到。
