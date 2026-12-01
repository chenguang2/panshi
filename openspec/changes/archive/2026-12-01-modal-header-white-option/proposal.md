# Proposal

## Why

modal_header 已有 `tint`（淡 accent 底，默认）与 `solid`（品牌色实底）两形态；用户验收后裁决追加第三形态——**白头部**（即首轮对比中「方案 B · 现代标准升级」的白头部：surface 白底 + 深字标题/描述 + 描边 chips + muted ×），作为部署可选项，供不同部署按观感取舍。默认值维持 `tint` 不变。

## What Changes

- `appearance.modal_header` 枚举扩展为 `solid | tint | white`：`white` = 头部白底（`var(--surface)`）+ 深字标题/描述 + 描边 chips + muted ×（与 tint 共用文字/chips 配色，仅头部底色不同）；默认仍 `tint`；前端根类 `modal-header-white`（tint 无类）。
- 校验/热加载/透出/前端接线全部复用既有管线；`AppearanceConfig` 类型与 features store 白名单同步扩展。
- 守卫：mockupParity 头部形态断言补 white 规则（手写壳 + AppModal）；backend 测试补 white 用例。
- 设计稿 `modal.html` 三选一小样扩为四选一（含 white）。

## Capabilities

### Modified Capabilities

- `modal-shell`「头部双形态与部署级开关」（标题保留，正文扩展）：追加 `white` 形态——`solid | tint | white` 三值。

## Impact

- `backend/app/core/features.py`、`backend/features.yaml`、`backend/tests/test_features.py`。
- `frontend/src/style.css`、`frontend/src/stores/features.ts`、`src/views/__tests__/mockupParity.source.test.ts`、`docs/ui/Live-Artifact-5/proposal-c/modal.html`。
