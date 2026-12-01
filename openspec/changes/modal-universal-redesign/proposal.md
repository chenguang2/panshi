# Proposal

## Why

全站弹窗壳已统一手写 `.modal-overlay > .modal` 四件套（41 文件）与 AppModal（antd 复刻），但存在五处缺陷/漂移：① 无进场动效、遮罩无 frosted（设计稿 theme.css 的上浮动画从未落到产品）；② 头部淡蓝底观感偏旧，用户已裁决升级为「品牌色实底 + J 元信息 chips」定稿形态（modal.html）；③ 尺寸档失守——共享 600/800 之外有 NodeList/ClusterList/UserList scoped 700、EdgePackManagementDialog 640；④ AuditLog「归档清理」弹窗是全站唯一旧 `modal-card/modal-title` 结构；⑤ **两套主色并存**：App.vue 的 antd `colorPrimary` 仍是默认蓝 `#1890ff`，产品 accent 是青 `oklch(56% 0.16 210)`，antd 原生组件（复选框/下拉焦点/分页高亮）与自绘组件双色。另：用户裁决 modal 头部形态（实底/淡底）作为**部署级外观基线**可经 features.yaml 选择——与 system-branding 完全同构。

## What Changes

- **壳升级（style.css 共享层单点，产品 + AppModal 同步）**：
  - 遮罩 `oklch(0% 0 0 / 45%)` + `backdrop-filter: blur(2px)`；
  - 进场动效 fade + `translateY(8px) scale(.98)` 220ms（v-if 挂载即动画，keyframes 实现；`prefers-reduced-motion` 退化为瞬显）；退场不动画（卸载即消失，可接受）；
  - 分层软阴影（近影 + 远景两层）替代单层 shadow-lg；
  - **基座 = 淡 accent 底**（accent-bg + fg 标题 + muted 描述 + bordered chips，默认 tint）；`html.modal-header-solid` 根类切品牌色实底白字（solid 变体）；
  - 元信息 chips 原语 `.modal-meta/.chip/.warn` 进共享层（水平排列右对齐 + wrap 兜底，供弹窗渐进接入）；
  - 尺寸四档 `m-sm 420 / m-md 600 / m-lg 800 / m-xl 1000`，`.modal-wide` 保持为 lg 别名（向后兼容）。
- **部署级开关（features.yaml appearance 命名空间，与 branding 同构）**：`appearance.modal_header: solid | tint`（默认 tint，2026-12-01 用户裁决「solid 不行」）；严格校验（未知键 / 非法值 / 非映射 → 报错退出）；mtime 热加载；`GET /system/features` 透出；前端 features store 读后按值挂/摘 `modal-header-solid` 根类（页面刷新生效，与 branding 同语义）。
- **尺寸漂移清退**：NodeList/ClusterList/UserList 三处 scoped `.modal-wide{700}` 与 EdgePackManagementDialog `640` 就近迁移到标准档；AuditLog 旧 `modal-card` 结构归一为标准四件套。
- **antd 主色对齐**：`colorPrimary` 从 `#1890ff` 改为产品 accent 精确 hex（oklch 换算），复选框/下拉焦点/分页高亮回归品牌色。
- **chips 代表接入（共享出口单点，渐进式非全量）**：UserList 删除确认（自绘壳）+ useClusterUtils 三个确认出口——`showDeleteConfirm` 默认后果 chips（`不可撤销`(warn) + `审计·保留`，调用方可 `metaChips` 覆盖为域语义）、`showNodeDeleteConfirm`（`不可恢复` + `白名单·下次发布移除`）、`showNameConfirm` 透传——一处接入全站删除确认即刻可见；表单类 chips 需逐页动态上下文（新建类对象在提交前未知），渐进补齐不作验收项。
- **守卫**：mockupParity 新增 modal 段（两套头部规则 / 尺寸四档 / antd 主色 / appearance 键）；backend test_features.py 增 appearance 校验用例（镜像 branding）。

## Capabilities

### Added Capabilities

- `modal-shell`——通用弹窗壳解剖（底座/头部双形态/尺寸四档/危险确认 footer 形态）+ `appearance.modal_header` 部署级开关 + 尺寸与旧结构清退 + antd 主色对齐。

## Impact

- `backend/app/core/features.py`：appearance 常量 + 校验函数；`backend/features.yaml`：appearance 示例与注释。
- `frontend/src/style.css`：壳升级块；`frontend/src/App.vue`：colorPrimary + 根类接线。
- `frontend/src/views/NodeList.vue`、`ClusterList.vue`、`UserList.vue`、`EdgeClient.vue`(EdgePack) 、`AuditLog.vue`：漂移清退与 chips 接入。
- `frontend/src/views/__tests__/mockupParity.source.test.ts`、`backend/tests/test_features.py`：守卫与用例。
- 验证：vue-tsc + 定向 vitest + backend pytest（features）+ 真机 Playwright 双态截图（solid/tint）；后端代码改动后全量重启（#325）。
- 非目标：通用主题系统（token 化收敛/暗色模式/换色相）——appearance 命名空间为其预留扩展点，单独立项；chips 全量铺开。
