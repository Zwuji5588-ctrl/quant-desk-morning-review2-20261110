# 限制与 NOT VERIFIED
## NOT VERIFIED
1. 生产调用方在 R2 失败关闭规则下的行为（engine / init_db / order_txn / create_account）：只经全量回归（合成）验证；`create_account` 在调用者已开事务时调用迁移将被拒绝——回归未出现，但真实运行路径未验证。
2. bind mount、不同挂载命名空间、overlayfs 下的身份比较。
3. 无 /proc 的平台（macOS 等）：设计为一律拒绝迁移，未在此类平台运行。
4. `scripts/wpj_iss0006_persist_tests.py` 与新快照结构的兼容性：静态确认只用 diff_snapshots，未运行（它会对真实正式根 stat）。
5. 进程启动前已发生的 rename+删除+替换（无钉住）——无法检测，见 03。
6. 合法替换后的 inode 复用误拒——未构造。
## 失败关闭副作用（需决策）
- 正式目录存在但正式文件缺失的环境：所有迁移被拒绝。
- /proc 不可用：所有迁移被拒绝。
- fd 表持续变化 > 约 0.7 s：拒绝。
- 用硬链接做的备份/快照（nlink>1）：拒绝迁移。
- 调用者事务内调用迁移：拒绝。
## 其他
- 快照元数据限制：同一 ctime tick 内同大小且恢复 mtime 的改写不可检测。
- SNAP4 修复前红测不稳定（依赖 mtime tick）。
- 全量日志在 fa67711 时的 k6 原始失败日志被覆盖，已用 ab9d9b9 重新生成证据。
