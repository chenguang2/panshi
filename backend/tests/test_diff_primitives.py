"""字段遍历原语的特征化测试（publish-preview-diff-primitives）。

背景：`publish_preview._leaf_values` / `_diff_added` 是 `diff_edge_payload` 规则的
「镜像实现」（白名单跳过、mask 脱敏、列表按 `[i]` 建路径），三处各写一遍且无测试
钉住一致性。本文件先对着**旧私有实现**把 6 组边界行为写死，收编到
`drift_detection.collect_leaf_values / collect_added_paths` 后**期望值一字不改**再跑——
绿即证明搬移等价（不是重新设计语义）。

唯一已知划分差异（docstring 已声明）：类型不匹配的节点在 `collect_added_paths` 里算
「候选独有」（整棵子树记 added），而 `diff_edge_payload` 把它记进 `changed`。
"""

from app.services.drift_detection import collect_added_paths, collect_leaf_values


class TestCollectLeafValues:
    def test_nested_dict_and_list_paths(self):
        obj = {"uri": "/a", "plugins": {"limit": {"rate": 5}}, "methods": ["GET", "POST"]}
        assert collect_leaf_values(obj, set(), set()) == {
            "uri": "/a",
            "plugins.limit.rate": 5,
            "methods[0]": "GET",
            "methods[1]": "POST",
        }

    def test_whitelist_fields_are_skipped(self):
        obj = {"id": 7, "name": "x"}
        assert collect_leaf_values(obj, {"id"}, set()) == {"name": "x"}

    def test_mask_fields_are_masked_not_skipped(self):
        obj = {"key": "SECRET", "name": "n"}
        assert collect_leaf_values(obj, set(), {"key"}) == {"key": "******", "name": "n"}

    def test_masked_field_wins_over_whitelist(self):
        # 实现细节：白名单只在「不在 mask 里」时跳过；同名字段进 mask → 保留并脱敏
        obj = {"key": "SECRET"}
        assert collect_leaf_values(obj, {"key"}, {"key"}) == {"key": "******"}

    def test_empty_container_produces_no_leaves(self):
        assert collect_leaf_values({"a": {}, "b": []}, set(), set()) == {}

    def test_root_scalar_uses_empty_path(self):
        assert collect_leaf_values("x", set(), set()) == {"": "x"}


class TestCollectAddedPaths:
    def test_new_key_records_whole_subtree(self):
        new = {"a": 1, "b": {"c": 2}}
        old = {"a": 1}
        assert collect_added_paths(new, old, set(), set()) == {"b": {"c": 2}}

    def test_longer_list_records_extra_indexes(self):
        assert collect_added_paths([1, 2, 3], [1], set(), set()) == {"[1]": 2, "[2]": 3}

    def test_type_mismatch_records_subtree_as_added(self):
        # 与 diff_edge_payload 的唯一划分差异：这里算「候选独有」，diff 里算 changed
        assert collect_added_paths({"x": {"y": 1}}, {"x": 5}, set(), set()) == {"x": {"y": 1}}

    def test_whitelist_fields_are_skipped(self):
        assert collect_added_paths({"id": 1, "name": "a"}, {}, {"id"}, set()) == {"name": "a"}

    def test_mask_fields_are_masked(self):
        assert collect_added_paths({"key": "S"}, {}, set(), {"key"}) == {"key": "******"}

    def test_nested_new_key_inside_existing_subtree(self):
        new = {"checks": {"active": {"http_path": "/health"}}}
        old = {"checks": {"active": {}}}
        assert collect_added_paths(new, old, set(), set()) == {"checks.active.http_path": "/health"}
