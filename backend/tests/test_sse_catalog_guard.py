"""SSE 事件目录守卫（XL-09 / refactor-hygiene-two）。

平台有 14 条 ``text/event-stream`` 端点、两种事件形状（裸行流 ``{line, percent}`` /
结构化 ``{type, ...}``），词表此前分散在各端点 yield 与各前端消费方，只有迁移流在
``types/database.ts`` 有判别联合。新增一条流照抄错模板会静默失效（事件被当普通日志行，
或按 type 解析恒不触发），因此以目录 + AST 双向比对钉住：

1. 源码里每条 SSE 路由都必须在 ``docs/design/sse-event-catalog.md`` 的机器可读清单里；
2. 清单里每条都必须在源码里存在（删端点后残留条目同样失败）。

判定「SSE 路由」= 函数体内出现 ``text/event-stream`` 且有 ``@router.<method>(...)`` /
``@app.<method>(...)`` 装饰器；路由前缀由同模块的 ``APIRouter(prefix=...)`` 解析。
"""

from __future__ import annotations

import ast
import pathlib
import re

BACKEND_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_DIR = BACKEND_ROOT / "app"
CATALOG = BACKEND_ROOT.parent / "docs" / "design" / "sse-event-catalog.md"
API_PREFIX = "/api/v1"
_HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
_BLOCK_RE = re.compile(
    r"<!-- SSE-ENDPOINTS:BEGIN -->(.*?)<!-- SSE-ENDPOINTS:END -->", re.DOTALL
)


def _router_prefixes(tree: ast.Module) -> dict[str, str]:
    """收集模块级 ``x = APIRouter(prefix="...")`` 的 prefix（默认空串）。"""
    out: dict[str, str] = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name) or not isinstance(node.value, ast.Call):
            continue
        func = node.value.func
        name = getattr(func, "id", None) or getattr(func, "attr", None)
        if name != "APIRouter":
            continue
        prefix = ""
        for kw in node.value.keywords:
            if kw.arg == "prefix" and isinstance(kw.value, ast.Constant):
                prefix = str(kw.value.value)
        out[target.id] = prefix
    return out


def _sse_routes(app_dir: pathlib.Path = APP_DIR) -> set[str]:
    """扫描 app 目录，返回 ``"METHOD /api/v1<path>"`` 集合。"""
    found: set[str] = set()
    for path in sorted(app_dir.rglob("*.py")):
        src = path.read_text(encoding="utf-8")
        if "text/event-stream" not in src:
            continue
        tree = ast.parse(src)
        prefixes = _router_prefixes(tree)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            segment = ast.get_source_segment(src, node) or ""
            if "text/event-stream" not in segment:
                continue
            for dec in node.decorator_list:
                if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                    continue
                owner = getattr(dec.func.value, "id", None)
                method = dec.func.attr.lower()
                if method not in _HTTP_METHODS or owner not in prefixes:
                    continue
                if not dec.args or not isinstance(dec.args[0], ast.Constant):
                    continue
                route = str(dec.args[0].value)
                full = f"{prefixes[owner]}{route}"
                if not full.startswith("/"):
                    full = "/" + full
                found.add(f"{method.upper()} {API_PREFIX}{full}")
    return found


def _catalog_routes(path: pathlib.Path = CATALOG) -> set[str]:
    text = path.read_text(encoding="utf-8")
    block = _BLOCK_RE.search(text)
    assert block, f"{path} 缺少 <!-- SSE-ENDPOINTS:BEGIN/END --> 机器可读块"
    out: set[str] = set()
    for raw in block.group(1).strip().splitlines():
        line = raw.strip()
        if not line:
            continue
        method, _, route = line.partition(" ")
        out.add(f"{method.upper()} {route.strip()}")
    return out


def _compare(source: set[str], catalog: set[str]) -> tuple[set[str], set[str]]:
    """返回 (源码有但目录缺, 目录有但源码缺)。"""
    return source - catalog, catalog - source


class TestSseCatalogCoverage:
    def test_catalog_block_exists_and_not_empty(self):
        assert _catalog_routes(), "SSE 目录清单为空"

    def test_every_sse_route_is_registered(self):
        missing, _ = _compare(_sse_routes(), _catalog_routes())
        assert not missing, (
            "以下 SSE 端点未登记到 docs/design/sse-event-catalog.md："
            f"{sorted(missing)}（新增流必须登记形状与词表）"
        )

    def test_no_stale_catalog_entries(self):
        _, stale = _compare(_sse_routes(), _catalog_routes())
        assert not stale, f"目录中登记了源码里不存在的端点：{sorted(stale)}"


class TestGuardEffectiveness:
    """反向验证：守卫必须真能抓到漏登记/残留，而不是恒绿。"""

    def test_detects_unregistered_endpoint(self, tmp_path):
        probe = tmp_path / "probe_api.py"
        probe.write_text(
            "from fastapi import APIRouter\n"
            'from fastapi.responses import StreamingResponse\n'
            'router = APIRouter(prefix="/probe")\n\n'
            '@router.get("/stream")\n'
            'async def probe_stream():\n'
            '    """yield text/event-stream"""\n'
            '    return StreamingResponse(iter(()), media_type="text/event-stream")\n',
            encoding="utf-8",
        )
        found = _sse_routes(tmp_path)
        assert found == {"GET /api/v1/probe/stream"}, found
        missing, _ = _compare(found, _catalog_routes())
        assert missing == {"GET /api/v1/probe/stream"}

    def test_detects_unregistered_existing_endpoint(self):
        """目录删掉一条真实端点 → 该端点被判「未登记」（不依赖当前目录是否干净）。"""
        source = _sse_routes()
        catalog = _catalog_routes()
        shared = sorted(source & catalog)
        removed = shared[0] if shared else sorted(source)[0]
        missing, _ = _compare(source, catalog - {removed})
        assert removed in missing

    def test_detects_stale_catalog_entry(self):
        """目录里多出一条源码中不存在的端点 → 判「残留」（不依赖当前目录是否干净）。"""
        ghost = "GET /api/v1/ghost/stream"
        _, stale = _compare(_sse_routes(), _catalog_routes() | {ghost})
        assert ghost in stale
