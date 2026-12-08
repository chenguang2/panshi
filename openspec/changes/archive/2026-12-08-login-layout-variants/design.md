# Design: login-layout-variants

## D1 配置形态

```yaml
appearance:
  login_layout: classic     # classic（原版精修单卡，默认） | split（分屏叙事）
  login_features:           # 可选；未配置用内置三条（as-built：与 login_layout 同居 appearance）

    - { icon: "◈", title: "多集群统一纳管", desc: "集群 / 节点 / 上游 / 路由一站式配置管理" }
    - { icon: "⇄", title: "发布先看差异", desc: "保存 ≠ 发布：变更先预览，版本可回滚" }
    - { icon: "✓", title: "待发布一站审阅", desc: "跨集群待发布内容集中核对与发布" }
```

- features store：`loginLayout` computed（非法值/缺省 → `'classic'` + 告警）；`loginFeatures` 取数点 = `appearance.login_features`（as-built 迁移），normalize 单点 `utils/loginFeatures.ts`。
- 校验：login_layout ∈ {classic, split}；login_features 条目缺 title 时该条忽略（容错不崩溃）。

## D2 Login.vue 双布局

- 模板：`v-if="loginLayout === 'split'"` → C 分屏结构（左品牌面消费 loginFeatures + 右表单）；`v-else` → B 原版精修单卡（含 Bearer 点行）。
- **表单逻辑共享**：formState / validateForm / handleLogin / fieldErrors / ForceChangePasswordDialog / #username、#password id / showPassword —— 两布局引用同一份逻辑与 id（每布局各一套 input DOM，但 id 唯一因布局互斥渲染 ✓）。
- classic 分支 = B 设计稿（原版 1:1 + 六条材质精修：双层光晕/两层投影/logo 辉光/渐变分隔线/渐变按钮/聚焦光环）；split 分支 = C 设计稿（左叙事光晕面 + 右白卡，窄屏 `@media (max-width: 900px)` 隐藏左面退化单卡）。

## D3 测试修订（批次④断言按分支范围）

- 原「`not.toContain('Bearer')`」→ 拆分支：classic 分支块**含** login-token-hint（恢复原版装饰）；split 分支块**不含** Bearer（正则提取 split 模板段校验）。
- 新增：双布局渲染测试（loginLayout 两种取值 → 各自特征节点存在：classic `.login-token-hint` / split `.b-left`）。
- features store 断言：login_layout 非法值回落 classic；login_features 未配置 → 内置三条。

## D4 守卫面

- `loginLayout.source.test.ts`：features.yaml 两键存在 + store 透出 + Login 双分支 + 断言修订生效。
- 真机：features.yaml 改 split → 登录页 C 形态；改回 classic → B 形态（mtime 热加载或刷新生效）。
