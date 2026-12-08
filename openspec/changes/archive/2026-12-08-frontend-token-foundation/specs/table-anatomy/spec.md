# table-anatomy 变更（frontend-token-foundation）

## ADDED Requirements

### Requirement: 数字列排版三件套

表格的数字/时间/计数列与指标卡大数 SHALL 遵循数字排版三件套：等宽字体（`var(--font-mono)`）+ `font-variant-numeric: tabular-nums` + 右对齐；指标卡大数追加收紧字距（`letter-spacing: -0.01em`）。style.css SHALL 提供共享工具类 `.tnum`（等宽 + tabular-nums）作为接线载体；逐列接线随各页触碰批次推进，不要求一次性全站改造。

#### Scenario: 工具类存在且规格正确

- **WHEN** 检查 style.css 的 `.tnum` 工具类
- **THEN** 包含 `font-family: var(--font-mono)` 与 `font-variant-numeric: tabular-nums`

#### Scenario: 指标卡大数形态

- **WHEN** 指标卡 headline 数字应用三件套
- **THEN** mono 字体、tabular-nums、右对齐、-0.01em 字距，小数点跨行对齐
