"""log_process 插件元数据示例与各形态日志文件契约（log-process-metadata-example-and-dns-log-file）。"""

from pathlib import Path

from app.config.plugin_definitions import BUILTIN_PLUGINS


class TestLogProcessMetadataExample:
    """元数据 `logs` 字段示例 = 三份标准文件模板（HTTP / DNS / 四层）。"""

    def _log_process(self) -> dict:
        return next(p for p in BUILTIN_PLUGINS if p["name"] == "log_process")

    def test_example_has_three_standard_files(self):
        schema = self._log_process()["metadata_schema"]["logs"]
        example = schema["examples"][0]
        assert set(example) == {
            "logs/process.log",
            "logs/process.dns.log",
            "logs/process.stream.log",
        }
        for path, cfg in example.items():
            assert isinstance(cfg["formats"], list) and cfg["formats"], f"{path} 需含非空 formats"

    def test_dns_example_uses_dns_plugin_state_fields(self):
        example = self._log_process()["metadata_schema"]["logs"]["examples"][0]
        dns_formats = example["logs/process.dns.log"]["formats"]
        assert "${plugin_state.dns_upstream.questions}" in dns_formats
        assert "${plugin_state.dns_upstream.answers}" in dns_formats

    def test_stream_example_uses_session_fields(self):
        example = self._log_process()["metadata_schema"]["logs"]["examples"][0]
        stream_formats = example["logs/process.stream.log"]["formats"]
        assert "${upstream_session_time#fixdefault,0,0}" in stream_formats
        assert "${route_id}" in stream_formats

    def test_server_port_in_dns_and_stream_but_not_http(self):
        """DNS 与四层模板含 ${server_port}（同节点多监听端口可区分）；HTTP 不含。"""
        example = self._log_process()["metadata_schema"]["logs"]["examples"][0]
        assert "${server_port}" in example["logs/process.dns.log"]["formats"]
        assert "${server_port}" in example["logs/process.stream.log"]["formats"]
        assert "${server_port}" not in example["logs/process.log"]["formats"]

    def test_example_matches_final_field_order(self):
        """字段顺序即用户给定模板（server_port 紧随 remote_addr）。"""
        example = self._log_process()["metadata_schema"]["logs"]["examples"][0]
        dns = example["logs/process.dns.log"]["formats"]
        assert dns.index("${server_port}") == dns.index("${remote_addr}") + 1
        stream = example["logs/process.stream.log"]["formats"]
        assert stream.index("${server_port}") == stream.index("${remote_addr}") + 1
        assert len(example["logs/process.log"]["formats"]) == 10
        assert len(dns) == 14
        assert len(stream) == 11

    def test_hints_mentions_three_files(self):
        hints = self._log_process()["metadata_schema"]["logs"]["hints"]
        for token in ("logs/process.log", "logs/process.dns.log", "logs/process.stream.log"):
            assert token in hints


class TestDnsLogFileInWizard:
    """DNS 代理「生成日志」写入 logs/process.dns.log（四层用 process.stream.log）。"""

    def test_wizard_dns_log_path(self):
        src = (Path(__file__).resolve().parents[2] / "frontend/src/components/StreamProxyFormWizard.vue").read_text(
            encoding="utf-8"
        )
        assert "logs: ['logs/process.dns.log']" in src
        # DNS 分支不得再写四层日志文件
        assert "dnsConfig.log_process = { logs: ['logs/process.stream.log'] }" not in src
