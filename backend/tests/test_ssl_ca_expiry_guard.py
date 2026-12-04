"""CA 过期发布守卫（backend-refactor-plan-a B3 / F1，D1-B）。

历史缺陷（阶段 0 F1）：`_apply_cert_chain` 的 `try` 同时包住 openssl 探测与 CA
过期判定，`except Exception: pass` 把 `HTTPException(400, "签发该证书的 CA 已过期…")`
一并吞掉 —— 该守卫实际从未生效，过期 CA 可静默发布。

本文件钉死两条：
1. CA 过期 → 发布 400；
2. openssl 不可用 → 跳过检查但发布继续，且响应 `warnings` 里可观测。
"""
from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app.models.ssl import SslCertificate


async def _seed_cert_pair(isolated_session) -> int:
    """CA + 由它签发的服务器证书（不依赖 openssl：直接落库）。"""
    async with isolated_session() as s:
        ca = SslCertificate(
            cluster_id=1, name="zz-expired-ca", cert="CA-PEM", sni="", private_key="CA-KEY",
            cert_type="ca", is_ca=True, edge_uuid="uu-ca-expired",
        )
        s.add(ca)
        await s.flush()
        srv = SslCertificate(
            cluster_id=1, name="zz-expired-child", cert="SRV-PEM", sni="zz-expired.local",
            private_key="KEY-PEM", cert_type="server", ca_cert_id=ca.id, edge_uuid="uu-srv-expired",
        )
        s.add(srv)
        await s.flush()
        srv_id = srv.id
        await s.commit()
    return srv_id


class TestCaExpiryPublishGuard:
    @pytest.mark.asyncio
    async def test_publish_rejects_expired_ca(self, async_authed_client, isolated_session):
        """CA 已过期：发布必须 400（不得被 except 吞掉继续发布）。"""
        srv_id = await _seed_cert_pair(isolated_session)
        expired = date.today() - timedelta(days=1)
        with patch("app.services.cert_generator.detect_openssl", return_value={"path": "/usr/bin/openssl"}):
            with patch("app.services.cert_generator.get_cert_expiry", return_value=expired):
                resp = await async_authed_client.post(f"/api/v1/clusters/1/ssl/{srv_id}/publish")
        assert resp.status_code == 400, resp.text
        assert "CA 已过期" in resp.text

    @pytest.mark.asyncio
    async def test_publish_skips_check_when_openssl_unavailable_but_warns(
        self, async_authed_client, isolated_session
    ):
        """openssl 不可用：跳过检查（不阻断），但响应 warnings 必须可观测。"""
        srv_id = await _seed_cert_pair(isolated_session)
        with patch("app.services.cert_generator.detect_openssl", return_value={"path": None}):
            resp = await async_authed_client.post(f"/api/v1/clusters/1/ssl/{srv_id}/publish")
        assert resp.status_code == 200, resp.text
        warnings = resp.json().get("warnings") or []
        assert any("CA 过期检查已跳过" in w for w in warnings), resp.json()
