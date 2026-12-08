# Design: frontend-power-features

## D1 ⌘K 动作层

- **命令注册表** `utils/commandRegistry.ts`：`PaiCommand { id; title; keywords?: string; section: 'pages' | 'actions'; run: () => void }`；单点数组导出，GlobalSearch 消费。禁业务页自行注册（D-1）。
- **GlobalSearch 升级**（不替换既有键盘交互）：结果分「页面 / 动作」两段（段头 11px mono muted），过滤沿用 filterNavEntries 的匹配逻辑扩展到 commands（title + keywords 不分大小写包含）；↑↓ 循环跨段、Enter 执行（页面 → push，动作 → run() + 关面板）；段内计数徽标。
- **首批动作**：① 切换暗色/亮色（`data-theme` setAttribute —— 批次①桥已通 MutationObserver）；② 打开待发布聚合页（跳转类，与页面段重复但作为动作语义保留高频位）；③ 跳集群子页（输入集群名 → 该集群 路由/节点/上游 三深链，动作条目按集群动态生成，上限首屏 3 × 集群数）。集群名数据源 = clusters store（已加载则零请求）。
- **守卫**：`commandRegistry.source.test.ts`（单点注册 + GlobalSearch 双段渲染 + 键盘行为不回退）；既有 GlobalSearch 测试若存在则同步。

## D2 待发布聚合页

- **路由/入口**：`/pending-changes`（name: PendingChanges，meta.permission: 'clusters'，静态核心页不进 featureRouteMap）；侧栏「核心功能」组「统一管理」之后新增项（AppSidebar navSections + permissionGroups 同步——若 permissionGroups 键覆盖断言要求，clusters 键已存在无需新键，D-2）。
- **数据**：集群列表一次拉取；每带展开/进入视口时逐域拉取该集群 `routes/upstreams/stream-proxies/plugin-configs/global-rules/plugin-metadata/ssl-certificates/static-resources`（page_size=500 单页，fetchAllPages 兜底 total 校验），pending 判定 = `updated_at > published_at`（与各页 chips 同口径，#264）。并发上限 4（简单信号量），带内骨架渐进填充。
- **行解剖**（对齐已批准示例页 modernization-pending-changes.html）：域名 chip + 资源名 + `v4 → v5` 版本箭头（读 config_version？v1 简化为 updated_at 时间戳 + 域 chip，版本箭头待批次③实施时按数据可得性定，示例页形态保留）→ 行尾「差异」（publish-preview API）与「发布」（useClusterUtils.executePublish）。
- **空带**：集群无任何 pending → 带折叠为「已全部发布 ✓」一行（EmptyState 不上带级，页面级空态 = 全平台无 pending 时 EmptyState）。
- **守卫**：`pendingChanges.source.test.ts`（路由注册 + 侧栏项 + 拉取走 fetchAllPages/共享工具 + pending 口径 updated_at>published_at）+ 页面测试（带渲染/空带/行动作桥接）。

## D3 长表单 TOC

- **FormToc.vue**：props `items: { id; title }[]`；右侧 sticky rail（宽 132px，11px，当前项 accent + 左条 2px）；scroll-spy = IntersectionObserver（rootMargin -40% 触发）；点击平滑滚动到锚点（`scrollIntoView({ behavior: 'smooth', block: 'start' })`，reduced-motion 自动降级 auto）。
- **接线**：RouteFormModal / PluginEditorDrawer（表单模式）字段集分组补 `id="form-sec-*"` 锚点；`v-if` 显示阈值 = 分组数 ≥6 或表体 scrollHeight ≥ 2×可视高（mounted 后测一次）。
- **共存**：不与既有校验定位冲突（校验滚动 scrollIntoView 第一错误项，优先级高于 TOC spy 短暂覆盖——spy 在 800ms 内让位，实现细节留 tasks）。
- **守卫**：`formToc.source.test.ts`（组件契约 + 两表单接线 + 阈值条件）。

## D4 风险与回退

- GlobalSearch：升级纯增量（既有导航段保留），最坏回退 = 移除 commands 段渲染。
- 聚合页：纯新增页；懒加载失败域 → 带内「该域加载失败 · 重试」行内按钮，不阻塞其他域。
- TOC：锚点 id 与既有 DOM 无冲突（form-sec- 前缀）；最坏回退 = 阈值调高（组件 prop 可调）。
