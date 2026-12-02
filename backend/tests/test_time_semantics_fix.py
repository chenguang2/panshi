"""fullstack-refactor-fullplatform B3 · BE-09/10 回归：时间语义统一 naive UTC（#26）。

- BE-09 集群备份 JSON `created_at` 曾用 `datetime.now()`（本地墙钟，CST 比 UTC 快 8h），
  导入侧按 naive-UTC 语义矫正 → 导出→导入往返时间列偏移 8 小时。
- BE-10 上传脚本列表 `uploaded_at` 曾用 `datetime.fromtimestamp(mtime)`（本地墙钟），
  前端按 UTC 解析 → 显示偏移 +8h。
"""

import os
from datetime import datetime, timezone

import pytest

pytestmark = pytest.mark.asyncio


async def test_backup_created_at_is_utc_not_local(test_db, monkeypatch):
    from app.services import cluster_backup as cb
    from app.models.cluster import Cluster

    test_db.add(Cluster(name="tz-cluster", display_name="时区集群", status=1))
    await test_db.commit()

    class FakeDatetime(datetime):
        """now()=本地墙钟 12:00（CST），utcnow()=04:00 —— 两口径差 8h，钉死取哪个。"""

        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 2, 12, 0, 0)

        @classmethod
        def utcnow(cls):
            return datetime(2026, 12, 2, 4, 0, 0)

    monkeypatch.setattr(cb, "datetime", FakeDatetime)
    doc = await cb.build_backup(test_db, 1)
    assert doc["created_at"].startswith("2026-12-02T04:00"), (
        f"备份 created_at 必须用 naive UTC（#26），拿到 {doc['created_at']}"
    )


async def test_uploaded_scripts_time_is_utc(test_db, monkeypatch, tmp_path):
    import app.config.script_upload as su
    from app.api.v1.node_tasks import list_uploaded_scripts

    f = tmp_path / "abc.sh"
    f.write_text("echo hi", encoding="utf-8")
    epoch = int(datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp())
    os.utime(f, (epoch, epoch))
    monkeypatch.setattr(su, "TEMP_DIR", tmp_path)

    results = await list_uploaded_scripts()
    row = next(r for r in results if r["upload_id"] == "abc")
    # 本开发机 TZ=+0800：本地墙钟会是 20:00，UTC 墙上时间是 12:00
    assert row["uploaded_at"] == "2026-12-02T12:00:00", (
        f"uploaded_at 必须是 mtime 的 UTC 墙上时间（#26），拿到 {row['uploaded_at']}"
    )
