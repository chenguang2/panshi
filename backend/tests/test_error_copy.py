"""error-detail-zh · XL-06 行为用例：后端错误文案中文可行动。

- D1 EdgeClient 连接模板（超时/ConnectError）中文 + 目标定位保留；
- D2 cert_generator openssl 失败主句中文（stderr 附录）；
- A2 Edge 直连端点 503 前缀「连接失败」；
- A4 metrics 参数校验中文；A5 /api 兜底 404 中文。
"""

import httpx
import pytest

pytestmark = pytest.mark.asyncio


def _bare_edge_client():
    from app.services.edge_client import EdgeClient

    ec = EdgeClient.__new__(EdgeClient)
    ec.edge_url = "http://10.9.9.9:9180"
    ec.api_key = "test-key"
    ec.relay_state = "off"
    ec.relay_target = None
    ec.db = None
    return ec


def _throw(exc):
    def _fn(url, *args, **kwargs):
        raise exc

    return _fn


def test_edge_client_connect_error_is_chinese(monkeypatch):
    from app.services.edge_client import EdgeClient, EdgeConnectionError

    ec = _bare_edge_client()
    monkeypatch.setattr(httpx, "get", _throw(httpx.ConnectError("refused")))
    with pytest.raises(EdgeConnectionError) as ei:
        ec._request("GET", "/x")
    msg = str(ei.value)
    assert "无法连接 Edge 管理面" in msg, msg
    assert "10.9.9.9:9180" in msg, "目标 ip:port 定位必须保留"
    assert "Failed to connect" not in msg


def test_edge_client_timeout_error_is_chinese(monkeypatch):
    from app.services.edge_client import EdgeClient, EdgeConnectionError

    ec = _bare_edge_client()
    monkeypatch.setattr(httpx, "get", _throw(httpx.ReadTimeout("timed out")))
    with pytest.raises(EdgeConnectionError) as ei:
        ec._request("GET", "/x")
    msg = str(ei.value)
    assert "请求超时" in msg, msg
    assert "Request to" not in msg


def test_cert_generator_failure_is_chinese(monkeypatch):
    from app.services import cert_generator as cg
    from app.services.cert_generator import CommandResult

    monkeypatch.setattr(
        cg,
        "_run_openssl",
        lambda cmd, openssl_path: CommandResult(command="openssl", returncode=1, stdout="", stderr="boom"),
    )
    with pytest.raises(RuntimeError) as ei:
        cg.generate_rsa_keypair("/usr/bin/openssl")
    msg = str(ei.value)
    assert "RSA 私钥生成失败" in msg, msg
    assert "boom" in msg, "openssl stderr 应作为诊断附录保留"


async def test_metrics_invalid_type_chinese(global_engine_client):
    resp = global_engine_client.get("/api/v1/metrics/route-stats", params={"stats_type": "bogus"})
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert "无效" in detail, detail
    assert "Invalid type" not in detail


async def test_api_404_chinese(global_engine_client):
    resp = global_engine_client.get("/api/v1/definitely-not-a-path")
    assert resp.status_code == 404
    detail = resp.json()["detail"]
    assert "接口不存在" in detail, detail
    assert detail != "Not Found"


async def test_edge_direct_upstream_503_chinese(global_engine_client):
    resp = global_engine_client.get("/api/v1/edge-client/nodes/10.9.9.9/9180/upstreams")
    assert resp.status_code == 503
    detail = resp.json()["detail"]
    assert detail.startswith("连接失败"), detail
    assert "Connection failed" not in detail
