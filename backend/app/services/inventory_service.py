"""Ansible inventory 解析/渲染/校验/保存服务。

供「Ansible 主机清单」界面使用：parse/render 支撑双模式切换，
validate + save 提供保存三重护栏（解析校验→结构校验→备份+原子写回）。
"""

from typing import Any

import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.services import ansible_service
from app.services.ansible_service import ip_sort_key

# 表格视图可维护的已知键（ip 为 parse 输出的 API 层字段，非文件键）。
# 清单外的键走 unknown_keys 保真提示，只能在源码模式维护。
KNOWN_HOST_KEYS = (
    "ip", "ansible_ssh_user", "ansible_ssh_pass", "ansible_port",
    "ansible_host", "ansible_connection", "ansible_python_interpreter",
    "ansible_become", "ansible_become_user", "ansible_become_pass",
    "ansible_ssh_private_key_file", "ansible_ssh_common_args",
)

_EDGE_PATH = ["all", "children", "edge_cluster"]

# IPv4 / 主机名的宽松字符集校验（字母数字点横线下划线）
_HOST_KEY_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")

# hosts 层（8 空格缩进）的 "key: null" 行 —— 还原为运维手写的裸键格式
_NULL_HOST_LINE_RE = re.compile(r"^        ([^\s:]+): null$", flags=re.M)

_BACKUP_KEEP = 10

# 备份文件名形态：host.bak.<YYYYMMDDHHmmss>（save_inventory 生成；其余文件一律不认）
_BACKUP_NAME_RE = re.compile(r"^host\.bak\.(\d{14})$")


def _backup_dir() -> Path:
    """备份目录：与 inventory 同级的 inventory_backups/（必须在 ansible/inventory/ 之外）。

    ansible-runner 会把 private_data_dir/inventory 整目录（递归）当清单源自动加载，
    host.bak.* 留在 inventory/ 内（含 backups/ 子目录）会被逐个解析：每轮 init/push
    打一串「Failed to parse inventory」WARNING 并白耗解析时间（2026-11-30 实测）。"""
    return _inventory_path().parent.parent / "inventory_backups"


def _backup_file(name: str) -> Path:
    """Resolve a backup file by name; non-conforming name or missing file → FileNotFoundError."""
    if not _BACKUP_NAME_RE.match(name):
        raise FileNotFoundError(name)
    path = _backup_dir() / name
    if not path.exists():
        raise FileNotFoundError(name)
    return path


def list_backups() -> list[dict[str, Any]]:
    """List automatic save backups (newest first) for the inventory page 恢复记录 drawer."""
    items: list[dict[str, Any]] = []
    backup_dir = _backup_dir()
    if backup_dir.is_dir():
        for f in backup_dir.glob("host.bak.*"):
            m = _BACKUP_NAME_RE.match(f.name)
            if not m:
                continue
            ts = m.group(1)
            # 文件名是 save_inventory 的服务器本地墙钟；返回值统一全站口径
            # naive UTC（#26），否则前端按 UTC 解析会 +8h（2026-10-27 实测）。
            saved_at = (
                datetime.strptime(ts, "%Y%m%d%H%M%S")
                .astimezone(timezone.utc)
                .replace(tzinfo=None)
                .isoformat()
            )
            items.append({
                "name": f.name,
                "saved_at": saved_at,
                "size_bytes": f.stat().st_size,
            })
    return sorted(items, key=lambda x: x["name"], reverse=True)


def read_backup(name: str) -> str:
    """Read a backup file's raw text (restore preview / restore payload)."""
    return _backup_file(name).read_text(encoding="utf-8")


def _inventory_path() -> Path:
    """Resolve the inventory file path at call time (test-friendly)."""
    return Path(ansible_service._INVENTORY_PATH)


def _yaml_error_line(exc: yaml.YAMLError) -> int | None:
    """Extract 1-based line number from a YAML exception mark, if present."""
    mark = getattr(exc, "problem_mark", None)
    return mark.line + 1 if mark is not None else None


def _node_line(raw_text: str, path: list[str]) -> int | None:
    """Locate the 1-based line of the node at *path* in *raw_text*.

    Uses yaml.compose so structural validation errors can report exact line
    numbers. Returns None when the node does not exist.
    """
    try:
        node = yaml.compose(raw_text)
    except yaml.YAMLError:
        return None
    for seg in path:
        if not isinstance(node, yaml.MappingNode):
            return None
        child = None
        for key_node, value_node in node.value:
            if isinstance(key_node, yaml.ScalarNode) and key_node.value == seg:
                child = value_node
                break
        if child is None:
            return None
        node = child
    return node.start_mark.line + 1


def _fail(message: str) -> dict[str, Any]:
    return {"hosts": [], "vars": {}, "unknown_keys": [], "errors": [message]}


