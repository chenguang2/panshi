"""并行测试守卫（test-suite-parallel-xdist）。

背景：后端全量测试从串行 10:06 提速到 `-n 4 --dist loadgroup` 约 3 分钟，
做法是把「起子进程 / 绑端口 / 读写仓库真实目录」的文件固定到同一个 xdist
worker 串行执行（`pytest.mark.xdist_group("shared-resources")`）。

两条铁律（spike 实测踩坑，2026-12-11）：
1. `pytestmark` 是模块级普通变量，**二次赋值会静默覆盖**组标记（spike 中
   test_dev_scripts / test_db_backup_api 就是这样丢了标记 → 多个 worker
   同时写 `develop/linux/.stop.sh.out` → FileNotFoundError 五连挂）；
2. 新增危险文件漏打标记不会立刻报错，只会在并行时偶发失败——本守卫前置拦截。
"""

import ast
from pathlib import Path

GROUP = "shared-resources"

TESTS_DIR = Path(__file__).resolve().parent
SELF_NAME = Path(__file__).name

#: 危险信号：出现即必须进串行组（起进程 / 绑端口 / 真实仓库目录）
DANGER_PATTERNS = (
    "subprocess.",
    "_free_port(",
    "socket.socket(",
    "develop/linux",
    "start.sh",
    "stop.sh",
    "backend/data/",
    ".restart.flag",
)

#: 豁免（当前为空；新增豁免必须写明理由，防止守卫随时间失效）
ALLOWLIST: dict[str, str] = {}


def _test_files() -> list[Path]:
    return sorted(p for p in TESTS_DIR.glob("test_*.py"))


def _module_pytestmark_nodes(text: str) -> list[ast.Assign]:
    """模块级 `pytestmark = ...` 赋值节点（类/函数体内的不算）。"""
    tree = ast.parse(text)
    nodes: list[ast.Assign] = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if getattr(target, "id", None) == "pytestmark":
                nodes.append(node)
    return nodes


def _has_group_constant(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Constant) and n.value == GROUP for n in ast.walk(node))


class TestGroupMarkerIntegrity:
    def test_grouped_files_assign_pytestmark_once(self):
        """打了组标记的文件：模块级 `pytestmark` 恰好赋值一次且含该标记。"""
        offenders = []
        for path in _test_files():
            text = path.read_text(encoding="utf-8")
            nodes = _module_pytestmark_nodes(text)
            grouped = any(_has_group_constant(n) for n in nodes)
            if not grouped:
                continue
            if len(nodes) != 1:
                offenders.append(f"{path.name}（模块级 pytestmark 赋值 {len(nodes)} 处，后者会覆盖组标记）")
        assert not offenders, "组标记会被二次赋值覆盖：" + "; ".join(offenders)


class TestDangerousFilesMustBeGrouped:
    def test_dangerous_patterns_are_grouped(self):
        """命中危险模式的测试文件必须打组标记（否则并行时抢端口/抢目录）。"""
        offenders = []
        for path in _test_files():
            if path.name == SELF_NAME or path.name in ALLOWLIST:
                continue
            text = path.read_text(encoding="utf-8")
            hit = next((p for p in DANGER_PATTERNS if p in text), None)
            if hit is None:
                continue
            nodes = _module_pytestmark_nodes(text)
            if not any(_has_group_constant(n) for n in nodes):
                offenders.append(f"{path.name}（命中 {hit!r}）")
        assert not offenders, (
            '以下文件会起进程/绑端口/写真实目录，必须加 pytestmark = pytest.mark.xdist_group("shared-resources")：'
            + "; ".join(offenders)
        )


def test_known_marker_merge_sites_keep_single_assignment():
    """两个原本已有模块级 pytestmark 的文件必须合并成一份赋值（不能并列两份）。"""
    for name in ("test_dev_scripts.py", "test_db_backup_api.py"):
        text = (TESTS_DIR / name).read_text(encoding="utf-8")
        nodes = _module_pytestmark_nodes(text)
        assert len(nodes) == 1, f"{name} 出现 pytestmark 二次赋值（会覆盖组标记）"
        assert _has_group_constant(nodes[0]), f"{name} 丢了组标记"


#: 源码树根常量（测试里用作「把探针写进 app/」的锚点）
APP_TREE_ANCHORS = ("APP_DIR", "APP_ROOT", "SERVICES_DIR", "app_dir", "APP_PATH")


class TestNoProbeWritesInsideSourceTree:
    """探针不得写进 app/：并行时其他 worker 正在 rglob 扫描源码会扫到半写文件。"""

    def test_tests_do_not_write_into_app_tree(self):
        offenders = []
        for path in _test_files():
            if path.name == SELF_NAME:
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                if not any(anchor in line for anchor in APP_TREE_ANCHORS):
                    continue
                if "/" not in line:
                    continue
                window = "\n".join(lines[i : i + 4])
                if "write_text(" in window or "open(" in window:
                    offenders.append(f"{path.name}:{i + 1}")
        assert not offenders, (
            "以下位置把探针/临时文件写进了 app/ 源码树，请改用 tmp_path"
            "（并行执行时会被其他源码扫描守卫读到）：" + "; ".join(offenders)
        )


def test_marker_registered_in_pytest_config():
    """`xdist_group` 必须注册为 marker（否则 `--strict-markers` 下报警）。"""
    config = (TESTS_DIR.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert "xdist_group" in config
