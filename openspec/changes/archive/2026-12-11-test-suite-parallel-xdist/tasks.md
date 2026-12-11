# Tasks: test-suite-parallel-xdist

- [x] 1.1 `pyproject.toml`：dev 依赖加 `pytest-xdist`；注册 `xdist_group` marker
- [x] 1.2 34 个危险文件打组标记（与已有 `pytestmark` 合并，禁止二次赋值）
- [x] 2.1 守卫 `tests/test_parallel_group_guard.py`：赋值唯一性 + 危险模式覆盖
- [x] 2.2 `test_layering_guard` 探针改写到 tmp 目录（不再写 `app/services/`）
- [x] 3.1 AGENTS.md 增约定（`-n 4 --dist loadgroup`；危险测试进组；PG 模式不并行）
- [x] 4.1 串行全量零失败（3404 passed / 10:35）+ 两遍式并行零失败
  as-built：单次 `-n 4 --dist loadgroup` 偶发 1–2 例失败（危险用例与他人并发争全局资源），改为两遍式后稳定——并行遍 `-n 4 -m "not xdist_group"` 2 轮零失败（163.9s / 161.6s），串行遍 `-m xdist_group` 6 轮零失败（144–150s）