def strip_trailing_whitespace(raw_text: str) -> str:
    """剥每行行尾空白（含制表符）。行尾空白对 YAML 无语义，剥离后不影响引号内
    内容，也不改变行号（不增删行）。运维编辑器常留下行尾制表符，PyYAML 会拒绝
    （"found character '\\t' that cannot start any token"）导致整个文件解析失败。
    parse 与结构校验共用（主规格：解析容忍行尾制表符）。
    """
    return "\n".join(line.rstrip() for line in raw_text.split("\n"))


def parse_inventory(raw_text: str) -> dict[str, Any]:
    """Parse inventory YAML text into a structured document.

    Returns ``{"hosts": [...], "vars": {...}, "unknown_keys": [...], "errors": []}``.
    Hosts entries carry their full field dicts (full fidelity) plus an ``ip``
    key; on any error ``errors`` holds one message with line number and the
    other fields are empty.

    ``mask_credentials`` 参数已于 2026-08 移除：主机清单页是需要查看/编辑
    SSH 密码的凭据管理模块，掩码会把 ``******`` 写回清单文件导致连接异常
    （曾误存为掩码值、真实密码不可恢复）。
    """
    try:
        data = yaml.safe_load(strip_trailing_whitespace(raw_text))
    except yaml.YAMLError as exc:
        line = _yaml_error_line(exc)
        problem = getattr(exc, "problem", None) or str(exc)
        loc = f"第 {line} 行" if line else "未知位置"
        return _fail(f"YAML 解析失败（{loc}）: {problem}")

    if data is None:
        data = {}
    if not isinstance(data, dict):
        line = _node_line(raw_text, ["all"]) or 1
        return _fail(f"结构错误（第 {line} 行）: YAML 顶层必须是映射")

    edge = data.get("all", {}).get("children", {}).get("edge_cluster")
    if edge is not None and not isinstance(edge, dict):
        line = _node_line(raw_text, _EDGE_PATH) or 1
        return _fail(f"结构错误（第 {line} 行）: all.children.edge_cluster 必须是映射")

    hosts = (edge or {}).get("hosts") if isinstance(edge, dict) else None
    if not isinstance(hosts, dict):
        line = _node_line(raw_text, [*_EDGE_PATH, "hosts"])
        if line is None:
            line = _node_line(raw_text, _EDGE_PATH) or 1
        return _fail(
            f"结构错误（第 {line} 行）: all.children.edge_cluster.hosts 必须是映射"
        )

    vars_ = (edge or {}).get("vars") if isinstance(edge, dict) else None
    if vars_ is not None and not isinstance(vars_, dict):
        line = _node_line(raw_text, [*_EDGE_PATH, "vars"])
        if line is None:
            line = _node_line(raw_text, _EDGE_PATH) or 1
        return _fail(f"结构错误（第 {line} 行）: all.children.edge_cluster.vars 必须是映射")

    host_list: list[dict[str, Any]] = []
    unknown_keys: list[str] = []
    for ip, entry in hosts.items():
        item: dict[str, Any] = {"ip": str(ip)}
        if isinstance(entry, dict):
            item.update(entry)
        host_list.append(item)

    for entry in host_list:
        for key in entry:
            if key != "ip" and key not in KNOWN_HOST_KEYS and key not in unknown_keys:
                unknown_keys.append(key)

    return {
        "hosts": host_list,
        "vars": dict(vars_) if isinstance(vars_, dict) else {},
        "unknown_keys": unknown_keys,
        "errors": [],
    }


_ADVANCED_KEYS = KNOWN_HOST_KEYS[3:]  # 除 ip/凭据外的高级字段
_BOOL_STRINGS = {"yes": True, "no": False, "true": True, "false": False}


