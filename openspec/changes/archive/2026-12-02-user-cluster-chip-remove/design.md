# Design

## D1 · 为什么不是「让 × 也走 toggleCluster」

`toggleCluster` 的语义是「勾选/取消勾选**弹窗草稿**」，它的对端是 `confirmPicker` / `cancelPicker`（取消必须整体还原快照）。标签 `×` 是「从**已选集合**里删掉这一项」，两者作用对象不同。

让 `×` 复用一个「按 id 翻转」的函数，等价于给同一函数两种语义——这正是本 bug 的成因（标签列表渲染 `selectedClusterIds`，事件却改 `pickerDraft`）。所以按对象拆两个函数：

| 交互 | 函数 | 作用对象 |
|---|---|---|
| 弹窗内单条勾选 | `toggleCluster(id)` | `pickerDraft`（草稿） |
| 弹窗内分组全选/反选 | `toggleGroup(clusterList)` | `pickerDraft`（草稿） |
| 弹窗「确认」 | `confirmPicker()` | `selectedClusterIds ← pickerDraft` |
| 弹窗「取消」 | `cancelPicker()` | 丢弃草稿 |
| **表单标签 ×** | **`removeSelectedCluster(id)`** | **`selectedClusterIds`（已选集）** |

## D2 · 为什么 `removeSelectedCluster` 同时清草稿

虽然 `openClusterPicker()` 每次都会 `pickerDraft = [...selectedClusterIds]` 重置，理论上标签 × 不必碰草稿；但保持两条列表一致可以避免「弹窗开着（视觉上被遮挡）时标签被删」这类边界路径留下脏草稿，也让将来若有人去掉重置逻辑时不会静默出错。代价是一个 `indexOf`。

## D3 · 不做的事

- 不把标签 `×` 改成 `<button>` / 加 `role`（a11y 改进属另一批，本次只修行为）；
- 不动选择弹窗的暂存/取消/分组逻辑（既有用例「集群 picker 取消还原」覆盖该语义）。
