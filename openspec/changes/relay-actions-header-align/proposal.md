# Proposal

## Why

中继区域管理表格视图的操作列是全站唯一显式设 `align: 'right'` 的操作列（RelayGateways.vue `columns` 定义）——antd 的列级 align 同时作用于表头与单元格，导致「操作」列名靠右；节点/路由/上游三张标准列表页的操作列均不设 align，表头与单元格一律左对齐（table-anatomy 口径）。用户实测报告：操作列的列名应靠左。

## What Changes

- 移除 RelayGateways 操作列的 `align: 'right'`：表头与单元格回归 antd 默认左对齐，与三张标准列表页操作列同口径。
- 零行为变化：列宽（180）、列配置、行内动作家族均不动。

## Capabilities

### Modified Capabilities

- `relay-region-management`「列表页控制台解剖」：补充操作列表头对齐口径（左对齐，与全站操作列一致）。

## Impact

- `frontend/src/views/RelayGateways.vue`：columns 定义一行。
- 无既有测试反转（无断言钉住该 align）；真机 Playwright 核对表头 text-align。
