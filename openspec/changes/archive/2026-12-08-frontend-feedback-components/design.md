# Design: frontend-feedback-components

## D1 EmptyState 组件契约

- Props：`icon`（StrokeIcon 名，缺省 `inbox`）、`title`（必填）、`description?`、`ctaText?`；事件 `action`；插槽 `default`（描述区富内容兜底）。
- 几何：垂直居中列，图标 28px `--muted`、标题 13px/600、描述 11.5px→**12.5px**（音阶）、CTA 复用 `.btn.btn-secondary.btn-sm` 既有类（不新建按钮形态）。
- 与批次④ L3 重建的关系：EmptyState 是组件原语，批次④把 L3 页空态统一换装；本批只接试点页。
- 守卫：`EmptyState.test.ts`（行为：三件套渲染/最小形态/action 事件/暗色无硬编码——jsdom 断 props 与类名，不跑样式层叠）+ `emptyStateWiring.source.test.ts`（试点页 `#emptyText` 槽内必须用 `<EmptyState`，禁回退 antd 默认插画）。

## D2 骨架屏

- **动画**：`@keyframes feedback-pulse { 50% { opacity: .45 } }`，周期 **1.6s**（环境动画节奏，不占用交互过渡三档 `--dur-*`——300ms 呼吸是频闪不是呼吸）；`@media (prefers-reduced-motion: reduce)` 下 `animation: none`。底色 `color-mix(in oklch, var(--muted), transparent 82%)`（暗色自动跟随）。
- **TableSkeleton**：props `rows`（默认 6）/`cols`（默认 5）；表头条 + 行条（行高 38px 对齐 `padding 10×12 + 13px 行高` 几何，±2px 容差）；列宽用渐变百分比避免每列等宽的机械感。
- **CardGridSkeleton**：props `count`（默认 8）；复用 `.card-grid` 容器类（#78 单点，断点自动一致）+ 卡片壳占位（头部条 + 两行条）。
- **StatSkeleton**：props `count`（默认 4）；指标卡壳占位（大数条 + 标签条）。
- **触发契约（proposal D-2）**：接线模式 = `v-if="firstLoading"` 包骨架、`v-else` 包表格/网格；`firstLoading` 为页内新增计算态（loading && 数据空）。翻页/筛选保持 else 分支不变。
- 守卫：`feedbackComponents.source.test.ts`（组件存在性 + pulse 挂 var token + reduced-motion 块 + 底色 color-mix 无 hex + 试点页 firstLoading 契约）+ 组件测试各一。

## D3 焦点环

- 规则（style.css 全局追加，紧邻浮层层级阶梯块后）：

```css
:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
```

- **antd 双环核对清单**（实现时逐类真机核对，命中即加排除）：a-button（自带 focus shadow）→ 若双环明显，加 `.ant-button:focus-visible { outline: none }` 类豁免；a-input/a-select 自带 accent 边框 → 同理豁免。豁免原则：antd 已提供等价可见焦点态的不加环；自绘类（.btn/.link-btn/.op-pub/.n-act/.mi/.op-btn/.f-chip）全部吃全局环。
- **守卫**：`focusRing.source.test.ts`——① 全局规则存在且引用 var(--accent)；② 反向验证（删规则→红、改字面量 hex→红、复原→绿）；③ 豁免清单与实现同步（豁免注释登记）。
- reduced-motion 不需要专项（无动画属性）。

## D4 试点接线清单（本批回归范围）

| 页 | 骨架 | EmptyState | 回归点 |
|---|---|---|---|
| RouteList | TableSkeleton | ✓ | 首载/翻页/筛选三态 + 搜索 |
| UpstreamList | TableSkeleton | ✓ | 同上 |
| NodeList | TableSkeleton | ✓ | 同上（含分组视图） |
| StreamProxyList | CardGridSkeleton | ✓ | 首载/切换集群/筛选 |
| Dashboard | StatSkeleton | — | 首载四卡 |

## D5 风险与回退

- 骨架替换发生在「数据空 + loading」，最坏回退 = 删 v-if 分支（无残留状态）。
- 焦点环最坏回退 = 删全局规则；豁免清单是唯一需要逐类核对的面。
- mockupParity 不受影响（三列表页表头/行几何不动，骨架是 loading 态专属）。
