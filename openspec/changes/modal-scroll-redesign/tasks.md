# Tasks: modal-scroll-redesign（首批 ①②③⑤）

## 1. RED：守卫先行

- [x] 1.1 新增 `frontend/e2e/modal-fit.spec.ts`：1366×768 打开四弹窗（添加节点 / 新建集群 / 生成证书 / 集群详情），断言 `.modal-body` `scrollHeight <= clientHeight`；实现前跑一遍确认 4 例全红（①②③⑤ 均现滚）

## 2. ① NodeFormModal

- [x] 2.1 body 重排 4 行两栏（集群│状态 / IP│SSH / 服务│管理 / OpenResty│Edge），整行禁用后果 hint；全部 `node-form-*` 类名与 formErrors 保留
- [x] 2.2 状态 a-select → 「启用│禁用」分段选择（原生 button + aria-pressed，v-model `form.status` 1/0 不变，不拉伸）
- [x] 2.3 同步既有测试选择器（NodeList.test / NodeList.scoped.test / e2e 中 node-form-status 交互）→ 目标 vitest 全绿

## 3. ② ClusterFormModal

- [x] 3.1 body 重排：名称│显示名称、分组│所属区域两行两栏，Admin Key / 描述全宽；分组与区域下拉宽度保持半宽
- [x] 3.2 ClusterFormModal 相关 vitest 全绿

## 4. ③ SslGenerateDialog

- [x] 4.1 宽度升 m-lg（`.modal-wide`）；算法/集群/CA 悬挂行收敛为 5 行两栏（CA│有效期配对，CA 提示压单行）
- [x] 4.2 「高级选项」collapse-header 加 muted 内容摘要「mTLS · 客户端证书」；折叠结构/默认态/v-model 不动
- [x] 4.3 SslGenerateDialog 既有 vitest 全绿（含既有 flaky 用例隔离复跑定性）

## 5. ⑤ ClusterDetailModal

- [x] 5.1 短值详情行改两栏 scoped `.detail-grid`（label 88px），描述全宽，资源统计不动
- [x] 5.2 相关 vitest 全绿

## 6. 收口验证

- [x] 6.1 `npx playwright test modal-fit` 全绿（RED→GREEN）
- [x] 6.2 `npx vue-tsc -b` 零错误；四组件 vitest + NodeList/ClusterList/SSL 相关既有用例全绿
- [x] 6.3 1366×768 四弹窗截图存 `verification/`（对照 mockups 打 ✓/≠ 表）
- [x] 6.4 `openspec validate modal-scroll-redesign` 0 error
