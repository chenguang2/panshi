"""Tests for cluster install endpoints after splitting from cluster_nodes.py."""

import os
import stat
from datetime import datetime, timezone
from pathlib import Path

import pytest
pytestmark = pytest.mark.xdist_group("shared-resources")  # 并行测试：端口/共享目录类用例固定同 worker 串行

from pydantic import ValidationError
from unittest.mock import AsyncMock, patch


class TestListOpenrestyFiles:
    """list_openresty_files helper should return correct file list."""

    def test_returns_matching_files_with_info(self, tmp_path):
        """list_openresty_files should return name, size, size_display, mtime for each match."""
        from app.api.v1.cluster_install import list_openresty_files

        # Create test files
        f1 = tmp_path / "openresty-edge-26071308.tar.gz"
        f1.write_bytes(b"x" * 1024)
        os.utime(f1, (1700000000, 1700000000))

        f2 = tmp_path / "openresty-edge-26071515.tar.gz"
        f2.write_bytes(b"y" * 2048)
        os.utime(f2, (1700000100, 1700000100))

        # Non-matching file should be filtered out
        (tmp_path / "edge-pack-3.1.1.tgz").write_bytes(b"z" * 512)

        result = list_openresty_files(str(tmp_path))

        assert len(result) == 2
        # Should be sorted by mtime descending
        assert result[0]["name"] == "openresty-edge-26071515.tar.gz"
        assert result[1]["name"] == "openresty-edge-26071308.tar.gz"

        for item in result:
            assert "name" in item
            assert "size" in item
            assert "size_display" in item
            assert "mtime" in item

    def test_returns_empty_when_no_matching_files(self, tmp_path):
        """list_openresty_files should return empty list when no openresty-*.tar.gz files exist."""
        from app.api.v1.cluster_install import list_openresty_files

        (tmp_path / "some-other-file.txt").write_text("hello")
        result = list_openresty_files(str(tmp_path))
        assert result == []

    def test_returns_empty_when_dir_not_exist(self):
        """list_openresty_files should return empty list when directory doesn't exist."""
        from app.api.v1.cluster_install import list_openresty_files

        result = list_openresty_files("/tmp/nonexistent_soft_dir_12345")
        assert result == []

    def test_size_display_format(self, tmp_path):
        """size_display should format bytes to human-readable string."""
        from app.api.v1.cluster_install import list_openresty_files

        f = tmp_path / "openresty-test.tar.gz"
        f.write_bytes(b"a" * 10485760)  # 10 MB
        result = list_openresty_files(str(tmp_path))
        assert result[0]["size_display"] == "10.0 MB"


class TestOpenrestyFilesEndpoint:
    """GET /clusters/{id}/nodes/openresty-files endpoint."""

    def test_endpoint_returns_200(self, isolated_app, tmp_path, monkeypatch):
        """GET openresty-files should return 200 with file list."""
        monkeypatch.setattr("app.api.v1.cluster_install.list_openresty_files",
                            lambda _: [{"name": "openresty-edge-test.tar.gz", "size": 4, "size_display": "4 B", "mtime": "2026-01-01T00:00:00Z"}])

        resp = isolated_app.get("/api/v1/clusters/1/nodes/openresty-files")
        assert resp.status_code == 200
        data = resp.json()
        assert "files" in data
        assert len(data["files"]) == 1
        assert data["files"][0]["name"] == "openresty-edge-test.tar.gz"


