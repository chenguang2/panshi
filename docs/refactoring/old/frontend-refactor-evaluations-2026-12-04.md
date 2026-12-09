# 前台系统重构 · 评估项结论存档（2026-12-04）

> 批复队列的殿后评估项（json 编辑器合并评估 / P2-7 两处 page_size 裁决）产出。评估为只读分析，零代码改动；结论已回写 `frontend-refactor-inventory-2026-12-04.md` 勘误二。评估证据基于当日代码实测。

## 评估一：JSON 编辑器「双库」合并评估（P2-5-json）

**现状核实（修正盘点表述）**：`PluginEditorDrawer.vue` 引 `json-editor-vue`（组件 `JsonEditorVue`，6 处模板用点：:19/:138/:174/:325/:361/:418）与 `vanilla-jsoneditor`（**仅 import `Mode` 枚举**，3 处：`textMode` 常量 :457、`jsonEditorMode` ref :682）；`usePluginConfigSync.ts` 仅注释提及、无 import。

**关系真相**：不是两套竞争库——`json-editor-vue` 的运行时依赖即 `vanilla-jsoneditor ^3.0.0` + `vue-demi`（Vue2/3 适配），即「**引擎 + 官方 Vue 封装**」共生。包体 9.8M（引擎）+ 4M（svelte，引擎构建框架）+ 956K（封装）属同一栈；bundle 中引擎只加载一份（两个 import 解析到同一模块），**无重复负担**。盘点 P2-5「包体与升级面翻倍」的表述不成立。

**备选方案与判定**：

| 方案 | 内容 | 判定 |
|---|---|---|
| A 维持现状 | 双直接依赖声明，`Mode` 从引擎 import | **采纳**——直接依赖声明使 import 合法（常见姿势），类型有真实价值 |
| B 微收敛 | 删 `vanilla-jsoneditor` 直接依赖，`Mode` 改本地字面量类型 `'text' \| 'tree' \| 'table'`（约 3 行） | 可行但 ROI 极低：依赖清单少一项，包体**零变化**（传递依赖仍在）；按 #101「触碰才改」口径，下次触碰该文件依赖时顺手做 |
| C 弃封装直用引擎 | 重写 6 处模板为 vanilla 命令式 API | **否决**——真实重构成本、零收益，丢 Vue 响应式绑定 |

**结论：不立项**（P2-5-json 结案）。

## 评估二：P2-7 两处 page_size=500 裁决

**① `SslGenerateDialog.vue:512`——误报级**：调的是**集群作用域**端点 `/clusters/{id}/ssl`（`cluster_ssl.py` 的 `router = APIRouter(prefix="/clusters/{cluster_id}/ssl")`），其 `list_ssl_certificates(cluster_id)` 处理器**无分页参数**（`select` 全量、无 limit/offset，实测签名只有 cluster_id + db）——前端传的 `page_size: 500` 被 FastAPI 静默忽略，端点恒返回全量，**零截断风险**。残余仅一行误导性参数；删除属 3 行顺手批，不删亦无害（若未来后端给该端点加分页，此行才变成真截断，届时归后端变更管辖）。

**② `useMetricsFilter.ts:50`——零现实风险模式债**：调全局 `/clusters` 端点（真分页，`page_size: int = Query(200, ge=1, le=MAX_PAGE_SIZE)`）单页取 500。集群数 ≤18（AGENTS #257 接受语境）距 500 上限差 28 倍，截断**不可达**；为 18 个集群做分页循环属过度设计。

**结论：两处保留不收敛**；SslGenerateDialog 的无效参数删除挂「触碰才改」（与 #101 同口径）。
