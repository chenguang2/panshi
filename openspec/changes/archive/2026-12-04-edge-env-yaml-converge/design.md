# Design

## Context

见 proposal.md（唯一用点 + 固定错误文案两个关键事实）。本批 = 小提取 + 换库 + 卸依赖，三步均行为保持。本设计记录四个决策与验证路径。

## Goals / Non-Goals

- Goals：YAML 库单点化（全仓只剩 `yaml`）；校验函数可测（私有 → util 导出）；依赖清单瘦身。
- Non-Goals：不动 utils/tools 的 yaml 用点；不改任何提示文案；不处理 json-editor-vue / vanilla-jsoneditor 双编辑器（评估项另行）；不动 EdgeEnv 其余逻辑（读取/发布流）。

## Decisions

### D1 提取为 util 而非原地换库

`validateFields` 是 EdgeEnv.vue 私有函数，无法行为锁（EdgeEnv.test.ts 现零 yaml 断言，已核实）。提取 `src/utils/edgeEnvValidate.ts` 导出 `validateEdgeEnvConfig(content: string): string | null`：

- **逐字迁移**全部分支与文案（空内容提示、四个「缺少必填字段」分支、端口校验循环含「第 N 项…1-65535」、`unix:` 跳过、catch 固定「YAML 格式解析失败」）；
- import 姿势与 `utils/tools/yaml.ts` 同款（`import { parse } from 'yaml'`）；
- 类型沿用现函数形态（`as Record<string, any>` 动态 YAML 结构，不引入新 any）；
- EdgeEnv.vue 的 `onPublishClick`/其余调用点改调 util，删除本地实现与 js-yaml import（含 `Record<string, any> | null` 断言一并随迁）。

### D2 换库透明性论证（为何不改文案不改行为）

1. **错误路径**：`catch { return 'YAML 格式解析失败' }`——固定文案，解析器错误文本不透出；js-yaml 与 yaml@2 对坏输入均抛（多文档：js-yaml 抛 "expected a single document…"，yaml@2 抛 multi-document 错误），同落 catch、同文案。
2. **结构校验**：只消费对象路径（`parsed.deploy.http.edge?.listen`）、`Array.isArray`、`addr` 字符串与端口正则——两库对这些形态解析一致。
3. **1.1↔1.2 标量差异**（`yes/on` 布尔、`0777` 八进制、时间戳→Date）：即便出现类型差异，**不进入任何校验分支**（无值类型断言）；edge.env 由后端生成（真实结构见 `backend/tests/test_cluster_edge_env.py:81`：纯 map/list/字符串），实际不含此类标量。

### D3 parity 预检先行（task 1，证据落 tasks）

node 脚本（frontend 内可双库 import）对四组输入双库解析对照：① 真实结构样本（后端测试 81 行）；② 多文档（`a: 1\n---\nb: 2`）；③ 锚点/别名（`&a/*a`）；④ 1.1 标量变体（`yes` / `0777` / 日期）。记录：结构路径与抛错行为一致；标量差异仅出现在 ④ 且不触及校验分支。此证据先于代码改动产出。

### D4 依赖移除

`npm uninstall js-yaml`（package.json + package-lock.json 同步；npm registry 已全局指向 npmmirror，卸载不触发下载）。移除后：`grep -rn "js-yaml" src scripts e2e` 零命中 + `vue-tsc -b` 兜底（若有残留 import 即模块缺失报错）。lock 内 eslint 系工具链对 js-yaml 的**传递**依赖条目由 npm 自行保留/清理，不手工编辑 lock。

## Risks / Trade-offs

- [1.1 标量差异改变 parsed 值类型] → 校验分支不消费值类型（D2.3）；parity 预检实证记录。
- [yaml@2 对 merge 键（`<<`）默认行为与 js-yaml 不同] → edge.env 后端生成不含 merge 键（真实样本核实）；若未来出现，落 catch 同文案，风险收敛。
- [EdgeEnv.vue 迁移时调用点遗漏] → 仅一个内部调用方（onPublishClick 内 `validateFields(editorContent.value)`，已核实单调用点）+ `vue-tsc` + EdgeEnv.test.ts 复跑。
- [npm uninstall 触动 lock 其余条目] → 提交前 diff 核对 package-lock 变更仅涉 js-yaml 相关条目。

## Migration Plan

单提交可整体 revert（含 package.json/lock 回滚）。顺序：D3 parity 预检 → 单测 RED → util 提取 + EdgeEnv 接线（GREEN）→ 卸依赖 → vue-tsc / 全量 vitest / 真机抽查 → 按用户指令提交与归档。