class TestInstallOpenrestyRequest:
    """InstallOpenrestyRequest should require openresty_file."""

    def test_accepts_prefix_and_openresty_file(self):
        """InstallOpenrestyRequest should accept valid prefix + openresty_file."""
        from app.api.v1.cluster_install import InstallOpenrestyRequest
        req = InstallOpenrestyRequest(prefix="/data/test", openresty_file="openresty-test.tar.gz")
        assert req.prefix == "/data/test"
        assert req.openresty_file == "openresty-test.tar.gz"

    def test_rejects_missing_openresty_file(self):
        """InstallOpenrestyRequest should reject missing openresty_file."""
        from app.api.v1.cluster_install import InstallOpenrestyRequest
        with pytest.raises(ValidationError):
            InstallOpenrestyRequest(prefix="/data/test")

    def test_rejects_extra_legacy_fields(self):
        """InstallOpenrestyRequest should ignore legacy srcpath/destpath fields."""
        from app.api.v1.cluster_install import InstallOpenrestyRequest
        req = InstallOpenrestyRequest(prefix="/data/test", openresty_file="f.tar.gz", srcpath="/old", destpath="/old")
        assert req.prefix == "/data/test"
        assert req.openresty_file == "f.tar.gz"
        # srcpath/destpath should not be in the model
        assert not hasattr(req, "srcpath")


class TestInstallOpenrestyStreamExtravars:
    """_install_openresty_stream should include openresty_file in extravars."""

    @pytest.mark.asyncio
    async def test_openresty_file_in_extravars(self, monkeypatch):
        """_install_openresty_stream should include openresty_file in extravars."""
        from app.api.v1.cluster_install import _install_openresty_stream

        captured_extravars = {}

        async def mock_gen(*args, **kwargs):
            nonlocal captured_extravars
            captured_extravars = kwargs.get("extravars", {})
            yield "data: {\"rc\": 0}\n\n"

        monkeypatch.setattr("app.api.v1.cluster_install._run_ansible_stream", mock_gen)

        class FakeNode:
            ip = "192.168.1.1"

        gen = _install_openresty_stream(None, FakeNode(), "/data/test", "/path/to/soft", "/data/", openresty_file="my-file.tar.gz")
        async for _ in gen:
            pass

        assert captured_extravars.get("openresty_file") == "my-file.tar.gz"


class TestInstallOpenrestyRouter:
    """install_openresty_router should exist with correct endpoints."""

    def test_install_openresty_endpoint_returns_404(self, isolated_app):
        """POST /api/v1/clusters/{id}/nodes/{nid}/install-openresty should exist."""
        resp = isolated_app.post("/api/v1/clusters/99999/nodes/99999/install-openresty",
                          json={"prefix": "/test", "openresty_file": "f.tar.gz"})
        assert resp.status_code == 404

    def test_cancel_install_endpoint_exists(self, isolated_app):
        """POST /api/v1/clusters/{id}/nodes/{nid}/cancel-install should exist."""
        resp = isolated_app.post("/api/v1/clusters/99999/nodes/99999/cancel-install")
        # cancel-install 无 body 参数，422 不可能；非存在节点确定性 404
        assert resp.status_code == 404

    def test_install_openresty_without_body_returns_422(self, isolated_app):
        """Missing required body should return 422 validation error."""
        resp = isolated_app.post("/api/v1/clusters/1/nodes/1/install-openresty")
        # body 必填，FastAPI 校验先于 handler
        assert resp.status_code == 422


class TestInstallEdgeRouter:
    """install_edge_router should exist with correct endpoints."""

    def test_install_edge_endpoint_exists(self, isolated_app):
        """POST /api/v1/clusters/{id}/nodes/{nid}/install-edge should exist."""
        resp = isolated_app.post("/api/v1/clusters/99999/nodes/99999/install-edge", json={"prefix": "/test"})
        # Body 通过校验（prefix 为必填 str），进入 verify_node 后因节点不存在确定性 404
        assert resp.status_code == 404


class TestEdgePackListEndpoint:
    """GET /clusters/{id}/nodes/{nid}/edge-pack-list"""

    def test_endpoint_exists(self, isolated_app):
        resp = isolated_app.get("/api/v1/clusters/99999/nodes/99999/edge-pack-list")
        # GET 无 body 无必填 query，非存在节点确定性 404
        assert resp.status_code == 404

    def test_edge_pack_files_endpoint_exists(self, isolated_app):
        resp = isolated_app.get("/api/v1/clusters/1/nodes/edge-pack-files")
        # 路由真实存在；缺目录返回 [] 不抛错
        assert resp.status_code == 200


