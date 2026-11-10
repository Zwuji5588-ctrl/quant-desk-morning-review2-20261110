# 守卫事件
- 系统守卫：W1R2 v2（`tools/w1r2_guard_sitecustomize.py`，与 R2 相同字节；审计钩子按 realpath 前缀与 (st_dev, st_ino) 身份拦截对真实正式库及其 WAL/SHM 的 open / sqlite3.connect / truncate / link / copy / rename / remove / mmap）。所有 pytest、变异、压力、独立复现运行均以 PYTHONPATH=/tmp/w1r2_guard 运行，并为每类运行设置独立的 W1R2_GUARD_LOG。
- 结果：红、绿、两次全量、变异 26 个、压力 2×3 轮、独立复现 2 次、开发运行——**零守卫事件**（没有生成任何 guard_events 文件）。无需按停止条件处理。
- 启动锁存测试中子进程以合成替身执行模块体；reload/重新导入同样经 finder 指向合成替身，未对真实正式路径做任何内容访问。
