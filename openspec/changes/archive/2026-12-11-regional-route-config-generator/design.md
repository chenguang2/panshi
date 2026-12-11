# Design: regional-route-config-generator

## 1. 配置基线（2026-12-11 读上海局现行库，非文档推断）

库内共 **27 条**路由；本次交付面 **6 个端口 23 条**（v2 修正：地址以 46.65 系列为准，原 10.5.12.161 / 10.5.3.105 为后端未上线时的测试地址；**无备用节点**）：

| 端口 | 服务 | 内网地址 | 路由（name） |
|---|---|---|---|
| 50001 | 用户中心 | 10.5.46.65:9006 | main · index · config-js · static · icon |
| 50002 | 局业务前端 | 10.5.46.65:9112 | main · static · websocket · wss |
| 50003 | 网关 | 10.5.45.65:8091 | main · webosocket · to-index |
| 50004 | 运维菜单 | 10.5.46.65:9003 | main · static · websocket · wss |
| 50005 | 重点旅客 | 10.5.46.65:9004 | main · static · websocket · wss |
| 50008 | keycloak | 10.5.45.65:8180 | main · static · icon |

范围外 4 条（不生成，工具内说明）：`50002-menu-getRouters`（改写 50082/50083/50085/50095）、`50023`（10.128.216.161/162:8333）、`50085`（10.3.73.141:85）、`50095`（10.3.67.195:9005）。

部署侧信息（Edge 三节点、VIP、域名）不进路由配置——配置使用 `${scheme}` / `${host}` 运行时变量。

## 2. 规则类型（按现网实测形态）

- **main（通用，`/*`）**：`response_rewrite`（Location 6 条 + body 14 条）+ `proxy_rewrite`。
  body 每条服务：可选 `path` 规则（仅 50001/50002，其响应体含 `"path":"a/b/c/d/port/"`）、`\b[Hh]ttp://ip:port\b`（50001/50002）或 `\bhttp://ip:port\b`（其余）、`\bip:port\b`。
- **static（`/assets/*`、`/resources/*`）、icon（`/favicon.*`）**：**只** `proxy_rewrite`（二进制不改进 body）。
- **websocket（`/socketServer/*`、`/subscribe/*`）**：`enable_websocket: true` + 只 `proxy_rewrite`。
- **wss（`/prod-api/system/dict/data/type/ws_url`）**：`response_rewrite.regex_body = [['\bws://','${scheme#gsub,http,ws}://',0]]` + `proxy_rewrite`。
- **index（`/assets/index-*`）**：`vars` 增加 `['uri','~~','^/assets/index[^/]*\.js$']`；body 1 条（`ws://(${VITE_APP_WEBSOCKET_URL}/socketServer/)` 按协议改写）。
- **config-js（`/config.js`）**：**无 vars**；body 5 条（`var host`、`VITE_APP_BASE_URL`、`VITE_APP_WEBSOCKET_URL` 的两种写法），端口取网关对外端口。注意原库里这些规则的点**未转义**，按原样保留。
- **to-index（`/`）**：`plugins.redirect = {"uri":"/index"}`（无 proxy_rewrite）。
- **无 `log_process`**：现网 23 条路由均未配置该插件（文档示例里的 `"log_process": {}` 并未落地）。

## 3. 生成算法

```
services = [{key, port, addr, pathRule?, ci?}]     // 6 项，默认值 = 上海局现网
commonResponse(services) → {Location[6], regex_body[14]}
proxyRewrite(svc)        → headers{X-Forwarded-Proto, Host, X-Forwarded-Host, X-Forwarded-Port}
configJsResponse(gateway)→ 5 条规则，端口取 gateway.port
upstream(svc)            → nodes{addr: 100}（timeout 默认不含）
route(svc, name, uri, plugins, vars) → {name, uri, vars?, enable_websocket?, plugins, upstream}
routes = 23 条固定规则表
```

要点：**改写规则由 services 数组重建**（不是字符串替换旧地址），因此任何 ip/port 变化天然全量同步，不存在漏改。

