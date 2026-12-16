"""插件元数据双阶段腿编排（plugin-metadata-dual-legs 单一实现）。

Edge 的 HTTP 阶段与 stream 阶段各有独立插件实例与独立元数据存储（stream 模式
管理接口带 ``/stream`` 前缀，见 docs/edge/user-guide/使用手册.md）。本模块按
``plugin_definitions`` 的 ``metadata_legs`` 声明，把发布/删除/热载/读取扩散到
对应腿，供发布端点、单删、批量删除、Edge 导入与漂移检测共用——禁止在调用侧
自行拼第二套腿逻辑。

失败语义（用户裁决）：任一腿失败即整体失败，异常消息带腿名（不做 404 容忍）。
"""

from __future__ import annotations

import json
from typing import Any

from app.config.plugin_definitions import BUILTIN_PLUGINS

#: 展示用腿名（错误信息前缀：``stream 腿失败：…``）
LEG_LABELS = {"http": "HTTP", "stream": "stream"}


class MetadataLegError(RuntimeError):
    """插件元数据腿失败（双腿编排统一错误类型）。

    继承 RuntimeError 以兼容既有按 RuntimeError 捕获的调用方；类型化是为了
    发布编排（publish_to_nodes）能精确捕获并呈现为逐节点失败明细，
    而不是逃逸为整请求 500（sm4/md 2026-12-15 实测：stream 腿打未启用
    stream 的节点 → Edge 500 + HTML 页 → 腿失败逃逸 → 前端「服务器内部错误」）。
    """

_DEFAULT_LEGS: tuple[str, ...] = ("http",)


def legs_for(plugin_name: str) -> tuple[str, ...]:
    """该插件元数据应写入的阶段腿；未知插件默认仅 HTTP（行为不变）。"""
    for plugin in BUILTIN_PLUGINS:
        if plugin.get("name") == plugin_name:
            return tuple(plugin.get("metadata_legs") or _DEFAULT_LEGS)
    return _DEFAULT_LEGS


def _write(client: Any, leg: str, plugin_name: str, data: dict) -> Any:
    if leg == "stream":
        return client.create_plugin_metadata_stream(plugin_name, data)
    return client.create_plugin_metadata(plugin_name, data)


def _remove(client: Any, leg: str, plugin_name: str) -> Any:
    if leg == "stream":
        return client.delete_plugin_metadata_stream(plugin_name)
    return client.delete_plugin_metadata(plugin_name)


def _reload_one(client: Any, leg: str) -> Any:
    if leg == "stream":
        return client.reload_plugins_stream()
    return client.reload_plugins()


def publish(client: Any, plugin_name: str, data: dict) -> dict:
    """按声明逐腿写入元数据；任一条腿异常 → RuntimeError("<腿> 腿失败：…")。"""
    responses: dict[str, Any] = {}
    for leg in legs_for(plugin_name):
        try:
            responses[leg] = _write(client, leg, plugin_name, data)
        except Exception as e:  # noqa: BLE001 —— 转成带腿名的中文错误供逐节点明细
            raise MetadataLegError(f"{LEG_LABELS.get(leg, leg)} 腿失败：{e}") from e
    return {"legs": list(responses), "responses": responses}


def delete(client: Any, plugin_name: str) -> dict:
    """按声明逐腿删除；语义同 publish。"""
    responses: dict[str, Any] = {}
    for leg in legs_for(plugin_name):
        try:
            responses[leg] = _remove(client, leg, plugin_name)
        except Exception as e:  # noqa: BLE001
            raise MetadataLegError(f"{LEG_LABELS.get(leg, leg)} 腿删除失败：{e}") from e
    return {"legs": list(responses), "responses": responses}


def reload(client: Any, legs: tuple[str, ...] | list[str]) -> dict:
    """对参与本次写入的各腿各热载一次（reload 为已知慢端点，超时沿用 30s）。"""
    responses: dict[str, Any] = {}
    for leg in legs:
        try:
            responses[leg] = _reload_one(client, leg)
        except Exception as e:  # noqa: BLE001
            raise MetadataLegError(f"{LEG_LABELS.get(leg, leg)} 腿热载失败：{e}") from e
    return {"legs": list(responses), "responses": responses}


def _by_name(raw: list | None) -> dict[str, dict]:
    """Edge 列表条目 → {插件名: config}。

    真实抓形：``[{createdIndex, key: "/panshi/plugin_metadata/<name>", value: {...}}]``。
    """
    out: dict[str, dict] = {}
    for entry in raw or []:
        if not isinstance(entry, dict):
            continue
        key = str(entry.get("key") or "")
        name = key.rsplit("/", 1)[-1]
        value = entry.get("value")
        if name and isinstance(value, dict):
            out[name] = value
    return out


def _same(a: dict, b: dict) -> bool:
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def fetch_merged(client: Any) -> tuple[list[dict], list[str]]:
    """读取两腿并按插件名合并（导入用）：HTTP 腿为准，两腿不一致产出告警。

    返回 ``(raw_entries, warnings)``，raw_entries 保持 Edge 列表原形
    （``key``/``value``），HTTP-only 插件只读 HTTP 腿（现状不变）。
    """
    http_map = _by_name(client.list_plugin_metadata())
    stream_map = _by_name(client.list_plugin_metadata_stream())
    warnings: list[str] = []

    merged: dict[str, dict] = {}
    for name, cfg in http_map.items():
        if name in stream_map and not _same(cfg, stream_map[name]):
            warnings.append(f"插件 {name} 的 HTTP 与 stream 元数据不一致，已按 HTTP 腿导入")
        merged[name] = cfg
    for name, cfg in stream_map.items():
        if name not in merged:
            # 仅 stream 腿存在（如 dns_* 类插件）：如实取 stream 内容
            merged[name] = cfg

    entries = [
        {"key": f"/panshi/plugin_metadata/{name}", "value": cfg}
        for name, cfg in merged.items()
    ]
    return entries, warnings


def collect_pairs(client: Any) -> dict[str, dict]:
    """漂移采集：{插件名: {"http": cfg|None, "stream": cfg|None}}。

    仅对声明了 stream 腿的插件带 ``stream`` 键（data_center 等 HTTP-only 插件
    不参与双腿比对，避免把「stream 腿不存在」误报成漂移）。
    """
    http_map = _by_name(client.list_plugin_metadata())
    stream_map = _by_name(client.list_plugin_metadata_stream())
    names = set(http_map) | set(stream_map)
    pairs: dict[str, dict] = {}
    for name in names:
        pairs[name] = {"http": http_map.get(name)}
        if "stream" in legs_for(name):
            pairs[name]["stream"] = stream_map.get(name)
    return pairs
