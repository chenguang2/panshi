"""ClickHouse 测试连接 schema 校验 + 指标源错误分类（clickhouse-test-diagnostics）。"""

import asyncio
import threading
from unittest.mock import patch

import pytest

import app.api.v1.clickhouse_config as ck
import app.services.clickhouse_client as ch


OTEL_TABLES = [("otel_metrics_gauge",), ("otel_metrics_sum",), ("otel_metrics_histogram",), ("logs",)]
METRICS_TABLES = [("metrics_samples",), ("metrics_indexes",), ("logs",)]


class _SchemaClient:
    """按 SQL 返回表清单的可连接桩；记录执行过的 SQL。"""

    sqls: list[str] = []

    def __init__(self, tables=None, clusters=None, **kw):
        self.tables = tables if tables is not None else OTEL_TABLES
        self.clusters = clusters if clusters is not None else [(1,)]
        self.disconnected = False

    def execute(self, sql, params=None):
        type(self).sqls.append(sql)
        if "system.tables" in sql:
            return self.tables
        if "system.clusters" in sql:
            return self.clusters
        if sql == "SELECT 1":
            return [(1,)]
        raise AssertionError(f"unexpected sql: {sql}")

    def disconnect(self):
        self.disconnected = True


def _run_try(tables=None, clusters=None):
    _SchemaClient.sqls = []
    ck.Client = lambda **kw: _SchemaClient(tables=tables, clusters=clusters, **kw)  # type: ignore[assignment]
    return asyncio.run(ck._try_connect("10.0.0.8", 9000, "esapm", "default", "", 5))


class TestConnectionSchemaValidation:
    def teardown_method(self):
        # 还原 clickhouse-driver Client 引用（避免污染其他用例）
        from clickhouse_driver import Client
        ck.Client = Client

    def test_otel_tables_detected_ok(self):
        result = _run_try(tables=OTEL_TABLES)
        assert result["ok"] is True
        assert result["detected_schema"] == "otel"
        assert result["error"] is None
        assert any("system.tables" in s for s in _SchemaClient.sqls)

    def test_metrics_tables_detected_ok(self):
        result = _run_try(tables=METRICS_TABLES)
        assert result["ok"] is True and result["detected_schema"] == "metrics"

    def test_both_schemas_prefers_metrics(self):
        result = _run_try(tables=OTEL_TABLES + METRICS_TABLES)
        assert result["ok"] is True and result["detected_schema"] == "metrics"

    def test_connected_but_no_metrics_tables_fails_with_diagnosis(self):
        result = _run_try(tables=[("logs",), ("traces",)])
        assert result["ok"] is False
        assert result["detected_schema"] == "unknown"
        assert "未检测到指标表" in result["error"]
        assert "otel_metrics_gauge" in result["error"] and "metrics_samples" in result["error"]
        assert "logs" in (result["error_detail"] or "")

    def test_empty_database_fails_with_diagnosis(self):
        result = _run_try(tables=[])
        assert result["ok"] is False and result["detected_schema"] == "unknown"

    def test_distributed_shard_probe_runs_when_distributed_tables_exist(self):
        tables = METRICS_TABLES + [
            ("metrics_samples_distributed",),
            ("metrics_indexes_distributed",),
        ]
        result = _run_try(tables=tables, clusters=[(3,)])
        assert result["ok"] is True and result["detected_schema"] == "metrics"
        assert any("system.clusters" in s for s in _SchemaClient.sqls)


class TestClientErrorTracking:
    def test_query_error_recorded_and_cleared(self, monkeypatch):
        monkeypatch.setattr(ch, "_local", threading.local())

        class _Boom:
            def __init__(self, fail=True):
                self.fail = fail

            def execute(self, sql, params=None):
                if self.fail:
                    raise RuntimeError("Code: 60. DB::Exception: Unknown table expression identifier 'otel_metrics_sum'")
                return [(1,)]

        monkeypatch.setattr(ch, "get_client", lambda: _Boom(fail=True))
        assert ch.execute_query("SELECT 1") is None
        assert ch.get_last_error_kind() == "query"
        assert "Code: 60" in (ch.get_last_error() or "")

        monkeypatch.setattr(ch, "get_client", lambda: _Boom(fail=False))
        assert ch.execute_query("SELECT 1") == [(1,)]
        assert ch.get_last_error() is None and ch.get_last_error_kind() is None

    def test_no_client_records_connect_error(self, monkeypatch):
        monkeypatch.setattr(ch, "_local", threading.local())
        monkeypatch.setattr(ch, "get_client", lambda: None)
        assert ch.execute_query("SELECT 1") is None
        assert ch.get_last_error_kind() == "connect"
        assert ch.get_last_error()

    def test_get_client_failure_records_connect_error(self, monkeypatch):
        monkeypatch.setattr(ch, "_local", threading.local())
        monkeypatch.setattr(ch, "_config_version", 0)
        monkeypatch.setattr(ch, "_load_config", lambda *a, **kw: {
            "host": "10.0.0.8", "port": 9000, "database": "esapm", "user": "default",
            "password": "", "connect_timeout": 5,
        })

        class _Refused:
            def __init__(self, **kw):
                raise RuntimeError("Connection refused (10.0.0.8:9000)")

        monkeypatch.setattr(ch, "Client", _Refused)
        assert ch.get_client() is None
        assert ch.get_last_error_kind() == "connect"
        assert "Connection refused" in (ch.get_last_error() or "")


class TestSummaryErrorFields:
    @patch("app.api.v1.metrics.query_connection_states")
    @patch("app.api.v1.metrics.query_summary")
    def test_summary_query_error_exposed(self, mock_summary, mock_states, isolated_app):
        mock_summary.return_value = ({}, False)
        mock_states.return_value = {}
        with patch("app.api.v1.metrics.ch.get_last_error",
                   return_value="Code: 60. DB::Exception: Unknown table expression identifier 'otel_metrics_sum'"), \
             patch("app.api.v1.metrics.ch.get_last_error_kind", return_value="query"):
            resp = isolated_app.get("/api/v1/metrics/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source_ok"] is False
        assert body["source_error_kind"] == "query"
        assert "Code: 60" in body["source_error"]

    @patch("app.api.v1.metrics.query_connection_states")
    @patch("app.api.v1.metrics.query_summary")
    def test_summary_connect_error_exposed(self, mock_summary, mock_states, isolated_app):
        mock_summary.return_value = ({}, False)
        mock_states.return_value = {}
        with patch("app.api.v1.metrics.ch.get_last_error",
                   return_value="Connection refused (10.0.0.8:9000)"), \
             patch("app.api.v1.metrics.ch.get_last_error_kind", return_value="connect"):
            resp = isolated_app.get("/api/v1/metrics/summary")
        body = resp.json()
        assert body["source_error_kind"] == "connect"
        assert "Connection refused" in body["source_error"]

    @patch("app.api.v1.metrics.query_connection_states")
    @patch("app.api.v1.metrics.query_summary")
    def test_summary_ok_has_no_error_fields(self, mock_summary, mock_states, isolated_app):
        mock_summary.return_value = ({"up": 1.0}, True)
        mock_states.return_value = {}
        resp = isolated_app.get("/api/v1/metrics/summary")
        body = resp.json()
        assert body["source_ok"] is True
        assert body["source_error"] is None and body["source_error_kind"] is None