class TestParsePackVersions:
    """_parse_pack_versions：bin/edge pack-list 输出解析，同名版本必须去重。

    实测节点上同一版本会被 edge 二进制输出两次（current + 非 current），
    端点原样透传导致前端下拉出现重复项（且模板 :key="v.name" 重复键）。
    """

    def test_dedupes_same_name_and_keeps_order(self):
        from app.api.v1.cluster_install import _parse_pack_versions

        stdout = "[*]3.1.4.26090809\n3.1.1.26071611\n3.1.4.26090809\n"
        versions = _parse_pack_versions(stdout)
        assert [v["name"] for v in versions] == ["3.1.4.26090809", "3.1.1.26071611"]
        assert versions[0]["current"] is True
        assert versions[1]["current"] is False

    def test_dedup_merges_current_when_duplicate_is_current(self):
        from app.api.v1.cluster_install import _parse_pack_versions

        stdout = "3.1.4.26090809\n[*]3.1.4.26090809\n"
        versions = _parse_pack_versions(stdout)
        assert len(versions) == 1
        assert versions[0]["current"] is True

    def test_skips_motd_and_non_version_lines(self):
        from app.api.v1.cluster_install import _parse_pack_versions

        stdout = (
            "System load: \t0.01\n"
            "IP address: \t192.168.0.14\n"
            "To run a command as administrator(user \"root\"),use \"sudo <command>\".\n"
            "[*]3.1.4.26090809\n"
            "v1.2.3\n"
            "edge-pack-3.1.1.26071611-1.29.2.5\n"
        )
        versions = _parse_pack_versions(stdout)
        assert [v["name"] for v in versions] == ["3.1.4.26090809"]
        assert versions[0]["current"] is True

    def test_empty_output_returns_empty_list(self):
        from app.api.v1.cluster_install import _parse_pack_versions

        assert _parse_pack_versions("") == []
        assert _parse_pack_versions("\n  \n") == []


class TestEdgePackListRoute:
    """edge-pack-list 响应必须携带 route/relay_via（ansible/SSH 腿契约对齐，
    与 cluster_edge_env._node_route_fields 同源）。"""

    def _patch_env(self, monkeypatch, jump):
        from types import SimpleNamespace
        from app.api.v1 import cluster_install
        from app.services import relay_registry as relay_registry_mod

        node = SimpleNamespace(ip="10.0.0.5", edge_path="/work/edge")
        monkeypatch.setattr(
            cluster_install.edge_sync, "verify_node", AsyncMock(return_value=node),
        )
        monkeypatch.setattr(
            cluster_install._ansible_service, "generic_run",
            AsyncMock(return_value={"rc": 0, "shell_stdout": "[*]1.2.3\n1.2.4\n"}),
        )
        monkeypatch.setattr(relay_registry_mod, "ssh_jump_for_ip", lambda ip: jump)

    def test_relay_route_in_response(self, isolated_app, monkeypatch):
        self._patch_env(monkeypatch, "jboss@10.0.0.254")
        resp = isolated_app.get("/api/v1/clusters/1/nodes/10/edge-pack-list")
        assert resp.status_code == 200
        data = resp.json()
        assert data["route"] == "relay"
        assert data["relay_via"] == "jboss@10.0.0.254"
        assert [v["name"] for v in data["versions"]] == ["1.2.3", "1.2.4"]

    def test_direct_route_omits_relay_via(self, isolated_app, monkeypatch):
        self._patch_env(monkeypatch, None)
        resp = isolated_app.get("/api/v1/clusters/1/nodes/10/edge-pack-list")
        assert resp.status_code == 200
        data = resp.json()
        assert data["route"] == "direct"
        assert "relay_via" not in data


