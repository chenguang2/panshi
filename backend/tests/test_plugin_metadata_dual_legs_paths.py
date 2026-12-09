"""plugin-metadata-dual-legs：真实路径断言（httpx 传输层，钉死 /stream 前缀）。

既有单测用假 client 验证编排顺序；本文件确认 **真实 EdgeClient 打出的 URL**：
发布 log_process 元数据必须依次命中
  PUT /edge/admin/plugin_metadata/log_process
  PUT /stream/edge/admin/plugin_metadata/log_process
  PUT /edge/admin/plugins/reload
  PUT /stream/edge/admin/plugins/reload
避免路径拼错/漏前缀这类只有真机才暴露的问题（AGENTS #43 数据形状取真实）。
"""

from unittest.mock import MagicMock, patch

from app.services import plugin_metadata_legs
from app.services.edge_client import EdgeClient


def _ok_response():
    r = MagicMock()
    r.status_code = 200
    r.text = "{}"
    r.json.return_value = {}
    return r


def test_publish_and_reload_hit_both_edge_paths():
    client = EdgeClient(cluster_id=0, node_ip="10.0.0.9", node_port=16620)
    calls: list[tuple[str, str]] = []

    def fake(method):
        def _call(url, **kwargs):
            calls.append((method, url))
            return _ok_response()
        return _call

    with (
        patch("httpx.get", side_effect=fake("GET")),
        patch("httpx.put", side_effect=fake("PUT")),
        patch("httpx.delete", side_effect=fake("DELETE")),
    ):
        plugin_metadata_legs.publish(client, "log_process", {"logs": {}})
        plugin_metadata_legs.reload(client, plugin_metadata_legs.legs_for("log_process"))

    urls = [u.rsplit("/edge/admin", 1)[0] + "/edge/admin" + u.split("/edge/admin", 1)[1] for _m, u in calls]
    assert any(u.endswith("/edge/admin/plugin_metadata/log_process") for u in urls)
    assert any(u.endswith("/stream/edge/admin/plugin_metadata/log_process") for u in urls)
    assert any(u.endswith("/edge/admin/plugins/reload") for u in urls)
    assert any(u.endswith("/stream/edge/admin/plugins/reload") for u in urls)
    # 顺序：http 写 → stream 写 → http 热载 → stream 热载
    assert [u.split("/edge/admin")[0].endswith("stream") for _m, u in calls] == [
        False, True, False, True
    ]


def test_delete_hits_both_edge_paths():
    client = EdgeClient(cluster_id=0, node_ip="10.0.0.9", node_port=16620)
    urls: list[str] = []

    def fake_delete(url, **kwargs):
        urls.append(url)
        return _ok_response()

    with patch("httpx.delete", side_effect=fake_delete):
        plugin_metadata_legs.delete(client, "log_process")

    assert any(u.endswith("/edge/admin/plugin_metadata/log_process") for u in urls)
    assert any(u.endswith("/stream/edge/admin/plugin_metadata/log_process") for u in urls)


def test_stream_list_uses_stream_prefix():
    client = EdgeClient(cluster_id=0, node_ip="10.0.0.9", node_port=16620)
    urls: list[str] = []

    def fake_get(url, **kwargs):
        urls.append(url)
        r = _ok_response()
        r.text = "[]"
        return r

    with patch("httpx.get", side_effect=fake_get):
        plugin_metadata_legs.fetch_merged(client)

    assert any(u.endswith("/edge/admin/plugin_metadata") for u in urls)
    assert any(u.endswith("/stream/edge/admin/plugin_metadata") for u in urls)
