# Tasks

## 1. parity 预检 + 行为锁单测（TDD）

- [x] 1.1 parity 预检：四组输入双库对照——① 真实结构样本**解析结果一致**；② 多文档**两库均抛**（YAMLException vs YAMLParseError，同落 catch 固定文案）；③ 锚点/别名一致；④ 1.1 标量变体（yes/0777/日期）实测**也一致**（js-yaml v4 默认 core schema 无 1.1 布尔化）；⑤ **空串分歧**（js-yaml 抛错 vs yaml@2 返回 null）——不可达：空/纯空白在解析前已被前置分支拦截。结论：全部可达路径行为一致（脚本 /tmp/opencode/yaml-parity.mjs）
- [x] 1.2 RED→GREEN：单测全分支断言；跑红（模块不存在）；实现后 **12/12 全绿**。其中一处**测试期望修正**（非实现修正）：列表根经 `typeof [] === 'object'` 落「缺少必填字段: deploy」分支——原函数既有怪癖，行为锁如实钉住并在用例注明

## 2. 提取 util + EdgeEnv 接线（GREEN）

- [x] 2.1 新建 `src/utils/edgeEnvValidate.ts`（`import { parse } from 'yaml'`，逐字迁移全部分支与固定文案）；1.2 单测 **12/12 全绿**
- [x] 2.2 `EdgeEnv.vue` 接线：删 `validateFields` 本地实现与 js-yaml import、调用点（唯一，:715）改 `validateEdgeEnvConfig`；`npx vitest run src/views/__tests__/EdgeEnv.test.ts` **57/57 全绿**；grep `validateFields|js-yaml|yamlLoad` 零残留

## 3. 卸依赖 + 零残留核验

- [x] 3.1 `npm uninstall js-yaml` EXIT 0：package.json 恰删 1 行、package-lock 29 行全为 js-yaml 条目（direct spec / node_modules 条目 / bin；eslint 传递依赖未受波及）；全仓 grep 仅剩新文件中描述迁移背景的 3 处注释（零代码引用）

## 4. 验证与收口

- [x] 4.1 `cd frontend && npx vue-tsc -b` EXIT 0（对残留 import 是硬兜底）
- [x] 4.2 `npx vitest run --maxWorkers=4`：252 passed / 254 文件（= 253 + 1 新测试 ✓）；2 个失败文件（UpstreamFormModal / UserList.pagination，均非本批触碰）隔离复跑 **52/52 全绿** → 环境波动（#58 协议），无稳定回归（日志 /tmp/opencode/vitest-batchc.log）
- [x] 4.3 真机抽查（**退化路径 PASS，双证据**）：环境内 8 个集群的节点均不在 Ansible 主机清单（读取不可达，环境事实）→ 证据 A：空内容点发布弹「编辑器内容为空…」证 onPublishClick→util 页面接线（截图 /tmp/opencode/batchc-empty-alert.png）；证据 B：浏览器内 `page.evaluate` 动态 import 真实模块（Vite dev server 产物）直调 `validateEdgeEnvConfig('deploy: [')` → 返回 **'YAML 格式解析失败'**；解析分支另有 12/12 单测行为锁（脚本 /tmp/opencode/batchc-verify.mjs）
- [x] 4.4 提交：范围复核 → `git diff --cached` 对照撰写（package.json/lock 纳入说明）→ 提交后复验（lint-staged 重排风险，#316）；push 按用户指令

## Workflow follow-up

- 归档（openspec archive + push）按用户指令执行，不在本任务内
- 后续队列：评估项（json 编辑器合并评估、P2-7 两处 page_size 裁决）