def normalize_hosts(hosts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Normalize advanced connection fields for structured saves (design D2).

    - ``ansible_port``: int or numeric string -> int; range 1-65535;
    - ``ansible_become``: bool or yes/no/true/false -> bool;
    - empty-string values on known keys are dropped (key not written);
    - other keys pass through untouched; errors aggregate across hosts.
    """
    normalized: list[dict[str, Any]] = []
    errors: list[str] = []

    for item in hosts:
        ip = str(item.get("ip", ""))
        out: dict[str, Any] = {}
        bad = False
        for key, value in item.items():
            if key in _ADVANCED_KEYS and isinstance(value, str) and value.strip() == "":
                continue  # 空串 = 删除该键
            if key == "ansible_port":
                try:
                    port = int(value)
                except (TypeError, ValueError):
                    errors.append(f"主机 {ip}: ansible_port 必须为 1-65535 的整数，当前为 {value!r}")
                    bad = True
                    continue
                if not 1 <= port <= 65535:
                    errors.append(f"主机 {ip}: ansible_port 必须为 1-65535 的整数，当前为 {value!r}")
                    bad = True
                    continue
                out[key] = port
            elif key == "ansible_become":
                if isinstance(value, bool):
                    out[key] = value
                elif isinstance(value, str) and value.strip().lower() in _BOOL_STRINGS:
                    out[key] = _BOOL_STRINGS[value.strip().lower()]
                else:
                    errors.append(
                        f"主机 {ip}: ansible_become 必须为布尔或 yes/no/true/false，当前为 {value!r}")
                    bad = True
            else:
                out[key] = value
        if not bad:
            normalized.append(out)
    return normalized, errors


def render_inventory(hosts: list[dict[str, Any]], vars_: dict[str, Any] | None) -> str:
    """Render structured hosts/vars back into inventory YAML text.

    Stable ordering (host IPs sorted numerically) and full fidelity: every
    key on a host entry — including unknown custom keys — is written back.
    Entries with no fields render as bare hosts inheriting group ``vars``.
    """
    hosts_map: dict[str, Any] = {}
    for h in hosts:
        ip = str(h.get("ip", "")).strip()
        if not ip:
            continue
        entry = {k: v for k, v in h.items() if k != "ip"}
        hosts_map[ip] = entry or None

    edge: dict[str, Any] = {
        "hosts": {ip: hosts_map[ip] for ip in sorted(hosts_map, key=ip_sort_key)}
    }
    if vars_:
        edge["vars"] = dict(vars_)

    doc = {"all": {"children": {"edge_cluster": edge}}}
    text = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
    # 裸主机还原为 "ip:" 裸键行（YAML 语义与 ": null" 等价，格式对齐运维手写风格）
    return _NULL_HOST_LINE_RE.sub(r"        \1:", text)


def validate_structure(doc: dict[str, Any]) -> list[str]:
    """Structural validation for a parsed inventory doc.

    Returns a list of error messages (empty when valid):
    - host key must look like an IPv4 address or hostname;
    - host value must be a mapping or null (inherit group vars).

    删除保护已移除（2026-10-27 用户二次裁决）：清单与节点管理解耦，
    移除平台已录入的 IP 直接保存生效，不再校验提交内容与节点表的交集。
    """
    errors: list[str] = []

    edge = doc.get("all", {}).get("children", {}).get("edge_cluster")
    hosts = edge.get("hosts") if isinstance(edge, dict) else None
    if not isinstance(hosts, dict):
        return ["结构错误: all.children.edge_cluster.hosts 必须是映射"]

    for raw_key, entry in hosts.items():
        key = str(raw_key)
        if not _HOST_KEY_RE.match(key):
            errors.append(f"主机键不合法（须为 IPv4 或主机名）: {key}")
            continue
        if entry is not None and not isinstance(entry, dict):
            errors.append(
                f"主机 {key} 的值必须是映射或空（空值继承组级默认凭据）"
            )
    return errors


def _rotate_backups(directory: Path, keep: int) -> None:
    """Delete oldest ``host.bak.*`` files so only the newest *keep* remain."""
    baks = sorted(directory.glob("host.bak.*"))
    for old in baks[:-keep]:
        old.unlink(missing_ok=True)


def _current_inventory_text() -> str:
    """读取当前清单文件原文（不存在时返回空串）。"""
    path = _inventory_path()
    with ansible_service._inventory_lock:
        if path.exists():
            return path.read_text(encoding="utf-8")
    return ""


def save_inventory(new_text: str) -> None:
    """Persist *new_text* as the inventory file with safety rails.

    Reuses ``ansible_service._inventory_lock`` (shared with runtime port/SSH
    injection), copies the current file to ``host.bak.<YYYYMMDDHHmmss>``
    (keeping the newest 10 backups), and atomically replaces the file via
    tmp + ``os.replace``. Creates parent dirs / file when missing.
    """
    path = _inventory_path()
    with ansible_service._inventory_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            ts = datetime.now().strftime("%Y%m%d%H%M%S")
            backup_dir = _backup_dir()
            backup_dir.mkdir(parents=True, exist_ok=True)
            # 自愈：把历史遗留在 inventory/ 根与旧 backups/ 子目录的 host.bak.* 一并迁入
            # （旧落点 inventory/backups/ 仍在 runner 递归扫描范围内，2026-11-30 迁出）
            for legacy_dir in (path.parent, path.parent / "backups"):
                for legacy in legacy_dir.glob("host.bak.*"):
                    try:
                        shutil.move(str(legacy), backup_dir / legacy.name)
                    except OSError:
                        pass
            shutil.copy2(path, backup_dir / f"host.bak.{ts}")
            _rotate_backups(backup_dir, keep=_BACKUP_KEEP)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".host.tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(new_text)
            os.replace(tmp_name, path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            finally:
                raise
