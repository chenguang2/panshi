# login-layout-variants Specification

## Purpose

登录页双布局（login-layout-variants）：classic（原版实现，默认）与 split（分屏叙事）经 features.yaml appearance.login_layout 配置选择；分屏品牌面能力介绍经 appearance.login_features 可配置。认证契约（AGENTS #1）与表单逻辑两布局完全共享。

## Requirements

### Requirement: Login 双布局配置选择

Login 页 SHALL 支持 `classic`（原版精修单卡）与 `split`（分屏叙事）双布局，经 `features.yaml appearance.login_layout` 选择，默认 `classic`；非法值 SHALL 告警并回落 classic。两布局 SHALL 共享同一表单逻辑与认证契约（#1 id、记住我、强制改密弹窗、认证流零改动）。

#### Scenario: classic 布局渲染

- **WHEN** login_layout = classic（或缺省/非法回落）
- **THEN** 渲染原版精修单卡（含 🔑 Bearer 点行装饰）

#### Scenario: split 布局渲染

- **WHEN** login_layout = split
- **THEN** 渲染分屏叙事（左品牌面 + 右表单），且无 Bearer 装饰

#### Scenario: 认证契约两布局一致

- **WHEN** 任一布局下登录成功（或触发强制改密）
- **THEN** 行为与批次④重建完全一致（id/记住我/弹窗/认证流）

### Requirement: 登录能力介绍可配置

split 布局的品牌面介绍 SHALL 可经 `appearance.login_features`（icon/title/desc 数组，与 login_layout 同居 appearance；as-built 迁移）配置；未配置 SHALL 使用内置三条（多集群统一纳管 / 发布先看差异 / 待发布一站审阅，均无门控能力）；条目缺 title SHALL 被忽略（容错）。

#### Scenario: 默认三条

- **WHEN** login_features 未配置
- **THEN** 品牌面渲染内置三条

#### Scenario: 自定义三条

- **WHEN** login_features 配置自定义条目
- **THEN** 品牌面按配置渲染（缺 title 条目忽略）
