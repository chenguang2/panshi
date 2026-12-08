# Tasks: login-layout-variants

## 1. 配置与 store

- [x] 1.1 features.yaml：`appearance.login_layout` + `appearance.login_features`（as-built 迁移：与 login_layout 同居 appearance，用户实测两次错置 branding 后裁决）
- [x] 1.2 features store 透出：`loginLayout`（非法值告警回落 classic）+ `loginFeatures`（未配置 → 内置三条，utils/loginFeatures.ts 单点）
- [x] 1.3 store 断言（非法回落 / 默认三条 / 自定义透出）

## 2. Login 双布局

- [x] 2.1 Login.vue：双模板分支（classic = B 原版精修含 Bearer 点行；split = C 分屏消费 loginFeatures + 窄屏断点）；表单逻辑共享
- [x] 2.2 批次④断言按分支修订（Bearer 检查限定 split 分支；classic 恢复装饰）+ 双布局渲染测试
- [x] 2.3 真机：features.yaml 切 split → C 形态（含窄屏退化）；切回 classic → B 形态；两形态登录流全链回归

## 3. 验证与收口

- [x] 3.1 `npx vue-tsc -b` EXIT 0 + 全量 vitest 零失败（负载预检 #58）
- [x] 3.2 `openspec validate --all` 收口 + tasks 勾选
