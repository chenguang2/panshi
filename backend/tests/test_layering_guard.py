"""分层守卫（fullstack-refactor-round2 批 B / BE-14）。

背景：``services/batch_delete.py`` 曾以函数级 import 反向依赖
``api/v1/cluster_static_resources.BASE_STORAGE_DIR``——服务层依赖路由层，
既让 API 模块成为常量事实源，也把「改路由文件」变成服务层风险。

守卫两件事：
1. ``app/services/`` 不得出现 ``app.api`` 的 import（注释里提到不算）；
2. 静态资源存储根单一事实源在 ``services/static_storage.py``，且按 AGENTS #39
   的层级口径解析到 ``backend/data/static``（dirname × 3；×4 会退到仓库根）。
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.xdist_group("shared-resources")  # 并行测试：端口/共享目录类用例固定同 worker 串行

import ast
from pathlib import Path

import app.services.static_storage as static_storage

BACKEND_ROOT = Path(__file__).resolve().parent.parent
SERVICES_DIR = BACKEND_ROOT / "app" / "services"


def _iter_py_files() -> list[Path]:
    return sorted(p for p in SERVICES_DIR.glob("*.py") if p.name != "__init__.py")


def _imports_app_api(path: Path) -> list[str]:
    """用 AST 取真实 import（字符串/注释里出现 app.api 不算违规）。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hits: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app.api"):
            hits.append(f"{path.name}:{node.lineno} from {node.module}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("app.api"):
                    hits.append(f"{path.name}:{node.lineno} import {alias.name}")
    return hits


class TestNoServiceToApiDependency:
    def test_services_have_no_app_api_imports(self):
        offenders: list[str] = []
        for path in _iter_py_files():
            offenders.extend(_imports_app_api(path))
        assert offenders == [], f"services 层禁止反向依赖 api 层：{offenders}"

    def test_guard_itself_detects_a_violation(self, tmp_path):
        """反向验证：临时文件里写一条反向 import，守卫应能抓到（防止 AST 逻辑空转）。

        探针必须写在 tmp 目录——曾写在 `app/services/` 内，并行执行时其他
        「rglob 扫描 app/**/*.py」的守卫会扫到半写状态的探针而偶发失败
        （test-suite-parallel-xdist 加固）。
        """
        probe = tmp_path / "_layering_probe_tmp.py"
        probe.write_text("from app.api.v1 import cluster_static_resources  # noqa\n", encoding="utf-8")
        assert _imports_app_api(probe), "守卫未能识别反向 import（AST 逻辑失效）"


class TestStaticStorageSingleSource:
    def test_base_dir_resolves_to_backend_data_static(self):
        expected = (BACKEND_ROOT / "data" / "static").resolve()
        assert Path(static_storage.BASE_STORAGE_DIR).resolve() == expected

    def test_base_dir_is_not_repo_root(self):
        # AGENTS #39：dirname×4 会退到仓库根——此处钉死层级不得漂移
        repo_root = BACKEND_ROOT.parent
        assert Path(static_storage.BASE_STORAGE_DIR).resolve() != repo_root

    def test_api_module_reads_the_shared_constant(self):
        """路由层不得再自持定义：以模块属性动态读取（测试 monkeypatch 单点即生效）。"""
        import app.api.v1.cluster_static_resources as csr

        assert not hasattr(csr, "BASE_STORAGE_DIR"), "路由层不应再定义 BASE_STORAGE_DIR"
        assert csr.static_storage is static_storage
