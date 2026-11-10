# 守卫事件
- 系统守卫 v2：`tools/w1r2_guard_sitecustomize.py`（审计钩子；按 realpath 前缀与 (st_dev, st_ino) 身份拦截 open / sqlite3.connect / os.truncate / os.link / shutil.copyfile / os.rename / os.remove / mmap；启动时只 stat 真实正式三文件）。加载证明：`logs/06_guard_loaded_probe.log`。
- 自检：`logs/01_guard_selftest.log` ALL_OK；`logs/guard_selftest_events.log` 为预期拦截（合成受保护文件 + 硬链接身份）。
  - 披露：首次自检曾包含一次对真实正式路径的 open 探测，被守卫按路径规则在系统调用**之前**拦截（未打开）；之后从自检中删除该探测。
- 红、绿、基线全量、最终全量、k6 复现、变异（33×2 轮）、独立重建：**零守卫事件**（未产生任何 guard_events 文件）。因此无需按第 7 节停止。
- 另注：venv 中存在既有的 `qd_ledger_guard.pth`（正式工作区早前安装的账本守卫），与本守卫并存，未改动。
