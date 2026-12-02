"""索引覆盖守卫（fullstack-refactor-round2 批 C / R2-03）。

背景：14 个 ``cluster_id`` 列与 ``install_task``/``sys_audit_log`` 的高频过滤列
此前全无索引（SQLite/PG 都不会自动为外键建索引），而全仓 67 处按 ``cluster_id``
过滤、任务列表带 ``COUNT(*)`` + 多条件 + ``ORDER BY id DESC``、审计表无界增长且
导出上限 5 万行。索引按两层落地：

1. 模型 ``index=True`` → 新库 ``create_all`` 直接带索引（名字 ``ix_<table>_<col>``）；
2. ``core/migrate.run_migrations`` 的 ``_ensure_index`` → 存量库幂等补建（同名，
   已存在则跳过，避免新库出现两套同义索引）。
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401  —— 注册全部模型到 Base.metadata
from app.core.database import Base
from app.core.migrate import run_migrations

# 只覆盖高收益索引（小表全表扫描是亚毫秒级，加索引只会增加写放大）
EXPECTED_INDEXES: dict[str, list[str]] = {
    "ps_route": ["ix_ps_route_cluster_id"],
    "ps_upstream": ["ix_ps_upstream_cluster_id"],
    "ps_node": ["ix_ps_node_cluster_id"],
    "ps_stream_proxy": ["ix_ps_stream_proxy_cluster_id"],
    "ps_ssl_certificate": ["ix_ps_ssl_certificate_cluster_id"],
    "ps_static_resource": ["ix_ps_static_resource_cluster_id"],
    "install_task": ["ix_install_task_cluster_id", "ix_install_task_status"],
    "sys_audit_log": ["ix_sys_audit_log_created_at", "ix_sys_audit_log_action"],
}


def _index_names(engine, table: str) -> set[str]:
    return {idx["name"] for idx in inspect(engine).get_indexes(table)}


@pytest.fixture()
def fresh_engine(tmp_path):
    """全新建库：验证模型层 index=True。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


class TestModelLevelIndexes:
    @pytest.mark.parametrize("table,names", list(EXPECTED_INDEXES.items()))
    def test_index_declared_on_model(self, fresh_engine, table, names):
        existing = _index_names(fresh_engine, table)
        missing = [n for n in names if n not in existing]
        assert missing == [], f"{table} 缺少索引 {missing}（现有 {sorted(existing)}）"


class TestMigrationLevelIndexes:
    def test_legacy_tables_get_indexes_via_run_migrations(self, tmp_path):
        """存量库（建表时无索引）经 run_migrations 后补建同名索引。"""
        engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "CREATE TABLE install_task (id INTEGER PRIMARY KEY, cluster_id INTEGER, "
                "task_type VARCHAR(50), status VARCHAR(20), created_at DATETIME)"
            )
            conn.exec_driver_sql(
                "CREATE TABLE sys_audit_log (id INTEGER PRIMARY KEY, user_id INTEGER, username VARCHAR(50), "
                "action VARCHAR(50), resource VARCHAR(100), resource_id INTEGER, detail TEXT, "
                "ip_address VARCHAR(50), created_at DATETIME)"
            )
        try:
            run_migrations(engine)
            task_idx = _index_names(engine, "install_task")
            audit_idx = _index_names(engine, "sys_audit_log")
            assert "ix_install_task_cluster_id" in task_idx, sorted(task_idx)
            assert "ix_install_task_status" in task_idx, sorted(task_idx)
            assert "ix_sys_audit_log_created_at" in audit_idx, sorted(audit_idx)
            assert "ix_sys_audit_log_action" in audit_idx, sorted(audit_idx)
        finally:
            engine.dispose()

    def test_run_migrations_is_idempotent_for_indexes(self, fresh_engine):
        """新库已经由 create_all 带索引时，迁移层不得再建第二套同义索引。"""
        run_migrations(fresh_engine)
        for table, names in EXPECTED_INDEXES.items():
            existing = _index_names(fresh_engine, table)
            for name in names:
                assert name in existing, f"{table} 缺 {name}"
            # 同列不应出现第二个非唯一索引（说明迁移层与模型层命名不一致）
            cols = []
            for idx in inspect(fresh_engine).get_indexes(table):
                if idx["name"] in names:
                    cols.extend(idx["column_names"])
            assert len(cols) == len(set(cols)), f"{table} 出现同列重复索引：{cols}"
