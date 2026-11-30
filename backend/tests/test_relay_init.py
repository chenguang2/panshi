"""网关初始化测试（openspec: add-relay-gateway / relay-gateway-init）。

覆盖：relay 服务器配置渲染、监听端口提取、网关清单前置校验、init SSE 事件流
（实时 stdout 行 + 终态 fields）。init 职责 = 首次装机写入 8443 server 块 + 白名单
+ 起服务；push 职责 = 后续白名单更新（见 test_relay_push.py）。
"""
import asyncio
import json

import pytest

from app.services import relay_init


def _collect(agen) -> list[dict]:
    async def _run():
        return [json.loads(event.removeprefix("data: ").strip()) async for event in agen]

    return asyncio.run(_run())


def _lines(events: list[dict]) -> list[str]:
    return [e["line"] for e in events if "line" in e]


def test_render_relay_server_conf_structure():
    """8443 server 块：listen、map include、X-Edge-Target 反代、白名单外 403。"""
    conf = relay_init.render_relay_server_conf(listen_port=8443, region_code="luju")
    assert "listen 8443" in conf
    assert "include edge_targets.conf;" in conf
    assert "X-Edge-Target" not in conf  # map 键即头名，server 不重复写
    assert "proxy_pass http://$edge_upstream;" in conf
    assert 'return 403' in conf
    assert "proxy_buffering off" in conf  # SSE 依赖
    assert "region: luju" in conf
    # edge-upload-limit-alignment：网关 8443 请求体上限取平台上限（server 块内，值随配置）
    import re as _re

    assert _re.search(r"client_max_body_size \d+m;", conf), conf


def test_render_relay_server_conf_limit_follows_platform_config(monkeypatch):
    """平台上限改了，渲染值随之变化（features.yaml mtime 热加载链路）。"""
    import app.core.features as fmod

    monkeypatch.setattr(fmod, "static_zip_max_mb", lambda: 132)
    conf = relay_init.render_relay_server_conf(listen_port=8443, region_code="luju")
    assert "client_max_body_size 132m;" in conf


def test_render_relay_server_conf_port_parametrized():
    conf = relay_init.render_relay_server_conf(listen_port=9443, region_code="aoh")
    assert "listen 9443" in conf


def test_listen_port_of():
    """端口提取：显式端口优先；缺省回退 8443（沿用原 init 行为）。"""
    assert relay_init.listen_port_of("http://10.10.1.1:8443") == 8443
    assert relay_init.listen_port_of("http://10.10.1.1:9443") == 9443
    assert relay_init.listen_port_of("https://10.10.1.1") == 8443
    assert relay_init.listen_port_of(None) == 8443


def test_ensure_gateway_inventory_missing(monkeypatch):
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", "/nonexistent/gateways")
    with pytest.raises(relay_init.RelayInitError) as ei:
        relay_init.ensure_gateway_inventory("luju")
    assert "网关清单" in str(ei.value)


def test_ensure_gateway_inventory_ok(monkeypatch, tmp_path):
    inv = tmp_path / "gateways"
    inv.write_text("gateways_luju:\n  hosts:\n    10.10.1.1: {}\n", encoding="utf-8")
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", str(inv))
    relay_init.ensure_gateway_inventory("luju")  # 不抛：文件在且组有主机


def test_ensure_gateway_inventory_requires_group(monkeypatch, tmp_path):
    """文件存在但缺该局主机组：报错并给出可照抄的 YAML 片段（含 ssh_jump 提示）。"""
    inv = tmp_path / "gateways"
    inv.write_text("gateways_other:\n  hosts:\n    10.0.0.9: {}\n", encoding="utf-8")
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", str(inv))
    with pytest.raises(relay_init.RelayInitError) as ei:
        relay_init.ensure_gateway_inventory("area-test", ssh_jump="jboss@192.168.0.13")
    msg = str(ei.value)
    assert "gateways_area-test" in msg
    assert "jboss" in msg and "192.168.0.13" in msg  # ssh_jump 拆出的账号/地址进提示


