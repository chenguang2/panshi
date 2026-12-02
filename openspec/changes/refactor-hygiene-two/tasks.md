# Tasks

## 1. XL-10 · `in_inventory` 未知语义

- [x] 1.1 RED：新增 `frontend/src/views/__tests__/EdgeAutostartInventoryPrecheck.test.ts`——节点 A 有记录且 `in_inventory=false`（按钮应置灰）、节点 B 无记录（按钮应可点）；现行代码在 B 上失败
- [x] 1.2 GREEN：`EdgeAutostart.vue:998` `n.in_inventory ?? false` → `?? true`（未知不禁用），注释说明「后端 POST 有准确中文 400」
- [x] 1.3 定向验证：该测试 + `EdgeAutostart*` 同族用例全绿；`vue-tsc -b` 0 error

## 2. XL-09 · SSE 事件目录（只登记不改运行代码）

- [x] 2.1 新增 `docs/design/sse-event-catalog.md`：14 条流逐条登记端点/形状/事件词表/前端消费方/终态语义 + 两条纪律 + 机器可读清单块
- [x] 2.2 新增守卫 `backend/tests/test_sse_catalog_guard.py`：AST 提取 `text/event-stream` 路由（含 `APIRouter(prefix)` 拼接），与清单块**双向比对**；附一条反向验证（构造未登记端点应被抓到）
- [x] 2.3 `AGENTS.md` 增约定：新增/删除 SSE 端点必须同步目录（守卫会红）
- [x] 2.4 验证：`uv run pytest tests/test_sse_catalog_guard.py -q` 绿；故意删一条目录项 → 守卫红（反向验证后恢复）

## 3. 收口

- [x] 3.1 全量收口：后端定向 + 前端 `vitest` 全量 + `vue-tsc -b` + `npm run build`
- [x] 3.2 `openspec validate refactor-hygiene-two` 0 error → 提交 → 归档
