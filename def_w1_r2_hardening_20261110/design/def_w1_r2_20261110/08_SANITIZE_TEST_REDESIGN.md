# test_sanitize_index_does_not_touch_official 重设计（前后 diff：`sanitize_test_before_after.diff`）
- 旧：直接对**真实** OFFICIAL_ROOT 调用 `snapshot_official()`（读取真实 desk.sqlite 字节）。历史版本保留在 git（544b8bf 及之前）与归档 `archive/def-w1-hardlink-protection-20261110`，未改写。
- 新：`monkeypatch` `OFFICIAL_ROOT` → tmp 中从零合成的正式根（`w1r2_content_guard.build_synthetic_official_root`）；两次快照与 sanitize 都在内容访问守卫 `armed(files)`（按 realpath + (dev,ino) 身份，只允许武装 /tmp 文件）期间运行，断言 `g.hits == []`；内容 SHA256 与逻辑 dump 只在守卫外、只对合成库计算，前后一致。
- 修复前（544b8bf 代码）该测试为红（旧 snapshot 读取合成库字节 → 守卫命中）；修复后绿；全量回归中**未 deselect**，通过。
