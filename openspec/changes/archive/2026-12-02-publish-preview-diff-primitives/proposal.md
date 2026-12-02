# Proposal

## Why

`services/publish_preview.py` 里有两段「镜像 `diff_edge_payload` 规则」的私有实现：

- `_leaf_values`（:344）：把候选载荷展平成叶子路径，供「一致字段行」与 `same_count`；
- `_diff_added`（:369）：收集「候选独有字段」（相对上次发布基线新增）；
- 另有 `_masked_at`（:340）：`drift_detection._masked` 的逐字复制。

两处 docstring 都自认「镜像 diff_edge_payload 走法」。规则（白名单跳过、mask 脱敏、列表按 `[i]` 建路径）在三份代码里各写一遍——改一处口径（例如白名单是否含 `key`、列表越界怎么记）必须同时改两处，且**没有任何测试钉住「两处一致」**。原裁决为「保留（注释契约）」，2026-12-02 用户改为「收编」。

## What Changes

- 在 `services/drift_detection.py`（diff 规则的唯一归属模块）新增两个公开原语：
  - `collect_leaf_values(obj, whitelist, mask_fields)`；
  - `collect_added_paths(new_side, old_side, whitelist, mask_fields)`；
  实现即现有两段的等价搬移（逐字节一致），docstring 写明方向、白名单/mask 规则、与 `diff_edge_payload` 的**唯一已知划分差异**（类型不匹配的节点算 `added`，而 `diff_edge_payload` 把它算 `changed`）。
- `publish_preview.py` 删除 `_leaf_values` / `_diff_added` / `_masked_at`（约 50 行），改 import 前者；`_masked_at` 调用点换成 `drift_detection._masked`。
- 新增特征化测试 `tests/test_diff_primitives.py`：先把旧私有函数的行为钉成期望值，再切换到新公开函数断言同一批期望——**期望值一字不改**即证明搬移无行为变化。

## Capabilities

### New Capabilities

（无——`skip_specs: true`，纯内部收编）

### Modified Capabilities

（无）

## Impact

- 后端：`services/drift_detection.py`（+2 函数）、`services/publish_preview.py`（−50 行、import 调整）。
- 前端：无（预览接口的 added/same_count 输出不变）。
- 测试：新增 `tests/test_diff_primitives.py`；既有 `test_drift_diff.py` / `test_publish_preview.py` 必须全绿（口径未变）。
