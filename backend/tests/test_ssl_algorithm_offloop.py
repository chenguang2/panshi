"""fullstack-refactor-fullplatform B3 · BE-03 回归：openssl 证书算法探测移出事件循环。

修复前：SslCertificateCreate 的 model_validator 在请求校验期（loop 线程）同步跑
openssl 子进程（cert_generator._run_openssl，timeout 30s）；edge 导入 convert
阶段逐证书同步探测。目标：schema 校验零 openssl；create 端点 to_thread 探测
（结果同源、行为等价）；导入 convert 前单次 to_thread 批量预探测。
"""

import threading
import uuid

import pytest

pytestmark = pytest.mark.asyncio

PEM_CERT = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"
PEM_KEY = "-----BEGIN PRIVATE KEY-----\nMIIB\n-----END PRIVATE KEY-----\n"


def _patch_detector(monkeypatch, calls):
    import app.services.cert_generator as cg

    def fake_detect(cert_pem):
        calls.append(threading.get_ident())
        return "rsa"

    monkeypatch.setattr(cg, "detect_cert_algorithm", fake_detect)


async def test_create_schema_validation_does_not_run_openssl(monkeypatch):
    from app.schemas.ssl import SslCertificateCreate

    calls = []
    _patch_detector(monkeypatch, calls)
    SslCertificateCreate(name="offloop", sni="a.example.com", cert=PEM_CERT, private_key=PEM_KEY)
    assert calls == [], "schema 校验期不应执行 openssl 探测（BE-03：移至端点 to_thread）"


async def _create_cluster(client) -> int:
    suffix = uuid.uuid4().hex[:8]
    resp = client.post(
        "/api/v1/clusters", json={"name": f"ssl-offloop-{suffix}", "display_name": "ssl-offloop"}
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


async def test_create_endpoint_detects_algorithm_off_loop(global_engine_client, monkeypatch):
    calls = []
    _patch_detector(monkeypatch, calls)
    cid = await _create_cluster(global_engine_client)
    resp = global_engine_client.post(
        f"/api/v1/clusters/{cid}/ssl",
        json={"name": "offloop", "sni": "a.example.com", "cert": PEM_CERT, "private_key": PEM_KEY},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["algorithm"] == "rsa"
    main_ident = threading.get_ident()
    assert calls, "端点应执行算法探测（行为等价：探测仍发生，只是移线程）"
    assert all(ident != main_ident for ident in calls), "算法探测必须在线程池执行（BE-03）"


async def test_convert_ssl_certificate_uses_precomputed_algorithms(monkeypatch):
    from app.services.edge_import_service import EdgeImportService
    import app.services.cert_generator as cg

    def _fail(cert_pem):
        raise AssertionError("提供预探测 map 时 convert 不应再同步探测 openssl")

    monkeypatch.setattr(cg, "detect_cert_algorithm", _fail)
    svc = EdgeImportService.__new__(EdgeImportService)
    svc.cluster_id = 1
    esc = {"key": "ssl/x", "value": {"id": "x", "cert": PEM_CERT, "key": PEM_KEY}}
    result = svc.convert_ssl_certificate(esc, {"x": "rsa"})
    assert result["ssl_certificate"]["algorithm"] == "rsa"


async def test_convert_ssl_certificate_batch_helper_runs_off_loop(monkeypatch):
    from app.services.edge_import_service import EdgeImportService

    calls = []
    _patch_detector(monkeypatch, calls)
    svc = EdgeImportService.__new__(EdgeImportService)
    svc.cluster_id = 1
    edge_ssls = [
        {"key": "ssl/x", "value": {"id": "x", "cert": PEM_CERT, "key": PEM_KEY}},
        {"key": "ssl/g", "value": {"id": "g", "cert": PEM_CERT, "gm": True}},
    ]
    detected = await svc._batch_detect_ssl_algorithms(edge_ssls)
    assert detected == {"x": "rsa"}, "gm 条目短路 sm2 不探测；非 gm 条目批量预探测"
    main_ident = threading.get_ident()
    assert calls and all(ident != main_ident for ident in calls), "批量探测必须在线程池执行（BE-03）"
