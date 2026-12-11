# Proposal: regional-route-config-generator

## Why

各铁路局接入磐石 Edge 的路由配置结构完全相同，只有**内网 ip:port 与对外端口**不同；且每个端口的改写规则里都嵌着**全部 6 个服务**的地址映射（6 条 Location + 14 条 body），任何一处 ip/port 变化都会波及多条路由。人工复制 .md 再逐处替换，漏改一处就表现为某个重定向仍指向内网地址、页面打不开。

## What Changes

在「工具箱」新增工具 **路局路由配置生成**（`regional-config`）：输入 6 个服务的内网 `ip:port` 与对外端口，纯前端生成 **23 条** Edge 直配路由（**name 与现网完全一致**），并导出逐条复制 / 整包 JSON / 交付说明 Markdown。

## 基线（2026-12-11 从上海局现行库核出，不是从文档推）

上海局库共 27 条路由，其中 **6 个端口 23 条**属于本次交付面：

| 端口 | 服务 | 内网地址 | 路由 |
|---|---|---|---|
| 50001 | 用户中心 | 10.5.46.65:9006 | main / index / config-js / static / icon |
| 50002 | 局业务前端 | 10.5.46.65:9112 | main / static / websocket / wss |
| 50003 | 网关 | 10.5.45.65:8091 | main / webosocket / to-index |
| 50004 | 运维菜单 | 10.5.46.65:9003 | main / static / websocket / wss |
| 50005 | 重点旅客 | 10.5.46.65:9004 | main / static / websocket / wss |
| 50008 | keycloak | 10.5.45.65:8180 | main / static / icon |

**地址以 `10.5.46.65` 系列为准**：文档里的 `10.5.12.161` / `10.5.3.105` 是当时后端未上线时的测试地址，现网已改为 46.65，且**没有备用/负载节点**（单上游单节点）。

## 保真度（生成器 vs 现网，逐条自动比对；2026-12-11 按文档裁决后）

| 结果 | 条数 |
|---|---|
| 仅差 `log_process`（现网库全未配，**按文档补齐**——文档每条路由都有 `"log_process": {}`） | 22 |
| `50001-main`：body 16→14 条归一化（合并 50004/50005 重复 `[Hh]ttp` 变体）+ 按文档补 log_process | 1 |
| `50001-config-js`：现网漏配 `server_port`，已按文档补齐（2026-12-11 已同步修正上海局库数据） | 计入上述修正 |

另：上海局库 `50001-config-js` 的空 `vars` 已于 2026-12-11 直接修数（补 `[["server_port","==","50001"]]`），修正后现网与文档一致。

## Impact

- 前端：`utils/tools/regionalConfig.ts`（纯函数）+ `views/Tools.vue` 新条目与面板 + `utils/tools/__tests__/regionalConfig.test.ts`。
- 零后端改动、零网络请求（工具页「0 外发请求」契约不变）。
- 设计页：`docs/ui/tmp/regional-config-generator-preview.html`（v2，含逐条比对表）。
