"""Schema 序列化单一事实源。

`convert_datetime` 曾在前端 11 处（6 个 schema 文件，cluster.py 内 6 份）各写一份，
且 schemas/user.py 漏了 UTC 的 ``Z`` 后缀——同一语义多种输出。
现统一由 `serialize_utc_datetime` 提供（后端时间列一律 naive UTC，AGENTS #26）。
"""
from datetime import datetime
from typing import Any


def serialize_utc_datetime(v: Any) -> Any:
    """naive UTC datetime → ISO 8601 字符串（带 ``Z`` 后缀）；非 datetime 原样返回。

    前端 `parseBackendDate` 对带/不带 ``Z`` 的串均按 UTC 解析（#26），但统一带
    ``Z`` 才能让脚本/外部消费方无歧义。
    """
    if isinstance(v, datetime):
        return v.isoformat() + "Z"
    return v
