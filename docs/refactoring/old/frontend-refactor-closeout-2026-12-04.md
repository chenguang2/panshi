# 前台系统重构 · 第一轮收口报告（2026-12-04）

> 执行依据：`docs/refactoring/frontend-refactoring-prompt-2026-12-04.md`（执行提示词）。本轮覆盖阶段 0-5 全流程：基线 → 盘点 → 提案批复 → 三批实施（每批 openspec 立项 → 实施 → 验证 → 归档）→ 殿后评估 → 收口。所有变更经用户逐阶段放行（「实施」「归档+push」等）。

## 一、批次落地汇总

| 批 | openspec 变更（归档位置） | 实现提交 | 内容 | 验证要点 |
|---|---|---|---|---|
| A | `frontend-refactor-batch-a`（archive/2026-12-04-…） | `c0d3ee53` | ① 节点全量守卫双判别点收紧（闭合模板 + `.get(` 邻接，链式换行不再可绕；RED 实证恰中 ClusterDetailModal）+ ClusterDetailModal 收敛 `fetchAllClusterNodes` ② resource-cells 三孤儿组件删除 + 旧符号钉入 zeroConsumerCleanup ③ views/clusters 残留目录清理（测试迁移，src() helper 保留为「不得回流」断言机制）④ AGENTS #101 色值 token 口径 | RED→GREEN、node -e 反向验证、28/28、真机双 PASS（详情弹窗节点列表 + 节点页序号列） |
| B | `proxy-publish-result-render`（archive/2026-12-04-…） | `f7703080` | 代理类（四层/DNS）发布结果渲染单点化：`renderProxyPublishResult` 逐字迁移两页 diff 为空的 45 行 handleResult；`PublishOptions/PublishResultData` 加 export（类型同源） | 5/5 行为锁单测、守卫双红实证、迁移保真 34 行逐行一致、真机发布日志 5 项 PASS（Edge 不可达 error 路径完整渲染） |
| C | `edge-env-yaml-converge`（archive/2026-12-04-…） | `46c022a3` | js-yaml 收敛为标准 yaml 库：validateFields 提取 `src/utils/edgeEnvValidate.ts` + parity 预检 + 卸依赖（package.json −1 / lock −29） | 12/12 行为锁、parity 四组对照（空串分歧不可达论证）、真机双证据（页面接线 + 浏览器内模块直调返回「YAML 格式解析失败」） |

其他提交：`a142449f`（提示词 + 盘点报告存档）、`b7e3d9f5`（提示词第五节对账更新）、`5859f8ac`（盘点 P1-2 勘误）、`7ebdca52`（批 C 归档）、本轮收口 docs 提交。

## 二、殿后评估结论（详见 `frontend-refactor-evaluations-2026-12-04.md`）

- P2-5-json：**不立项**——「双库」实为引擎（vanilla-jsoneditor）+ 官方 Vue 封装共生，无重复负担；微收敛挂「触碰才改」。
- P2-7：**两处保留**——SslGenerateDialog 的 page_size=500 为无效参数（端点无分页恒全量）；useMetricsFilter 零现实风险（≤18 集群 vs 500 上限）。

## 三、盘点勘误（两则，已回写盘点报告）

1. P1-2 误报（三页发布循环早已收敛 executePublish；成因 = #51 旧描述 + 形态误判）→ 批 B 重定为渲染收敛。
2. P2-5-json / P2-7 表述修正（见评估）。
3. 源头治理：**AGENTS #51 已同步改写**（实现面清单 2026-12-04 复核版 + 「勿信条目旧描述、grep 现核」警示），防后续会话重蹈。

## 四、终态回归（收口验证）

| 项 | 结果 |
|---|---|
| `npx vue-tsc -b` | EXIT 0 |
| 全量 vitest（--maxWorkers=4） | 24 failed / 3645 passed（3669 例）——**全部定性环境波动**：失败集 7 文件（useClusterUtils 18 例含 5000ms 超时 + mock 0 次调用型断言）；useClusterUtils 隔离 73/73 绿；RouteList/RouteList.scoped 单独跑绿；PluginMetadataList 隔离一红一绿（文件级间歇）→ 复跑转绿。#58 协议结论：**无稳定回归** |
| `openspec validate --all` | 222 passed / 0 failed |
| git | main 与 origin 同步；工作树仅并行会话文件（docs/other/prompt-2.txt、docs/ui/tmp/） |

## 五、遗留项与去向

1. **测试波动幅度观察（P2-8 维持）**：全会话每轮全量失败集轮换（11→2→3→7→2→24 例），隔离复跑恒绿；单轮最高 24 例（超时型）已超 #58 记录口径（2701 例时代 0–3 例；现 3669 例）。**建议**：若日常全量跑频繁被两位数波动困扰，单独立项调查 testTimeout 预算与 worker 配比（勿在本轮顺手改）。
2. **「触碰才改」挂账（#101 口径）**：存量 260 处硬编码 hex 色值；PluginEditorDrawer 的 vanilla-jsoneditor 直接依赖 + Mode 字面量化；SslGenerateDialog 无效 page_size 参数。
3. **环境事实（非缺陷）**：演示集群 Edge 管理面不可达（发布走 error 路径）；8 集群节点均不在 Ansible 主机清单（edge.env 读取不可达，真机验收走退化路径）。
4. **未立项项**：盘点 P2 各观察项维持原判；后续轮次另起（提示词可复用，使用前按其第五节维护约定对账归档目录）。

## 六、本轮沉淀

- AGENTS.md：#101 新增（色值 token）；#51 改写（实现面现核警示）。
- 新守卫网：clusterNodesFullFetch 正则收紧 + CONSUMERS +1；publishResultRender 标记垄断 + 消费方；zeroConsumerCleanup +3 符号；edgeEnvValidate 行为锁 12 用例。
- 提示词工作流（五阶段门禁 + 波动判定 + 真机验收）经三批全程验证可行；两处设计修正（守卫正则精度 / helper 存废）均按「实施期修正回写 design/tasks」处理。
