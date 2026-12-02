# Proposal

## Why

第二轮复核对账后有两条「登记但未动」的遗留项，用户 2026-12-02 批准一并处理（XL-10 改代码、XL-09 只做登记）：

- **XL-10（`in_inventory` 未知语义）**：`EdgeAutostart.vue:998` 在节点缺失自启动记录时 `n.in_inventory ?? false`，把「未知」当「不在清单」→ 三操作按钮置灰并提示「节点不在 ansible 主机清单」。真实触发窗口是「拉完节点列表、还没拉自启动记录」之间新加节点的竞态（亚秒级、刷新自愈），但提示会误导用户；后端 POST 本身已有准确中文 400，放行后用户看到的是真实原因。
- **XL-09（SSE 事件词表无单点）**：平台有 14 条 `text/event-stream` 端点、两种事件形状（裸行流 `{line,percent}` / 结构化 `{type,...}`），词表分散在后端各 yield 与前端各消费方，只有迁移流在 `types/database.ts` 有判别联合。今天不会坏（生产方与消费方一一对应），但**新增一条流照抄错模板就会静默失效**（事件被当普通日志行、或按 type 解析恒不触发 → UI 卡在「初始化中」），而 SSE 是本项目历史上最易翻车的层（断连 CancelledError、finally 只允许同步、词表错配）。

## What Changes

- **XL-10**：`EdgeAutostart.vue` 的兜底改 `?? true`（未知不禁用）；新增组件测试钉死「缺记录的节点按钮不置灰、有记录且 `in_inventory=false` 的节点置灰」。
- **XL-09（只登记，不改运行代码）**：
  - 新增 `docs/design/sse-event-catalog.md`：登记 14 条流的「端点 → 形状 → 事件词表 → 前端消费方 → 终态语义」，并给出两条纪律（新增端点必须登记；同一流内禁止混用两种形状造成嗅探歧义）；
  - 新增守卫 `backend/tests/test_sse_catalog_guard.py`：AST 扫描 `app/` 里返回 `text/event-stream` 的路由函数，**双向比对**目录中的机器可读清单（新增未登记 → 红；删除后残留 → 红）；
  - `AGENTS.md` 增加一条约定指向该目录与守卫。
- **显式不做**：不统一 14 条流的形状（改造面覆盖安装/部署/迁移/中继/自启动/任务中心全部长任务链路，收益仅为去掉前端嗅探，风险与收益不匹配）。等真要新增第 15 条流时再以它为样板逐步收敛。

## Capabilities

### New Capabilities

（无——`skip_specs: true`）

### Modified Capabilities

（无——行为仅 XL-10 一处兜底语义变化，无 spec 级需求变化）

## Impact

- **前端**：`views/EdgeAutostart.vue`（1 行）+ 新测试文件
- **后端**：仅新增守卫测试（零运行代码改动）
- **文档**：`docs/design/sse-event-catalog.md`、`AGENTS.md`
- **测试**：`backend/tests/test_sse_catalog_guard.py`、`frontend/src/views/__tests__/EdgeAutostartInventoryPrecheck.test.ts`
