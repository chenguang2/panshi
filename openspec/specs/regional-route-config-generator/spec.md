# regional-route-config-generator Specification

## Purpose

工具箱提供「路局配置生成」工具：以上海局现行库（6 端口 23 条路由）为模板基线，输入目标局的服务内网地址与对外端口，纯前端重建全套 Edge 直配路由（含跨服务 Location/body 改写、config.js 与 ws 协议改写），并提供逐条复制、整包 JSON 与交付说明 Markdown 导出。

## Requirements

### Requirement: 工具箱提供路局路由配置生成器

工具箱 SHALL 提供「路局路由配置生成」工具：输入「局名 + 6 个服务的内网 `ip:port` + 对外端口」，生成 **24 条** Edge 直配路由（含内联 `upstream`）。每条路由 SHALL 带 `name`，命名规则为 `<对外端口>-<后缀>`，端口不变时与现网路由名逐条一致。生成 SHALL 在浏览器本地完成，不得发起任何网络请求。

#### Scenario: 默认基线即上海局现网（叠加按文档的有意修正）

- **WHEN** 使用默认输入（地址为 `10.5.46.65` / `10.5.45.65` 系列，端口 50001–50008）
- **THEN** 生成 24 条路由；其中 23 条与上海局库现存路由**结构逐字一致**、仅多 `log_process: {}`（现网全未配，按文档每条路由都有，属有意补齐）；`50001-main` 另因合并两条重复的 `[Hh]ttp` 变体呈 14 条 body 规则（现网 16 条，语义等价）

#### Scenario: 改地址后跨服务改写同步

- **WHEN** 修改任一服务的内网 `ip:port` 或对外端口
- **THEN** 所有引用该服务的改写规则（6 条 Location 与全部 body 规则）同步变更，旧地址零残留

#### Scenario: 非法输入不出结果

- **WHEN** 地址不是合法 `ip:port`、或对外端口重复
- **THEN** 显示中文错误且不生成任何路由

### Requirement: 路由清单与命名对齐现网

工具 SHALL 生成下列 24 条路由，名称与现网一致：
`50001-main / 50001-index / 50001-config-js / 50001-static / 50001-icon`、
`50002-main / 50002-static / 50002-websocket / 50002-wss / 50002-menu-getRouters`、
`50003-main / 50003-webosocket / 50003-to-index`、
`50004-main / 50004-static / 50004-websocket / 50004-wss`、
`50005-main / 50005-static / 50005-websocket / 50005-wss`、
`50008-main / 50008-static / 50008-icon`。

`50002-menu-getRouters` 的 `response_rewrite` SHALL 仅含 `regex_body`（无 Location）：对 4 个附加子服务（50082/50083/50085/50095）逐一生成 `[Hh]ttp` 内网地址规则，其中 50085 SHALL 另有斜杠 `path` 规则且位于其 `[Hh]ttp` 规则之前（次序与现网逐字一致：82 → 83 → path85 → 85 → 95；path 规则替换值无闭合引号，逐字保留现网形态）；路由的 uri / vars / proxy_rewrite / 上游 SHALL 随 50002 服务取值。附加子服务的内网地址与对外端口 SHALL 均可编辑（基线 50082/50083/50085/50095）；子服务端口重复、超出 1–65535、或与 6 个服务端口冲突 SHALL 报错；地址留空 SHALL 视为「本局未部署该子服务」，跳过对应规则（全部留空则不生成本路由）。

范围外路由（`50023`、`50085`、`50095`——子服务自身作为 Edge 对外端口的独立路由）SHALL NOT 生成，并在工具与交付说明中说明原因。

#### Scenario: 清单完整

- **WHEN** 打开工具或导出交付说明（默认输入）
- **THEN** 恰好列出 24 条路由且名称与现网一致

#### Scenario: menu-getRouters 与现网逐字一致（仅差 log_process）

- **WHEN** 4 个附加子服务填上海局默认地址
- **THEN** `50002-menu-getRouters` 的 regex_body 与现网（上海局库 id=24）逐字一致（5 条规则、次序相同），仅多 `log_process: {}`

#### Scenario: 子服务地址与端口联动

- **WHEN** 修改某子服务的内网地址或对外端口
- **THEN** 改写目标端口与规则同步重建且旧值零残留；子服务端口与 6 个服务端口相同、或子服务端口互相重复时报错不生成

#### Scenario: 范围外不误生成

- **WHEN** 生成结果被用于建路由
- **THEN** 不包含 `50023` / `50085` / `50095`

### Requirement: 上游形态对齐现网、log_process 按文档补齐

每条路由 SHALL 使用单上游单节点（权重默认 100），`upstream.timeout` 默认**不下发**（现网为空）。`log_process: {}` SHALL **按文档附加到每条路由**（2026-12-11 用户裁决「按文档来」；现网库全未配，属有意补齐，交付说明与比对表 SHALL 标注）。

#### Scenario: 默认不设置超时

- **WHEN** 未填写高级参数里的超时
- **THEN** 生成的 `upstream` 不含 `timeout` 键，与现网一致

#### Scenario: log_process 按文档附加

- **WHEN** 生成任意路由
- **THEN** `plugins` 含 `log_process: {}`；与现网库比对时该差异被归类为「按文档补齐」而非错配

### Requirement: 导出

工具 SHALL 支持逐条复制、整包 JSON 下载、`<局名>-路由配置.md` 下载；Markdown SHALL 含「服务与地址」表、「上游清单」表与全部路由小节。

#### Scenario: 交付说明可直接给现场

- **WHEN** 下载 Markdown
- **THEN** 含 6 行服务地址表、6 行上游清单、24 个路由小节

### Requirement: 已知有意修正须可追溯

三类有意修正 SHALL 在工具帮助、比对表与实现注释中说明：① 每条路由按文档补 `log_process`；② `50001-config-js` 按文档补 `["server_port","==","<端口>"]`（现网曾漏配，库数据已于 2026-12-11 修正）；③ `50001-main` body 规则 16→14 条归一化（合并重复 `[Hh]ttp` 变体）。

#### Scenario: 比对表标注差异

- **WHEN** 用默认输入查看逐条比对表
- **THEN** 23 条显示「仅差 log_process（按文档补齐）」、`50001-main` 显示规则数归一化 + log_process 补齐，无其他差异

### Requirement: 通用改写规则单独呈现并标注使用范围

工具 SHALL 把 `response_rewrite`（全部 `-main` 路由共用的一份）与 `proxy_rewrite`（同构模板 + 按服务取值）单独呈现：通用 `response_rewrite` 输出一次并列出使用的路由 name；`proxy_rewrite` 给出占位符模板与按服务取值表，并标注使用/不使用的路由。各路由 JSON SHALL 保持完整内联（Edge 直配需要完整对象），呈现拆分 SHALL NOT 改变生成数据。

#### Scenario: 通用 response_rewrite 块与使用范围

- **WHEN** 以上海局基线生成并查看「通用改写规则」区
- **THEN** `response_rewrite` 只输出一份（Location 6 + body 14），标注用于 `50001-main`～`50008-main` 共 6 条路由

#### Scenario: proxy_rewrite 模板与范围

- **WHEN** 查看 proxy_rewrite 块
- **THEN** 给出含 `<内网 ip:port>` 等占位符的模板、按服务取值表，并标注「除 `50003-to-index` 外的 22 条路由使用」

#### Scenario: 交付说明含同一节

- **WHEN** 下载 `<局名>-路由配置.md`
- **THEN** 「## 通用改写规则」节存在且与界面呈现一致
