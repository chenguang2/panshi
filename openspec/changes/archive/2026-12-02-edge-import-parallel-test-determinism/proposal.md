# Proposal

## Why

`backend/tests/test_edge_import_parallel.py` 的两条并行化回归用例用**墙上时钟**断言并行度：

- `TestConnectionParallel::test_parallel_latency_under_serial_sum`：9 路 `sleep(0.3)`，断言 `elapsed < 1.5s`；
- `TestFetchEdgeDataParallel::test_parallel_latency_under_serial_sum`：7 路 `sleep(0.3)`，断言 `elapsed < 1.2s`。

这类断言把「机器有多快/负载多高」混进了「实现是否并行」的判定。实测证据（2026-12-02）：全量 pytest 与前端 vitest/构建并发时该用例失败（`3300 passed / 1 failed`），单独连跑 3 次全部通过（5 passed × 3）。也就是说它会在**代码完全正确**时随机报红，而且一旦报红，看日志的人无法区分「并行化退化」与「机器忙」——这正是最坏的一种测试噪声：把真实回归淹没在假红里。

## What Changes

- 用**确定性并行探针**替换墙上时钟断言：所有被探测的取数腿在一个 `threading.Barrier(participants)` 处会合，测试断言「全部 legs 同时在场（`peak == participants`）且栅栏未被破坏（`error is None`）」，完全不依赖机器速度与负载；串行实现必然触发 `BrokenBarrierError` → 确定性失败。
- 断言并行**参与者数量**（test_connection 9 / fetch_edge_data 7），比原断言更严格：只要实现退化成 `max_workers` 不足或分批执行，即时红。
- 加一条**反向验证**用例：串行调用探针必须被捕到（防止探针本身空转恒绿）。
- 语义用例（关键路失败 → success False、可选路失败不阻塞、单路失败记 warning）保持不变，仅把 `sleep(0.01)` 保留用于失败路径的时序错开。

## Capabilities

### New Capabilities

（无——`skip_specs: true`，纯测试健壮性，无产品行为变化）

### Modified Capabilities

（无）

## Impact

- 仅 `backend/tests/test_edge_import_parallel.py`：删两条时钟断言、加确定性探针与参与者数量断言、加反向验证。
- 生产代码零改动（`edge_import_service.test_connection / fetch_edge_data` 原样）。
- 移除的回归能力：不再验证「绝对耗时数字」；由「全部 9/7 路同时在场」替代（更强且确定性）。
