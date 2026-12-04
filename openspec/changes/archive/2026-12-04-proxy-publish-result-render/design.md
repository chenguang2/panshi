# Design

## Context

见 proposal.md（勘误后的真实残余：两页逐字相同的 45 行 `handleResult` 渲染体）。本批为纯提取收敛：日志逐字不变、`executePublish` 本体零改动。本设计记录四个落位/机制决策与验证路径。

## Goals / Non-Goals

- Goals：发布结果渲染（verbose 形态）单点化；行为锁由单测+守卫承担；`useClusterUtils.ts` 不增逻辑行。
- Non-Goals：不动 `executePublish` 本体与默认渲染；不动 StaticResourceList 第三形态；不做渲染模式化参数（方案 B 已否）；不新增 spec 级行为。

## Decisions

### D1 落位：`src/utils/publishResultRender.ts`，不进 useClusterUtils

`useClusterUtils.ts` 当前 1480 行，已贴 #99④ 的 ~1500 行触发线——**不向其加码**（该裁决要求新增逻辑入内前按判据复核）。新建 util 文件是零争议落位。备选 `src/composables/`（routeLabel 宿主所在）被否：该目录文件全为 `use*` 前缀命名约定，无前缀文件破约定。

跨层依赖说明：渲染器 `import { routeLabel } from '@/composables/useClusterUtils'`（utils→composables 方向，仓库无先例亦无守卫约束；无循环——useClusterUtils 不反向引用本模块；实际消费方（两页）本就已整包引入 useClusterUtils，不产生新重量）。

### D2 类型：从 useClusterUtils 导出，不复制

`PublishResultData`（:846）/ `PublishOptions`（:865）现为模块内 `interface`——加 `export` 关键字（+2 处字符级改动，零逻辑行），渲染器参数类型与 `executePublish` 的 `handleResult` 签名单一同源。**不在 util 里复制结构类型**（防两份漂移，同 #95② 单点哲学）。

### D3 纯迁移语义 + 行为锁

渲染体**逐字搬移**（含 `══════ 节点同步结果 ══════` 头、✅/⏭️/❌ icon 判定、stdout 按行拆分、块间空行、ok/partial/else 终态文案与 progress 置位），唯一外部依赖 `routeLabel`。行为锁由单测五形态承担：

1. `status=ok` → progress.status=success + 「✅ 发布成功」；
2. `status=partial` → exception + 「⚠️ 部分节点发布失败」；
3. 其他 → exception + 「❌ 发布失败」；
4. 节点结果含 message/error/stdout 多行 → 逐行渲染、stdout 空行剔除；
5. `results` 空/缺失 → 「⚠️ 无节点同步结果」；另断言头行（状态/消息/版本）与 ═══ 标记、route 标注（`（经中继）` 形态）。

两页现有组件测试不断言日志文案（已核实）——行为锁完全由上述单测 + 真机目检承担。

### D4 守卫：双断言，TDD 红先行

新守卫 `src/views/__tests__/publishResultRender.source.test.ts`（跨 view 扫描惯例同 clusterNodesFullFetch）：

1. **标记垄断**：`══════ 节点同步结果 ══════` 在 `src/` 生产源码（排除 __tests__）只允许出现于 `src/utils/publishResultRender.ts`；
2. **消费方接线**：`StreamProxyList.vue` / `DnsUdpProxyList.vue` 必须含 `renderProxyPublishResult` 引用。

TDD 顺序：守卫先写、在**未接线**的当前代码上跑 → 必红（两页含内联标记且无引用）→ 接线后复跑全绿。守卫同时钉死 StaticResourceList 不受波及（其紧凑形态不含 ═══ 标记，天然不命中）。

## Risks / Trade-offs

- [utils→composables 跨层 import 无先例] → 无环、无守卫禁止；若未来立分层守卫，本文件是唯一豁免点（渲染器与 routeLabel 同域，语义内聚）。
- [逐字迁移中被顺手「改良」] → 单测断言精确文案（含全角空格与 ═══ 长度）；diff 复核以两页原体为基准。
- [两页接线后 import 遗漏/类型不匹配] → `vue-tsc -b` + 两页组件测试 + 全量 vitest 三重兜底。

## Migration Plan

单提交可整体 revert；实施顺序：1.x 渲染器+单测（RED→GREEN）→ 2 守卫（在未接线代码上 RED）→ 3 两页接线（GREEN）→ 4 全量验证 + 真机目检 → 按用户指令提交与归档。
