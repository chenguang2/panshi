# Proposal: login-layout-variants（Login 双布局 · 配置可选）

## Why

登录页重设计迭代（2026-12-08）：A 方向被否（「还不如原版」），B 方向（原版 1:1 精修）与 C 方向（分屏叙事）均已出设计页并获内容认可（C 左面三条介绍已按用户要求换为无门控核心能力）。用户裁决：**B/C 共存，经配置选择**，默认 `classic`（B）；C 的三条介绍顺带可配置化。

## What Changes

1. **`features.yaml` 新增**：`appearance.login_layout: classic | split`（默认 `classic`；mtime 热加载，accent 预设同款机制）；`appearance.login_features`（可选数组 icon/title/desc，未配置用内置三条——多集群统一纳管 / 发布先看差异 / 待发布一站审阅）。**as-built（2026-12-08 实施期迁移）**：login_features 原设计放 branding，用户实测两次把它与 login_layout 一起放 appearance 触发严格校验退出——裁决迁入 appearance 与 login_layout 同居（登录页两处旋钮一处找）。
2. **features store 透出**：`login_layout`（非法值启动告警 + 回落 classic）与 `login_features`（内置默认合并）。
3. **Login.vue 双布局分支**：`classic` = B 原版精修（1:1 复刻 + 六条材质精修，含 🔑 Bearer 点行回归）；`split` = C 分屏叙事（左品牌面 + 右表单，窄屏断点退化单卡）；**表单逻辑/认证流/#1 id 契约/强制改密弹窗两布局完全共享**。
4. **测试修订**：批次④的「无 Bearer」断言按分支范围修订（Bearer 检查限定 split 分支；classic 分支恢复原版装饰）；新增双布局渲染测试。

## 决策记录

- D-1：默认 `classic`（用户裁决）。
- D-2：login_features 内置三条为默认（多集群统一纳管 / 发布先看差异 / 待发布一站审阅，均无门控能力）。
- D-3：这不是 feature gate（无路由/菜单/API 门控），走 `appearance` 命名空间与 accent 预设同机制，不占 #61 四层接线。
- D-4：Bearer 装饰行**仅存在于 classic 布局**；split 布局保持无装饰（批次④断言按分支范围修订）。

## Capabilities

### 修改

- `login-layout-variants`（新能力）：Login 双布局配置选择契约。

## Impact

- features.yaml（+2 键）、features store、Login.vue（双模板分支）、Login.test.ts（断言修订）、新守卫；认证流零改动。
- 风险：低——纯表现层；两布局共享同一表单行为。