## 4. 校验

| 项 | 级别 | 行为 |
|---|---|---|
| `ip:port` 非法（IPv4 四段 0–255 / 端口 1–65535） | 错误 | 不出结果 |
| 对外端口重复 | 错误 | 不出结果（`server_port` 抢路由） |
| 主备端口不一致 | 警告 | 照常生成 |
| 两个服务同一内网地址 | 警告 | 照常生成（改写互相覆盖） |
| 输入与上海局基线完全相同 | 警告 | 「这就是上海局配置，改完再导出」 |

## 5. 保真度验证（设计页内自动比对，2026-12-11 实测）

生成器输出 vs 库内 23 条路由，按 name 比对 uri / vars / enable_websocket / plugins / 上游节点：

| 结果 | 条数 |
|---|---|
| 仅差 `log_process`（按文档补齐，现网全未配） | **22** |
| `50001-main`：body 16 → 14 条归一化 + log_process 补齐 | 1 |

## 6. 决策与裁决建议

- **D-1 输出形态**：只出 Edge 直配 JSON（内联 `upstream`），不做平台两段式（上游实体 + `upstream_id`）。理由：与现场交付一致、可直接 `PUT /edge/admin/routes`；两段式等「一键建到集群」需求出现再说。
- **D-2 端口可改**：可改，默认上海值。
- **D-3 上游形态**：单上游单节点，权重默认 **100**（库里为 100 而非文档里的 1）；`timeout` 默认**不下发**（库里为空，文档样例的 3/3/3 只是示意）。
- **D-4 log_process**（2026-12-11 裁决：按文档来）：每条路由默认附加 `log_process: {}`；现网库全未配属有意补齐，比对表归类标注。
- **D-5 导出**：逐条复制 + 整包 JSON + `<局名>-路由配置.md`。
- **D-5 范围外 4 条**：不纳入（改写目标/上游在 10.3.x 与另一组子服务上），工具与交付说明中列明。
- **D-6 不做一键导入**：工具页契约「0 外发请求」；一键建走路由管理批量导入（另行立项）。
- **D-7 body 规则写法**：保持现网写法（50001/50002 用 `[Hh]ttp`、其余用 `http`），从而与现网 14 条逐条一致；仅 `50001-main` 由 16 条归一为 14 条（合并重复变体）。备选：全端口统一 `[Hh]ttp`（更健壮，但 22 条都会显示「label 差异」，不利于逐条核对）。
- **D-8 config-js 补 server_port**（2026-12-11 裁决：按文档）：文档写明 `[["server_port","==","50001"]]`，现网库为空属录入遗漏——生成侧按文档补齐；上海局库数据已同步修正。

## 7. 测试策略

1. **基线逐字回归**：把上海局三条文档作为夹具，断言生成结果 `JSON.stringify(x, null, 4)` 逐字相等（`config.js` 用例先归一化转义）。
2. **参数化替换**：改一个服务的 ip/port，断言 6 条 Location 与 12 条 body 中该服务条目全部更新、且不残留旧值。
3. **校验**：非法地址/重复端口→不出结果；主备端口不一致→警告。
4. **导出**：Markdown 含对照表 6 行 + 20 个 `### ` 小节。
5. **守卫**：Tools.vue 工具条目注册 + `regionalConfig.ts` 无任何 `api`/`fetch` 引用（纯前端契约）。

## 8. UI 形态（设计页 `docs/ui/tmp/regional-config-generator-preview.html`）

- 位置：工具箱 rail 第 15 项「路局配置」（icon `server`），与 Keepalived 同级；
- 面板：页头（标题 + 用途提示 + 帮助 / 重置为上海局）→ 局名与开关行 → 6 行输入表（服务 / 对外端口 / 内网地址 / 备用地址）→ 高级参数（超时 ×3、权重）→ 汇总 chips（路由数 / 端口数 / Location / body / 多节点数）→ 校验提示 → 导出按钮 → 按端口分组折叠（每组显示端口 + 服务 + 条数 + 内网地址，每条路由可展开 JSON 与复制）。
