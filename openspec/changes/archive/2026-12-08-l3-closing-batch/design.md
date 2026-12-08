# Design: l3-closing-batch

## D1 对齐方法与顺序（按体量升序）

1. **NotFoundView**（41 行，已达标）：仅补源码断言（消费 EmptyState）入既有测试——零模板改动。
2. **R-2**：DbMigrationHistoryCard 548 行 `font-size: 11.5px` → `11px`（音阶归并；R-1 撤销见提案 D-2）。
3. **ClickHouseConfig**（901 行）：#175 约束（运行态配置文件 UI 保存即写）语义不动；表现层审计（字号/色值/token 化）→ 修 → 基线回填 clickhouse-config.html（已存在则更新）。
4. **Tools**（1855 行，工具聚合页）：同法 → 基线 tools.html 刷新。
5. **NodeTaskDetail**（842 行）：#38 域语义不动；表现层审计 → 修 → 基线回填 node-task-detail.html（新建）。

## D2 对齐清单口径（每页统一）

- 字号 ∈ 音阶（{11, 12.5, 13, 15, 17} ∪ 页型特例）；半像素清零（设计裁决在案者除外，如 R-1）
- 色值走 token（var 兜底形态合法）；硬编码 hex 清零（#101）
- 空态/加载态走 EmptyState/骨架族（批次②组件）；按钮/链接走共享类
- 既有测试全绿 + 页面语义零变化

## D3 基线回填

- proposal-c 命名：`node-task-detail.html`（新）、`tools.html`（刷新）、`clickhouse-config.html`（刷新）
- mockupParity：新增三页断言组（基线存在 + 关键值抽查——沿用批次④ metrics 断言的轻量形态）
- NotFoundView：不加基线（404 页无 parity 价值），仅组件消费断言

## D4 风险与回退

- 每页独立提交可独立回退；#38/#175/#19 审计日志等域约束在对齐中显式排除
- NodeTaskDetail 若审计发现大面积偏离（超预期），可拆分为独立后续批（对照清单先行原则）
