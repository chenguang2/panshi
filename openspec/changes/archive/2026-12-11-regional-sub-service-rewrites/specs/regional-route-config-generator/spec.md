# 变更影响：regional-sub-service-rewrites（作用于 regional-route-config-generator 主 spec）

## MODIFIED Requirements

### Requirement: 路由清单与命名对齐现网

工具 SHALL 生成下列 24 条路由，名称与现网一致：
`50001-main / 50001-index / 50001-config-js / 50001-static / 50001-icon`、
`50002-main / 50002-static / 50002-websocket / 50002-wss / 50002-menu-getRouters`、
`50003-main / 50003-webosocket / 50003-to-index`、
`50004-main / 50004-static / 50004-websocket / 50004-wss`、
`50005-main / 50005-static / 50005-websocket / 50005-wss`、
`50008-main / 50008-static / 50008-icon`。

`50002-menu-getRouters` 的 `response_rewrite` SHALL 仅含 `regex_body`（无 Location）：对 4 个附加子服务（50082/50083/50085/50095）逐一生成 `[Hh]ttp` 内网地址规则，其中 50085 SHALL 另有斜杠 `path` 规则且位于其 `[Hh]ttp` 规则之前（次序与现网逐字一致：82 → 83 → path85 → 85 → 95）；路由的 uri / vars / proxy_rewrite / 上游 SHALL 随 50002 服务取值。附加子服务的内网地址 SHALL 可编辑、对外端口 SHALL 固定（50082/50083/50085/50095，Edge 侧交付端口）；地址留空 SHALL 视为「本局未部署该子服务」，跳过对应规则（全部留空则不生成本路由）。

范围外路由（`50023`、`50085`、`50095`——子服务自身作为 Edge 对外端口的独立路由）SHALL NOT 生成，并在工具与交付说明中说明原因。

#### Scenario: 清单完整

- **WHEN** 打开工具或导出交付说明（默认输入）
- **THEN** 恰好列出 24 条路由且名称与现网一致

#### Scenario: menu-getRouters 与现网逐字一致（仅差 log_process）

- **WHEN** 4 个附加子服务填上海局默认地址
- **THEN** `50002-menu-getRouters` 的 regex_body 与现网（上海局库 id=24）逐字一致（5 条规则、次序相同），仅多 `log_process: {}`

#### Scenario: 子服务地址联动与留空

- **WHEN** 修改某子服务内网地址 / 留空
- **THEN** 对应规则同步重建且旧地址零残留 / 该子服务规则不生成（全部留空则不生成本路由）

#### Scenario: 范围外不误生成

- **WHEN** 生成结果被用于建路由
- **THEN** 不包含 `50023` / `50085` / `50095`
