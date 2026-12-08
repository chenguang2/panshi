# 磐石 Gateway 全站现代化重构 · 阶段 5 实施路线图（2026-12-08）

> 前置：方向 B（中度现代化）已批准；配色/音阶/功能层裁决见 `modernization-proposal-2026-12-08.md`。
> 本文：五批次编排定稿——每批一个 openspec 变更，风险升序，逐批验收放行。
> 验收门（每批相同）：真实页面截图 + 相关守卫全绿 + `vue-tsc -b` EXIT 0 + 全量 vitest 零失败 + `openspec validate --all` 收口。

| 批 | openspec 变更 | 范围（差距） | 主要守卫/基线同步面 | 状态 |
|---|---|---|---|---|
| ① | `frontend-token-foundation` | G1 排版音阶+中文字体回退 / G2 暗色 token 集 / G3 z·动效 token / G6 数字三件套规格 / G10 动效分级 | mockupParity（4 处字号断言）、toastOverlayZIndex（var 解析）、proposal-c theme.css（D-3 授权同步）、新增 theme 源码守卫 | **已立项，待放行** |
| ② | `frontend-feedback-components` | G7 骨架屏 / G9 EmptyState / G8 焦点环 + reduced-motion | 新组件守卫；各列表页接线逐页回归 | 未立项 |
| ③ | `frontend-power-features` | G4 ⌘K 命令面板 / G5 待发布聚合页 / G13 长表单 TOC | 新权限键双端注册（test_security_guard + permissionGroups）、pageHeaderActions、新守卫（索引同源） | 未立项 |
| ④ | `frontend-page-skeleton-modernization` | G12 四页返正 / G14 L3 页重建 + 基线回填 | mockupParity、pageHeaderActions、modalShellUnification、#91 基线清单 | 未立项 |
| ⑤ | `sidebar-ia-refresh` | G15 侧栏 IA 中度重排（D-2b） | permissionGroups.source.test、AppSidebar.test、sidebarActiveGuard | 未立项 |

**批次纪律**（沿用既定节奏）：
1. 每批示例页（如需视觉裁决）先落 `docs/ui/tmp/`，定稿后基线进 proposal-c（#91/#100）；
2. 每批 openspec 立项 → 我停等放行 → 实施 → 验收报告 → 你放行下一批（#281 门禁）；
3. 存量 hex / scoped 字号按「触碰才改」顺带（#101），不立专项；
4. 卡片页语言不动（G11 维持）；后端零改动（G5 纯前端聚合）。
