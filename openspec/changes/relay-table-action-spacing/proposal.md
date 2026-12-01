# Proposal

## Why

中继区域管理表格视图的行内动作存在间距缺陷（用户实测报告）：「测试」与「下发配置」实际间距 0px——该页 `.action-cell` 容器（RelayGateways.vue 表格分支）是全站唯一没有任何布局规则的行内动作容器（节点/上游/路由页 `inline-flex + gap 2px`、节点任务中心 `flex`、用户管理 `.ops gap 2px`、AnsibleInventory 同款），Vue 模板编译丢弃元素间换行空白后按钮贴死；而「⋯」触发器命中共享层 `margin-left: 6px`（style.css 行内动作解剖规则）成为行内唯一有间距的一对（下发配置↔⋯ = 6px），一行之内一近一远。同页拓扑视图 `.th-actions` 为 `flex + gap 8px` 三钮均匀，无此问题。

## What Changes

- RelayGateways.vue 表格视图 `.action-cell` 补容器解剖（页面 scoped，与路由/上游页同款做法）：`display: inline-flex; align-items: center; gap: 8px`，并将本页 ⋯ 触发器的共享层 `margin-left: 6px` 归零。
- 效果：「测试」↔「下发配置」=「下发配置」↔「⋯」= **8px**，两两等距——与同页拓扑视图（gap 8px）、与节点页「发布→⋯ 有效间距 8px」全站基准（2026-11-22 用户裁决）一致。
- 范围仅此页表格分支：共享层不动（路由/上游页的 gap 2px 是其既有设计裁决，全局加规则会因特异性压过 scoped 而误伤）；拓扑视图本就均匀无需改动。

## Capabilities

### Modified Capabilities

- `relay-region-management`「列表页控制台解剖」：行内动作家族补充间距约定（相邻动作等距 8px）。

## Impact

- `frontend/src/views/RelayGateways.vue`：scoped 样式新增 `.relay-gateways .action-cell` 容器规则 + `.action-trigger-btn` margin 归零。
- `frontend/src/views/__tests__/RelayGateways.test.ts`：补间距解剖断言（源码级）。
- 验证：定向 vitest + 真机 Playwright 量测按钮间距 + 截图。
