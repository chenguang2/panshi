"""SSH 端口全链路透传守卫（ssh-port-threading）。

背景（2026-12-08 用户实测）：节点 SSH 端口设为 1122，读取 edge.env 仍走 22 失败。
审计结论：22 不是写死目标，而是「调用点漏传 ssh_port」后的兜底——除安装链路外
几乎所有节点维度 SSH 调用都没传端口，且 generic_run 曾无该参数。

本守卫用 AST 扫描所有节点维度 SSH 调用点，强制显式携带 ssh_port / ssh_port_map，
防止新调用路径再次回落到默认 22。新增豁免必须进 ALLOWLIST 并写明理由。
"""

from __future__ import annotations

import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"

#: 节点维度 SSH 入口方法名（属主方法 `def` 声明不参与判定）
SSH_ENTRY_NAMES = {
    "run_playbook",
    "generic_run",
    "_run_ansible_stream",
    "nginx_cmd",
    "statistic",
    "edge_autostart",
}

#: 豁免清单：`{相对路径: 道理}`——当前为空（全量已透传）。
#: 修复完的条目必须从这里删除（本文件另有「白名单零残留」断言防过期豁免）。
ALLOWLIST: dict[str, str] = {}


def _iter_ssh_calls(root: Path | None = None) -> list[tuple[str, int, str]]:
    """返回 (相对路径, 行号, 方法名) 的未透传端口调用点。

    root 可指向临时目录：反向验证探针写 tmp，**禁止写进 app/ 源码树**——
    并行执行时同文件的其他用例可能正在扫描 app/，会扫到探针（
    test-suite-parallel-xdist 加固；2026-12-11 实测偶发失败）。
    """
    base = root or APP_DIR
    missing: list[tuple[str, int, str]] = []
    for path in base.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = str(path.relative_to(base.parent))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else None)
            if name not in SSH_ENTRY_NAMES:
                continue
            kws = {kw.arg for kw in node.keywords}
            if "ssh_port" in kws or "ssh_port_map" in kws:
                continue
            missing.append((rel, node.lineno, name))
    return missing


class TestSshPortThreading:
    def test_every_node_ssh_call_passes_port(self):
        missing = [c for c in _iter_ssh_calls() if c[0] not in ALLOWLIST]
        assert missing == [], "以下节点维度 SSH 调用未透传 ssh_port/ssh_port_map（会回落 22）：" + "; ".join(
            f"{p}:{ln} {name}" for p, ln, name in missing
        )

    def test_allowlist_has_no_stale_entries(self):
        """白名单零残留：豁免的文件里若已无可疑调用，必须删掉豁免。"""
        stale = [p for p in ALLOWLIST if not any(c[0] == p for c in _iter_ssh_calls())]
        assert stale == [], f"以下白名单条目已无必要（调用已透传或已删除），请清理：{stale}"

    def test_guard_can_detect_violation(self, tmp_path: Path):
        """反向验证：故意少传 ssh_port 的调用必须被识别（探针写 tmp，不污染 app/）。"""
        src = tmp_path / "api" / "v1" / "_port_guard_probe.py"
        src.parent.mkdir(parents=True)
        src.write_text(
            "async def f(svc, node):\n"
            "    return await svc.generic_run(ip=node.ip, tag='edge_read_env', extravars={})\n",
            encoding="utf-8",
        )
        bad = _iter_ssh_calls(tmp_path)
        assert any(p.endswith("_port_guard_probe.py") for p, _ln, _n in bad)
