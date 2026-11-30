# mockup-parity-verification 变更 Delta

## ADDED Requirements

### Requirement: 时间展示形态统一

全站时间字符展示 SHALL 统一为 dash 家族：纯日期 `YYYY-MM-DD`（`formatDateOnly`）、日期时间 `YYYY-MM-DD HH:mm`（`formatDate`）、含秒 `YYYY-MM-DD HH:mm:ss`（`formatDateTime`/`formatDateTimeDash`）。列表页、详情抽屉、弹窗 SHALL NOT 渲染 slash 形态日期（`YYYY/MM/DD`）。

- 时区语义（naive UTC 解析、Asia/Shanghai 展示）SHALL 保持不变，本要求仅约束字符形态。
- 设计稿（proposal-c）示例数据 SHALL 与实现同形态。

#### Scenario: 日期-only 列统一 dash

- **WHEN** 任一列表页渲染创建时间等纯日期列
- **THEN** 显示 `YYYY-MM-DD` 连字符形态

#### Scenario: 日期时间统一 dash

- **WHEN** 详情抽屉/弹窗渲染含秒时间戳
- **THEN** 显示 `YYYY-MM-DD HH:mm:ss` 连字符形态
