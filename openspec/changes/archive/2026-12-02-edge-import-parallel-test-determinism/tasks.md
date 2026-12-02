# Tasks

- [x] 1. RED：新增 `_ConcurrencyProbe`（barrier + in-flight 峰值）并把两条时钟断言改写为「参与者全部在场」；在**旧断言仍在**的前提下先跑，确认新断言能区分串行（用反向验证用例证明）
- [x] 2. GREEN：删除 `elapsed < 1.5s` / `elapsed < 1.2s` 两条时钟断言，改为 `peak == 9` / `peak == 7` 且 `probe.error is None`
- [x] 3. 反向验证用例：`test_probe_detects_serial_calls`（participants=2、timeout=0.2，顺序调用 → `BrokenBarrierError` + `peak == 1`）
- [x] 4. 语义用例回归不动；`pytest tests/test_edge_import_parallel.py -q` 全绿（5 用例）
- [x] 5. 压力复验：`pytest tests/test_edge_import_parallel.py -q` 连跑 5 次 + 在 `--maxWorkers` 等价负载下跑一次（同时起前端 vitest）确认不再假红
- [x] 6. 后端全量 `uv run pytest -q`；`openspec validate edge-import-parallel-test-determinism` → 提交 → 归档 → push
