"""指标双 schema 支持（metrics_* 旧表 + otel_metrics_*）测试。

覆盖：
- schema 自动探测与缓存（otel / metrics / 双套优先 metrics / unknown / distributed 分片）
- metrics_* 翻译查询（名称、时序、summary、连接状态、路由标量、状态分析、时间对比、节点健康）
- 直方图类端点在 metrics 模式返回空且不报错
- /metrics/summary 能力元信息（data_schema / capabilities.histogram）
"""

import pytest
from unittest.mock import patch

from app.services import metrics_schema as ms_schema
from app.services import metrics_service as ms


METRICS_SCHEMA = None  # set in fixture helper to keep import order simple


def _metrics_schema():
    from app.services.metrics_schema import MetricsSchema
    return MetricsSchema(
        kind="metrics",
        has_histogram=False,
        samples_table="metrics_samples",
        index_table="metrics_indexes",
    )


@pytest.fixture
def legacy_schema(monkeypatch):
    """强制激活连接识别为 metrics_* schema。"""
    schema = _metrics_schema()
    monkeypatch.setattr(ms_schema, "_probe_schema", lambda: schema)
    ms_schema.reset_cache()
    return schema


# ── schema 探测 ─────────────────────────────────────────────────────────


class TestSchemaClassify:
    def test_otel_only(self):
        s = ms_schema._classify({"otel_metrics_gauge", "otel_metrics_sum", "otel_metrics_histogram"}, 1)
        assert s.kind == "otel" and s.has_histogram is True

    def test_otel_without_histogram(self):
        s = ms_schema._classify({"otel_metrics_gauge", "otel_metrics_sum"}, 1)
        assert s.kind == "otel" and s.has_histogram is False

    def test_metrics_only(self):
        s = ms_schema._classify({"metrics_samples", "metrics_indexes"}, 1)
        assert s.kind == "metrics" and s.has_histogram is False
        assert s.samples_table == "metrics_samples"
        assert s.index_table == "metrics_indexes"

    def test_both_prefers_metrics(self):
        s = ms_schema._classify(
            {"otel_metrics_gauge", "otel_metrics_sum", "metrics_samples", "metrics_indexes"}, 1
        )
        assert s.kind == "metrics"

    def test_unknown(self):
        s = ms_schema._classify({"logs", "traces"}, 1)
        assert s.kind == "unknown"
        # unknown 不误报能力缺失（由数据源横幅承担不可用提示）
        assert s.has_histogram is True

    def test_metrics_distributed_multi_shard(self):
        s = ms_schema._classify(
            {"metrics_samples", "metrics_indexes", "metrics_samples_distributed", "metrics_indexes_distributed"},
            3,
        )
        assert s.kind == "metrics"
        assert s.samples_table == "metrics_samples_distributed"
        assert s.index_table == "metrics_indexes_distributed"

    def test_metrics_distributed_single_shard_uses_local(self):
        s = ms_schema._classify(
            {"metrics_samples", "metrics_indexes", "metrics_samples_distributed", "metrics_indexes_distributed"},
            1,
        )
        assert s.kind == "metrics"
        assert s.samples_table == "metrics_samples"
        assert s.index_table == "metrics_indexes"


class TestSchemaProbeAndCache:
    def test_probe_reads_system_tables_and_clusters(self, monkeypatch):
        calls = []

        def fake_query(sql, params=None):
            calls.append(sql)
            if "system.tables" in sql:
                return [
                    ("metrics_samples",),
                    ("metrics_indexes",),
                    ("metrics_samples_distributed",),
                    ("metrics_indexes_distributed",),
                ]
            if "system.clusters" in sql:
                return [(2,)]
            return []

        monkeypatch.setattr(ms_schema, "_query", fake_query)
        s = ms_schema._probe_schema()
        assert s.kind == "metrics"
        assert s.samples_table == "metrics_samples_distributed"
        assert any("system.tables" in c for c in calls)
        assert any("system.clusters" in c for c in calls)

    def test_probe_connection_failure_returns_unknown(self, monkeypatch):
        monkeypatch.setattr(ms_schema, "_query", lambda sql, params=None: None)
        assert ms_schema._probe_schema().kind == "unknown"

    def test_get_active_schema_cached_until_key_changes(self, monkeypatch):
        state = {"key": ("v1", "h", 9000, "db1"), "probes": 0}

        def fake_probe():
            state["probes"] += 1
            return ms_schema.OTEL_SCHEMA

        monkeypatch.setattr(ms_schema, "_probe_schema", fake_probe)
        monkeypatch.setattr(ms_schema, "_current_cache_key", lambda: state["key"])
        ms_schema.reset_cache()
        assert ms_schema.get_active_schema().kind == "otel"
        assert ms_schema.get_active_schema().kind == "otel"
        assert state["probes"] == 1
        # 切换连接/配置失效 → key 变化 → 重探
        state["key"] = ("v2", "h", 9000, "db2")
        ms_schema.get_active_schema()
        assert state["probes"] == 2
        ms_schema.reset_cache()


