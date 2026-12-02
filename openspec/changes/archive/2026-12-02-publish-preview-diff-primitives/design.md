# Design

## D1 · 收编到 `drift_detection` 而不是「让 preview 调 `diff_edge_payload`」

`diff_edge_payload(baseline, actual)` 返回 `{removed, changed}`，是**三分类**（一致 / 缺失 / 不同）。预览需要的两件事与它不同：

| 需求 | 语义 | 能否用 diff 表达 |
|---|---|---|
| `collect_leaf_values` | 把**候选**展平成 `path → value`（不比较、只枚举） | 不能。diff 只在「值不等/缺失」时产出条目 |
| `collect_added_paths` | **候选有、基线无**的子树（类型不匹配也算 added） | 近似但不能：diff 把类型不匹配放进 `changed`，且 diff 是「基线驱动」方向相反 |

若强行改写 diff 的划分（把类型不匹配从 `changed` 挪进 `removed`），会改动漂移检测的分区语义——那才是真的风险。所以收编目标定为「**规则同处、实现同源**」：两个原语与 `diff_edge_payload` 住在同一模块，白名单/mask/路径构造规则集中一处，docstring 互相引用并声明唯一差异。

## D2 · 为什么原语放在 `drift_detection` 而不是 `config_diff`

- `BASE_WHITELIST` 定义在 `drift_detection.py:42`，`publish_preview` 已从该模块 import；
- `diff_edge_payload` 也在该模块（`config_diff.py` 是「DB 值 vs Edge 值」的等价比较族，不是 payload 遍历族）；
- 放 `config_diff` 会让 preview 同时依赖两个对比模块，反而增加认知成本。

## D3 · 行为冻结的证明方式（特征化测试）

搬移类改动的风险是"看着一样、边界不同"。做法：

1. 新测试文件先 **import 旧私有函数**（`publish_preview._leaf_values/_diff_added`），把 6 组边界用例的**精确期望值**写死（嵌套 dict/list、白名单跳过、mask、空容器、列表变长、类型不匹配）；
2. 跑一次确认绿（证明期望值取自现状，不是我编的）；
3. 搬移后把 import 改成新公开函数，**期望值一个字不改**再跑——绿即证明等价；
4. 同时跑既有 `test_drift_diff.py` / `test_publish_preview.py`，确认口径与编排都没动。

## D4 · 不做的事

- 不让 `diff_edge_payload` 改调新原语（会牵连漂移检测的三分类与均匀性过滤）；
- 不动 `mask_fields` 的判定函数（`_is_masked` 仍按「路径末段」判定，SSL `private_key` 依赖该行为）；
- 不动 preview 的 `same_count` / `added` 呈现（前端零改动）。