class TestEdgePackAddEndpoint:
    """POST /clusters/{id}/nodes/{nid}/edge-pack-add"""

    def test_endpoint_exists(self, isolated_app):
        resp = isolated_app.post(
            "/api/v1/clusters/99999/nodes/99999/edge-pack-add",
            json={"pack_file": "edge-pack-test.tgz"},
        )
        # body 合法进 handler，verify_node 对非存在节点确定性 404
        assert resp.status_code == 404


class TestEdgePackRebaseEndpoint:
    """POST /clusters/{id}/nodes/{nid}/edge-pack-rebase"""

    def test_endpoint_exists(self, isolated_app):
        resp = isolated_app.post(
            "/api/v1/clusters/99999/nodes/99999/edge-pack-rebase",
            json={"version": "2.7.6.26020421"},
        )
        # body 合法进 handler，verify_node 对非存在节点确定性 404
        assert resp.status_code == 404


class TestAssociateNewOpenrestyRouter:
    """associate-new-openresty endpoint should exist."""

    def test_endpoint_exists(self, isolated_app):
        """POST /api/v1/clusters/{id}/nodes/{nid}/associate-new-openresty should exist."""
        resp = isolated_app.post(
            "/api/v1/clusters/99999/nodes/99999/associate-new-openresty",
            json={"prefix": "/test"},
        )
        # 无 body 参数，422 不可能；verify_node 对非存在节点确定性 404
        assert resp.status_code == 404

    def test_endpoint_rejects_without_body(self, isolated_app):
        """POST associate-new-openresty without body to a non-existent node returns 404."""
        resp = isolated_app.post("/api/v1/clusters/99999/nodes/99999/associate-new-openresty")
        # 无 body 参数，422 不可能；verify_node 对非存在节点确定性 404
        assert resp.status_code == 404


class TestInstallOpenrestyStreamSshPort:

    @pytest.mark.asyncio
    async def test_ssh_cmd_injects_port_from_node(self, monkeypatch):
        """_install_openresty_stream 两轮 SSH 命令应含 -p <node.ssh_port>。"""
        from app.api.v1.cluster_install import _install_openresty_stream

        captured_cmds = []

        async def mock_gen(*args, **kwargs):
            yield "data: {\"rc\": 0, \"status\": \"successful\"}\n\n"

        async def mock_stream_ssh(cmd_parts):
            captured_cmds.append(cmd_parts)
            yield "data: {\"rc\": 0}\n\n"

        monkeypatch.setattr("app.api.v1.cluster_install._run_ansible_stream", mock_gen)
        monkeypatch.setattr("app.api.v1.cluster_install.get_ssh_user", lambda ip: "jboss")
        monkeypatch.setattr("app.api.v1.cluster_install.get_ssh_password", lambda ip: None)
        monkeypatch.setattr("app.api.v1.cluster_install.resolve_ssh_port", lambda node: 1122)

        class FakeNode:
            id = 1
            ip = "192.168.1.1"
            ssh_port = 1122

        import asyncio
        real_create_subprocess = asyncio.create_subprocess_exec

        class _EmptyStream:
            async def readline(self):
                return b""
            def close(self):
                pass

        class FakeProc:
            returncode = 0
            stdout = _EmptyStream()
            stderr = _EmptyStream()
            async def wait(self): return 0
            async def communicate(self): return (b"", b"")

        async def fake_create(*args, **kwargs):
            captured_cmds.append(list(args))
            return FakeProc()

        monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)

        gen = _install_openresty_stream(None, FakeNode(), "/data/test", "/path/to/soft", "/data/")
        async for _ in gen:
            pass

        assert len(captured_cmds) >= 1
        first = captured_cmds[0]
        assert "-p" in first
        assert first[first.index("-p") + 1] == "1122"
