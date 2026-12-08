# Tasks: frontend-feedback-components

## 1. TDD 组件契约先行（RED）

- [x] 1.1 `components/__tests__/EmptyState.test.ts`：三件套渲染 / 最小形态 / action 事件 / 无硬编码色值断言；验证 RED
- [x] 1.2 `components/__tests__/TableSkeleton.test.ts` + `CardGridSkeleton.test.ts`：几何与 props；验证 RED

## 2. 组件实现（GREEN）

- [x] 2.1 `components/EmptyState.vue`（D1 契约；CTA 复用 .btn.btn-secondary.btn-sm）
- [x] 2.2 `components/TableSkeleton.vue`（pulse + --dur token + reduced-motion 降级）
- [x] 2.3 `components/CardGridSkeleton.vue`（复用 .card-grid 容器类）
- [x] 2.4 `components/StatSkeleton.vue`
- [x] 2.5 style.css：`@keyframes feedback-pulse` + 骨架底色 token 化；验证 1.x 转 GREEN

## 3. 焦点环（G8）

- [x] 3.1 style.css 全局 `:focus-visible` 规则（2px var(--accent) + offset）
- [x] 3.2 antd 双环真机核对（a-button/a-input/a-select），命中即豁免并登记注释
- [x] 3.3 `focusRing.source.test.ts`（存在性 + 反向验证：删规则红 / 改 hex 红 / 复原绿）

## 4. 试点接线（D4 清单，逐页回归）

- [x] 4.1 RouteList / UpstreamList：firstLoading 契约 + TableSkeleton + EmptyState（#emptyText 槽）
- [x] 4.2 NodeList：同上（核对分组视图空态）
- [x] 4.3 StreamProxyList：CardGridSkeleton + EmptyState
- [x] 4.4 Dashboard：StatSkeleton 四卡
- [x] 4.5 `feedbackComponents.source.test.ts` + `emptyStateWiring.source.test.ts` 守卫（试点页接线钉死）

## 5. 验证与收口

- [x] 5.1 `npx vue-tsc -b` EXIT 0
- [x] 5.2 全量 vitest 零失败（负载预检 #58）
- [x] 5.3 真机验证：试点页三态（首载骨架/数据/空态）+ 键盘 Tab 焦点环走查 + 暗色跟随；截图存档
- [x] 5.4 `openspec validate --all` 0 error 收口 + tasks 勾选
