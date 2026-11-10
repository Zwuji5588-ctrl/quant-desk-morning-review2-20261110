# 08 敏感数据检测方法（文档中不含任何数值）

本地工具（不放入仓库/归档；sha256 见 `logs/local_tools_sha256.txt`）：holdings_detector.py、history_scan.py、deep_scan.py、filter_repo_plan.py、scrub_tracked_docs.py。
- 参考值在运行时从 git 对象 `6b60384:src/common/db.py` 中 seed_real_holdings 的 rows（AST）推导；工具文件本身不含数值。输出只有路径、规则号、行数。
- 规则：
  - S 强：与高精度数量（≥6 位小数）完全相等的数字词元（按 Decimal 规范化、整词匹配，支持科学计数法与 "\." 转义写法）。
  - F 片段：高精度数量的 8 位小数部分出现在行内任意位置（防止拆分/改写）。
  - T 元组：`"代码", 数量` 的行形状。
  - W 弱：低精度数值必须有上下文——CNY 值/合计要求同一行有 CNY/¥/元/人民币；短数量要求本行有该代码且（有持仓关键词，或本行数字 ≤2 个）。百分比忽略。其余视为行情价格巧合：抑制、只计数。
  - J JSON：同一对象中有该代码与该行的数量/CNY 值（多行 JSON）。
- 跳过：.git 目录、正式 db 目录、*.sqlite*/-wal/-shm、正式库 inode、SQLite 文件头；zip 成员在内存中扫描。
- history_scan：遍历 rev-list --all（可加 --reflog）的每个提交树，按 blob 去重扫描，输出每个 ref 的统计。
- deep_scan：tar/gz/zip/bundle；bundle 解到临时裸库（alternates 指向共享对象），只扫描 bundle **携带**的对象（heads --not prerequisites），避免增量 bundle 误计；tar 以 filter="data" 解包，DB 类成员不解包。
- 已修正的误报/漏报：行情快照 jsonl 中的价格巧合（加上下文规则与百分比排除）；BNB 列表行（代码 + ≤2 数字）；科学计数法与多行 JSON；工具中的正则转义写法；Decimal 溢出与 /tmp 权限错误。