def test_init_stream_emits_lines_and_final(monkeypatch, tmp_path):
    inv = tmp_path / "gateways"
    inv.write_text("[gateways_luju]\n10.10.1.1\n", encoding="utf-8")
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", str(inv))

    captured: dict = {}

    def fake_run(**kw):
        captured.update(kw)
        handler = kw.get("event_handler")
        assert handler is not None, "流式执行必须传 event_handler"
        handler({"stdout": "PLAY [初始化中继网关]"})
        handler({"event_data": {"res": {"stdout": "ok: [10.10.1.1]"}}})
        return {"rc": 0, "status": "successful"}

    monkeypatch.setattr(relay_init, "_run_ansible_init", fake_run)
    events = _collect(
        relay_init.stream_init_region(
            region_code="luju",
            listen_port=8443,
            openresty_prefix="/work/openresty/nginx",
            edge_targets_conf="map $http_x_edge_target $edge_upstream {}",
        )
    )
    joined = _lines(events)
    assert "PLAY [初始化中继网关]" in joined
    assert "ok: [10.10.1.1]" in joined

    final = events[-1]
    assert final["rc"] == 0
    assert final["status"] == "successful"
    assert final["percent"] == 100
    assert final["hosts_pattern"] == "gateways_luju"
    assert final["listen_port"] == 8443

    # extravars：服务骨架 + 当前白名单 + 前缀（推送参数断言）
    assert captured["extravars"]["openresty_prefix"] == "/work/openresty/nginx"
    assert "listen 8443" in captured["extravars"]["relay_server_conf"]
    assert "map $http_x_edge_target $edge_upstream" in captured["extravars"]["edge_targets_conf"]
    assert captured["inventory"] == str(inv)


def test_init_stream_reports_failure(monkeypatch, tmp_path):
    inv = tmp_path / "gateways"
    inv.write_text("[gateways_luju]\n10.10.1.1\n", encoding="utf-8")
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", str(inv))
    monkeypatch.setattr(relay_init, "_run_ansible_init", lambda **kw: {"rc": 2, "status": "failed"})

    events = _collect(
        relay_init.stream_init_region(
            region_code="luju", listen_port=8443, openresty_prefix="/opt/nginx",
            edge_targets_conf="",
        )
    )
    assert events[-1]["rc"] == 2


def test_init_stream_empty_match_is_failure(monkeypatch, tmp_path):
    """空匹配（no hosts matched）rc=0 必须判失败——AGENTS #21② 假成功守卫。"""
    inv = tmp_path / "gateways"
    inv.write_text("gateways_luju:\n  hosts:\n    10.10.1.1: {}\n", encoding="utf-8")
    monkeypatch.setattr(relay_init, "_GATEWAYS_INVENTORY", str(inv))

    def fake_run(**kw):
        handler = kw["event_handler"]
        handler({"stdout": "[WARNING]: Could not match supplied host pattern, ignoring: gateways_luju"})
        handler({"stdout": "skipping: no hosts matched"})
        return {"rc": 0, "status": "successful"}

    monkeypatch.setattr(relay_init, "_run_ansible_init", fake_run)
    events = _collect(
        relay_init.stream_init_region(
            region_code="luju", listen_port=8443, openresty_prefix="/opt/nginx",
            edge_targets_conf="",
        )
    )
    final = events[-1]
    assert final["rc"] == 0
    assert final["status"] == "failed"
    assert "gateways_luju" in (final.get("error") or "")


def test_env_settings_job_timeout_allows_slow_gateways():
    """ansible-runner 自动加载 private_data_dir/env/settings，且文件值会覆盖 kwargs 传参
    （RunnerConfig.prepare_env: settings.update(load_file('env/settings'))）。2026-11-30 实测：
    LinxOS ARM 网关机 sshd 建会话 2~28s 剧烈波动，init 全程 12~50s，60s job_timeout
    两次把初始化杀在半程（artifacts status=timeout rc=254）。守卫：配置文件必须 ≥180s。"""
    import json
    from pathlib import Path

    settings = json.loads(Path(__file__).resolve().parents[1].joinpath("ansible/env/settings").read_text())
    assert settings["job_timeout"] >= 180, settings
