"""Schema datetime 序列化守卫（backend-refactor-plan-a B2/B4）。

背景：`convert_datetime` 曾在 6 个 schema 文件里各写一份（cluster.py 内 6 份），
且 `schemas/user.py` 漏了 UTC 的 ``Z`` 后缀。现统一由 `app.schemas._common.serialize_utc_datetime`
提供；本文件钉死两件事：

1. 行为：naive UTC datetime → ``...Z``；非 datetime 原样返回（兼容 str 输入）。
2. 源码：任何 schema 文件不得再自写 ``isoformat()`` 逻辑（第 12 份漂移即红）。
"""
from datetime import datetime

import pytest

from app.schemas._common import serialize_utc_datetime

SCHEMA_DIR = __import__("pathlib").Path(__file__).resolve().parents[1] / "app" / "schemas"


class TestSerializeUtcDatetime:
    def test_naive_datetime_gets_z_suffix(self):
        assert serialize_utc_datetime(datetime(2026, 12, 4, 8, 30, 0)) == "2026-12-04T08:30:00Z"

    def test_microseconds_preserved(self):
        assert serialize_utc_datetime(datetime(2026, 1, 2, 3, 4, 5, 123456)) == "2026-01-02T03:04:05.123456Z"

    @pytest.mark.parametrize("value", [None, "", "2026-01-01T00:00:00Z", 0])
    def test_non_datetime_passthrough(self, value):
        assert serialize_utc_datetime(value) == value


class TestNoDuplicateIsoformatInSchemas:
    def test_schemas_do_not_hand_roll_isoformat(self):
        """schema 目录内除 _common.py 外不得出现 isoformat( 调用。"""
        offenders = []
        for path in sorted(SCHEMA_DIR.glob("*.py")):
            if path.name == "_common.py":
                continue
            text = path.read_text(encoding="utf-8")
            if "isoformat(" in text:
                offenders.append(path.name)
        assert offenders == [], f"改用 app.schemas._common.serialize_utc_datetime：{offenders}"

    def test_all_convert_datetime_delegate_to_common(self):
        """存在 convert_datetime 的文件必须引用单一事实源。"""
        offenders = []
        for path in sorted(SCHEMA_DIR.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            if "def convert_datetime(" in text and "serialize_utc_datetime" not in text:
                offenders.append(path.name)
        assert offenders == [], f"convert_datetime 未接入单一事实源：{offenders}"