# ── legacy 查询翻译 ─────────────────────────────────────────────────────


class TestLegacyMetricNamesAndTimeSeries:
    @patch("app.services.metrics_service.execute_query")
    def test_metric_names_uses_metrics_samples(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("edge_http_requests_total",), ("up",)]
        result = ms.query_metric_names()
        assert result == ["edge_http_requests_total", "up"]
        sql = mock_exec.call_args[0][0]
        assert "metrics_samples" in sql and "otel_metrics" not in sql
        assert "DISTINCT metric_name" in sql

    @patch("app.services.metrics_service.execute_query")
    def test_time_series_gauge_legacy_sql(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [
            [],  # counter detection: not cumulative
            [(1700000000, 12.0, 20.0, 5.0, 12.0, 4)],
        ]
        result = ms.query_time_series("edge_nginx_http_current_connections", since="6h", interval="15m")
        assert result[0]["avg"] == 12.0 and result[0]["last"] == 12.0
        sql = mock_exec.call_args_list[1][0][0]
        assert "metrics_samples" in sql and "otel_metrics" not in sql
        assert "LEFT JOIN" in sql and "metrics_indexes" in sql
        assert "timestamp_ms" in sql
        assert "argMax(labels, timestamp_ms)" in sql  # indexes 去重
        assert "INTERVAL 900 SECOND" in sql
        params = mock_exec.call_args_list[1][0][1]
        assert params["since"] == 21600 and params["name"] == "edge_nginx_http_current_connections"

    @patch("app.services.metrics_service.execute_query")
    def test_time_series_counter_total_suffix(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [[], [(1700000000, 1.5, 3)]]
        result = ms.query_time_series("edge_http_requests_total")
        assert result[0]["avg"] == 1.5 and result[0]["unit"] == "/s"
        sql = mock_exec.call_args_list[1][0][0]
        assert "lagInFrame" in sql and "metrics_samples" in sql
        assert "fingerprint" in sql

    @patch("app.services.metrics_service.execute_query")
    def test_time_series_temporality_cumulative_is_counter(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [[(1,)], [(1700000000, 0.5, 2)]]
        ms.query_time_series("edge_bandwidth")  # 无 _total 后缀但 temporality=Cumulative
        detect_sql = mock_exec.call_args_list[0][0][0]
        assert "temporality" in detect_sql and "metrics_indexes" in detect_sql
        main_sql = mock_exec.call_args_list[1][0][0]
        assert "lagInFrame" in main_sql

    @pytest.mark.parametrize("metric_name", ["edge_bandwidth", "edge_http_status"])
    @patch("app.services.metrics_service.execute_query")
    def test_known_counters_without_total_suffix(self, mock_exec, legacy_schema, metric_name):
        mock_exec.side_effect = [[], [(1700000000, 2.0, 2)]]
        ms.query_time_series(metric_name)
        main_sql = mock_exec.call_args_list[1][0][0]
        assert "lagInFrame" in main_sql

    @patch("app.services.metrics_service.execute_query")
    def test_time_series_label_and_ip_filter(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [[], [(1700000000, 5.0, 1.0, 1.0, 5.0, 1)]]
        ms.query_time_series(
            "edge_nginx_http_current_connections", label="state:active", ips=["10.1.1.1"]
        )
        sql, params = mock_exec.call_args_list[1][0]
        assert "JSONExtractString(i.labels, 'state')" in sql
        assert "service_instance_id" in sql  # ip 兜底
        assert "%%" not in sql and "%(ips)s" in sql
        assert params["ips"] == ["10.1.1.1"] and params["label_val"] == "active"


class TestLegacySummaryAndConnectionStates:
    @patch("app.services.metrics_service.execute_query")
    def test_summary_legacy_gauge_and_counter(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [
            [("edge_shared_dict_capacity_bytes", 100.0), ("up", 3.0)],  # gauges
            [("edge_http_requests_total", 42.0)],  # counters
        ]
        data, ok = ms.query_summary()
        assert ok is True
        assert data == {
            "edge_shared_dict_capacity_bytes": 100.0,
            "up": 3.0,
            "edge_http_requests_total": 42.0,
        }
        gauge_sql = mock_exec.call_args_list[0][0][0]
        counter_sql = mock_exec.call_args_list[1][0][0]
        assert "metrics_samples" in gauge_sql and "argMax(s.value, s.timestamp_ms)" in gauge_sql
        assert "NOT endsWith" in gauge_sql and "edge_nginx_http_current_connections" in gauge_sql
        assert "metrics_indexes" in gauge_sql
        assert "max(s.value) - min(s.value)" in counter_sql
        assert "_total" in counter_sql and "edge_bandwidth" in counter_sql

    @patch("app.services.metrics_service.execute_query")
    def test_summary_legacy_all_queries_fail(self, mock_exec, legacy_schema):
        mock_exec.return_value = None
        assert ms.query_summary() == ({}, False)

    @patch("app.services.metrics_service.execute_query")
    def test_connection_states_legacy(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [
            [("active", 3.0), ("waiting", 2.0)],
            [(7.0,)],
        ]
        result = ms.query_connection_states(ips=["10.1.1.1"])
        assert result == {"active": 3.0, "waiting": 2.0, "accepted_delta": 7.0}
        sql1, params1 = mock_exec.call_args_list[0][0]
        assert "JSONExtractString(i.labels, 'state')" in sql1
        assert "metrics_samples" in sql1
        assert params1["ips"] == ["10.1.1.1"]


class TestLegacyRouteAndAnalysis:
    @patch("app.services.metrics_service.execute_query")
    def test_route_stats_qps_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("r1", "/api/x", 1.2, 100, 5)]
        rows = ms.query_route_stats("qps", since="24h", limit=10)
        assert rows == [{
            "route_id": "r1", "uri": "/api/x", "requests_per_sec": 1.2,
            "total_requests": 100, "sample_count": 5,
        }]
        sql = mock_exec.call_args[0][0]
        assert "edge_http_status" in sql and "metrics_samples" in sql
        assert "JSONExtractString(i.labels, 'route')" in sql
        assert "fingerprint" in sql

    def test_route_stats_latency_legacy_no_query(self, legacy_schema):
        with patch("app.services.metrics_service.execute_query") as mock_exec:
            assert ms.query_route_stats("latency", since="24h") == []
            mock_exec.assert_not_called()

    @patch("app.services.metrics_service.execute_query")
    def test_status_analysis_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("2xx", 99)]
        rows = ms.query_status_analysis("24h")
        assert rows == [{"status_class": "2xx", "request_count": 99, "percentage": 100.0}]
        sql = mock_exec.call_args[0][0]
        assert "metrics_samples" in sql and "edge_http_status" in sql
        assert "startsWith" in sql

    @patch("app.services.metrics_service.execute_query")
    def test_time_comparison_day_legacy(self, mock_exec, legacy_schema):
        mock_exec.side_effect = [[(120, 30)], [(100, 25)]]
        result = ms.query_time_comparison("day_over_day")
        assert result["today_requests"] == 120 and result["yesterday_requests"] == 100
        assert result["change_rate"] == 20.0
        sql_today, _ = mock_exec.call_args_list[0][0]
        sql_yest, _ = mock_exec.call_args_list[1][0]
        assert "timestamp_ms" in sql_today and "metrics_samples" in sql_today
        assert "86400" in sql_yest

    @patch("app.services.metrics_service.execute_query")
    def test_time_comparison_hourly_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [(3, 2, 40)]
        rows = ms.query_time_comparison("hourly_distribution", days=7)
        assert rows == [{"hour_of_day": 3, "day_of_week": 2, "request_count": 40}]
        sql = mock_exec.call_args[0][0]
        assert "fromUnixTimestamp64Milli" in sql and "toHour" in sql


class TestLegacyNodeHealthAndFilter:
    @patch("app.services.metrics_service.execute_query")
    def test_node_health_status_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("10.1.1.5", 1.0, "2026-12-18 10:00:00", 1797588000)]
        rows = ms.query_node_health("status")
        assert rows[0]["node_ip"] == "10.1.1.5" and rows[0]["last_seen_ts"] == 1797588000
        sql, params = mock_exec.call_args[0]
        assert "metrics_samples" in sql and "fromUnixTimestamp64Milli" in sql
        assert "service_instance_id" in sql

    @patch("app.services.metrics_service.execute_query")
    def test_node_health_resource_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("dict_a", "10.1.1.5", 1000.0, 250.0)]
        rows = ms.query_node_health("resource")
        assert rows[0]["dict_name"] == "dict_a" and rows[0]["usage_percent"] == 75.0
        sql = mock_exec.call_args[0][0]
        assert "edge_shared_dict_capacity_bytes" in sql and "metrics_samples" in sql
        assert "JSONExtractString(i.labels, 'name')" in sql

    @patch("app.services.metrics_service.execute_query")
    def test_recent_reported_ips_legacy(self, mock_exec, legacy_schema):
        mock_exec.return_value = [("10.1.1.5",)]
        rows = ms.query_recent_reported_ips()
        assert rows == [("10.1.1.5",)]
        sql = mock_exec.call_args[0][0]
        assert "DISTINCT" in sql and "metrics_samples" in sql and "service_instance_id" in sql
        assert "METRIC" not in sql  # no crash

    @patch("app.services.metrics_service.execute_query")
    def test_recent_reported_ips_otel_unchanged(self, mock_exec):
        mock_exec.return_value = [("10.9.9.9",)]
        assert ms.query_recent_reported_ips() == [("10.9.9.9",)]
        sql = mock_exec.call_args[0][0]
        assert "Attributes['ip']" in sql and "otel_metrics_gauge" in sql


class TestLegacyHistogramUnsupported:
    def test_avg_latency_returns_empty_shape(self, legacy_schema):
        with patch("app.services.metrics_service.execute_query") as mock_exec:
            result = ms.query_avg_latency_series("edge_http_latency")
            assert result == {"points": [], "window_avg_ms": None}
            mock_exec.assert_not_called()

    def test_fast_ratio_returns_empty_shape(self, legacy_schema):
        with patch("app.services.metrics_service.execute_query") as mock_exec:
            result = ms.query_fast_ratio_series("edge_http_latency")
            assert result["points"] == [] and result["bounds"] == []
            assert result["window_ratio"] is None
            assert result["threshold_ms"] == ms.DEFAULT_FAST_RATIO_THRESHOLD_MS
            assert ms.query_latency_bounds("edge_http_latency") == []
            assert ms.query_fast_ratio_bucket_stats("edge_http_latency", bounds=[]) is None
            mock_exec.assert_not_called()


class TestSummarySchemaMetadata:
    @patch("app.api.v1.metrics.query_connection_states")
    @patch("app.api.v1.metrics.query_summary")
    def test_summary_exposes_metrics_schema_and_capability(self, mock_summary, mock_states, isolated_app, monkeypatch):
        schema = _metrics_schema()
        monkeypatch.setattr(ms_schema, "_probe_schema", lambda: schema)
        ms_schema.reset_cache()
        mock_summary.return_value = ({"edge_http_requests_total": 3.0}, True)
        mock_states.return_value = {}
        resp = isolated_app.get("/api/v1/metrics/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source_ok"] is True
        assert body["data_schema"] == "metrics"
        assert body["capabilities"] == {"histogram": False}

    @patch("app.api.v1.metrics.query_connection_states")
    @patch("app.api.v1.metrics.query_summary")
    def test_summary_otel_schema_metadata(self, mock_summary, mock_states, isolated_app):
        mock_summary.return_value = ({}, True)
        mock_states.return_value = {}
        resp = isolated_app.get("/api/v1/metrics/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data_schema"] == "otel"
        assert body["capabilities"] == {"histogram": True}
