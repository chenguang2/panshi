"""fullstack-refactor-fullplatform B3 · BE-04/05 回归：Excel/CSV 构建与归档落盘移出事件循环。

- BE-04 集群配置导出 `_build_workbook`（openpyxl）在线程池执行；
- BE-05 审计导出 `_audit_xlsx`（≤5 万行）与归档 `_audit_csv` 构建/写盘在线程池执行。
断言范式：patch 构建函数记录线程 ident，必须 ≠ 测试主线程（= loop 线程）。
"""

import io
import threading
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.asyncio


async def test_cluster_export_builds_workbook_off_loop(test_db, monkeypatch):
    from app.api.v1 import cluster_export as ce
    from app.models.cluster import Cluster

    test_db.add(Cluster(name="export-offloop", display_name="导出集群", status=1))
    await test_db.commit()

    calls = []

    def fake_build(data):
        calls.append(threading.get_ident())
        return io.BytesIO(b"xlsx")

    monkeypatch.setattr(ce, "_build_workbook", fake_build)
    await ce.export_cluster_data(cluster_id=1, db=test_db, current_user=None)
    assert calls and calls[0] != threading.get_ident(), "workbook 构建必须在线程池执行（BE-04）"


async def test_audit_export_builds_xlsx_off_loop(test_db, monkeypatch):
    from app.api.v1 import system as sys_api

    monkeypatch.setattr(sys_api, "_require_audit_feature", lambda: None)
    calls = []

    def fake_xlsx(rows):
        calls.append(threading.get_ident())
        return b"xlsx"

    monkeypatch.setattr(sys_api, "_audit_xlsx", fake_xlsx)
    result = await sys_api.operations_export({"format": "xlsx"}, db=test_db)
    assert result["status"] == "ready"
    assert calls and calls[0] != threading.get_ident(), "审计 xlsx 构建必须在线程池执行（BE-05）"


async def test_archive_builds_and_writes_csv_off_loop(test_db, monkeypatch, tmp_path):
    from app.api.v1 import system as sys_api
    from app.models.system import AuditLog

    monkeypatch.setattr(sys_api, "_require_audit_feature", lambda: None)
    monkeypatch.setattr(sys_api, "_ARCHIVE_DIR", str(tmp_path))

    old = datetime.utcnow() - timedelta(days=30)
    test_db.add(AuditLog(action="export_offloop", created_at=old))
    await test_db.commit()

    calls = []

    def fake_csv(rows):
        calls.append(threading.get_ident())
        return "csv-content"

    monkeypatch.setattr(sys_api, "_audit_csv", fake_csv)
    before = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    fake_request = SimpleNamespace(state=SimpleNamespace(audit=None))
    result = await sys_api.archive_operations(
        {"before": before}, request=fake_request, db=test_db, current_user=None
    )
    assert result["archived"] >= 1
    assert calls and calls[0] != threading.get_ident(), "归档 CSV 构建必须在线程池执行（BE-05）"
    assert list(tmp_path.glob("audit_archive_*.csv")), "归档文件已写盘"
