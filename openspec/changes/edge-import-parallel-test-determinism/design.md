# Design

## D1 · 为什么是栅栏而不是「放宽阈值」或「重试」

| 方案 | 判断 |
|---|---|
| A 把 `< 1.5s` 放宽到 `< 2.4s` | 否决。仍依赖机器速度与负载，只是推迟假红；且阈值越接近串行基线（2.7s），分辨力越低 |
| B 失败自动重跑（pytest-rerunfailures） | 否决。掩盖而非消除；且重试会让「真回归」也变绿（慢 3 次都超时？） |
| C 按机器性能标记（`@pytest.mark.slow` / skip） | 否决。等于放弃该回归 |
| D **栅栏会合 + 参与者计数** | **采纳**。把「是否并行」变成结构性质：所有 legs 必须同时在场。与机器快慢、CPU 竞争无关；串行实现必然超时 → 确定性红 |

## D2 · 栅栏参数与失败语义

- `threading.Barrier(participants, timeout=T)`：`participants` 取该流程的 leg 数（test_connection 9 / fetch_edge_data 7，与 `ThreadPoolExecutor(max_workers=N)` 一致）。
- `T = 3s` 远大于正常会合耗时（微秒级），又小于 pytest 全局 `--timeout=90`；串行时首个调用等待 3s 后打破栅栏，其余立即拿到 `BrokenBarrierError`，用例在 3s 内确定性失败。
- 探针**吞掉并记录**异常（`self.error`）而不是抛出：`edge_import_service` 的 `run()` 会把腿内任何异常转成「该路失败」，抛出去会让失败信息变成 `success=False`，掩盖真正原因（并行退化）。测试直接断言 `probe.error is None`。

## D3 · 反向验证（防探针空转）

新增 `test_probe_detects_serial_calls`：用 `participants=2, timeout=0.2` 的探针顺序调用两次 `enter()`，断言 `error` 是 `BrokenBarrierError` 且 `peak == 1`。这条用例保证探针本身能区分串行与并行——否则「探针恒不报错」会让主用例永远绿（范式同 `tests/test_sse_catalog_guard.py` 的反向验证）。

## D4 · 保留与放弃的断言

- **保留**：语义用例原样（关键路失败 → `success False`、可选路失败不阻塞、单路失败记 warning）；这些与时间无关。
- **放弃**：绝对耗时数字（`elapsed < 1.5s` / `elapsed < 1.2s`）。它想表达的「并行化生效」被 D 方案以更强形式覆盖；想表达的「用户感知变快」应属性能基准，不该放在单元回归里（需要受控环境与基线，另立项）。
