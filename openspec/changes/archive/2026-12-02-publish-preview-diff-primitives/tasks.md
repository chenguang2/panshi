# Tasks

- [x] 1. 特征化：新增 `tests/test_diff_primitives.py`，**import 旧私有函数**（`publish_preview._leaf_values/_diff_added`）写死 6 组期望（嵌套 dict/list、白名单跳过、mask 脱敏、空容器、列表变长、类型不匹配）→ 先跑绿
- [x] 2. 搬移：`drift_detection.py` 新增 `collect_leaf_values` / `collect_added_paths`（等价实现 + docstring 声明与 `diff_edge_payload` 的唯一划分差异）
- [x] 3. 收编：`publish_preview.py` 删 `_leaf_values`/`_diff_added`/`_masked_at` 并改 import；测试 import 改指新函数，**期望值不改**再跑绿
- [x] 4. 回归：`tests/test_drift_diff.py`、`tests/test_publish_preview.py`、`tests/test_drift_detection.py` 全绿
- [x] 5. 后端全量；`openspec validate publish-preview-diff-primitives` → 提交 → 归档 → push
