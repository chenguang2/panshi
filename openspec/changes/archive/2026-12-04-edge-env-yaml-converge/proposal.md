# Proposal

## Why

`js-yaml` 在全仓（src/scripts/e2e）的**唯一**生产用点是 `EdgeEnv.vue:666` 的 `validateFields`（edge.env 编辑内容发布前校验），而仓库标准 YAML 库是 `yaml`（v2.9.0，`utils/tools/convert.ts`、`utils/tools/yaml.ts` 两用点）——双 YAML 库并存使包体与升级面翻倍（盘点 P2-5-yaml，2026-12-04 用户批复方案 A/B/C 中的 yaml 先行批）。换库可全透明：`validateFields` 的 catch 返回**固定文案**「YAML 格式解析失败」（不透出解析器错误文本），校验只查结构（`deploy → http → edge/admin → listen` 数组与 `addr` 端口字符串），YAML 1.1↔1.2 标量类型差异不进入任何校验分支。

## What Changes

- 提取 `EdgeEnv.vue` 私有函数 `validateFields` → 新建 `src/utils/edgeEnvValidate.ts` 导出 `validateEdgeEnvConfig(content: string): string | null`（**逐字迁移**全部校验分支与固定文案；内部 `import { parse } from 'yaml'`，与 utils/tools 同款姿势）
- `EdgeEnv.vue` 接线：删除本地 `validateFields` 实现与 `import { load as yamlLoad } from 'js-yaml'`，调用点改 `validateEdgeEnvConfig`
- 新增单测行为锁：全分支断言（合法配置 → null；缺 `deploy` / `deploy.http` / `edge.listen` / `admin.listen` 各自文案；listen 非数组/空；`addr` 端口非法文案含「第 N 项」「1-65535」；`unix:` 前缀跳过；根非对象 →「配置内容格式错误」；坏 YAML / 多文档 →「YAML 格式解析失败」；空内容 →「编辑器内容为空…」）
- 双库 parity 预检（实施第一步）：对真实 edge.env 样本（`backend/tests/test_cluster_edge_env.py:81`）+ 多文档 / 锚点别名 / 1.1 标量变体，node 脚本双库解析对照并记录结论
- `npm uninstall js-yaml`（package.json + package-lock 同步移除直接依赖）；全仓零残留 import 核验

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——校验结果与全部提示文案逐字不变（catch 为固定文案），仅解析器实现与依赖收敛；`.openspec.yaml` 设 `skip_specs: true`。）

## Impact

- `frontend/src/views/EdgeEnv.vue`（删本地实现 + 换 import）、新文件 `src/utils/edgeEnvValidate.ts` + `src/utils/__tests__/edgeEnvValidate.test.ts`
- `frontend/package.json` / `package-lock.json`（移除 js-yaml 直接依赖；lock 中 eslint 系的传递条目由 npm 自行决策，非本变更管辖）
- 验证面：parity 预检记录 + 单测全分支 + EdgeEnv.test.ts 复跑 + `vue-tsc -b` + 全量 vitest（波动判定）+ 真机抽查（/edge-env 坏 YAML → 发布 → 固定文案提示）
